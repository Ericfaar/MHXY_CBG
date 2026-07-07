"""
API路由 - 藏宝阁账号管理
支持多账号配置，Cookie 有效性验证，账号轮换
"""
from typing import Optional, List
from datetime import datetime

import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import CBGAccount, SystemLog
from app.collector.real_fetcher import CBG_RECOMMEND_API, CBG_BASE

router = APIRouter(prefix="/api/accounts", tags=["账号管理"])


# ─── Schema ───

class AccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=64, description="账号名称/标签")
    cookie: str = Field(..., min_length=1, description="CBG Cookie")

class AccountUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=64)
    cookie: Optional[str] = Field(None, min_length=1)
    is_active: Optional[bool] = None

class AccountResponse(BaseModel):
    id: int
    name: str
    is_active: bool
    status: str
    last_checked_at: Optional[str] = None
    last_error: Optional[str] = None
    usage_count: int
    created_at: str
    updated_at: str

    @classmethod
    def from_orm(cls, obj: CBGAccount):
        return cls(
            id=obj.id,
            name=obj.name,
            is_active=obj.is_active,
            status=obj.status,
            last_checked_at=obj.last_checked_at.isoformat() if obj.last_checked_at else None,
            last_error=obj.last_error,
            usage_count=obj.usage_count,
            created_at=obj.created_at.isoformat() if obj.created_at else "",
            updated_at=obj.updated_at.isoformat() if obj.updated_at else "",
        )


# ─── 辅助函数 ───

async def _verify_cookie(cookie: str) -> tuple[bool, str]:
    """验证Cookie是否有效，返回 (是否有效, 错误信息)"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": f"{CBG_BASE}/",
        "Cookie": cookie,
    }
    try:
        async with httpx.AsyncClient(timeout=15, headers=headers, follow_redirects=True) as client:
            resp = await client.get(CBG_RECOMMEND_API, params={
                "act": "recommd_by_role",
                "search_type": "overall_search_equip",
                "server_id": "159",
                "page": "1",
                "count": "1",
                "view_loc": "overall_search",
            })
            data = resp.json()
            if data.get("status") == 2:
                return False, f"登录过期: {data.get('msg', 'SESSION_TIMEOUT')}"
            return True, ""
    except httpx.TimeoutException:
        return False, "连接超时"
    except Exception as e:
        return False, f"验证失败: {str(e)[:100]}"


def _mask_cookie(cookie: str) -> str:
    """脱敏Cookie，仅显示前20后10字符"""
    if len(cookie) <= 40:
        return cookie[:10] + "***"
    return cookie[:20] + "***" + cookie[-10:]


# ─── API 端点 ───

@router.get("/", response_model=List[AccountResponse])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    """获取所有账号列表"""
    stmt = select(CBGAccount).order_by(CBGAccount.created_at.desc())
    result = await db.execute(stmt)
    accounts = result.scalars().all()
    return [AccountResponse.from_orm(a) for a in accounts]


@router.post("/", response_model=AccountResponse)
async def create_account(req: AccountCreate, db: AsyncSession = Depends(get_db)):
    """添加账号"""
    # 检查同名
    stmt = select(CBGAccount).where(CBGAccount.name == req.name)
    result = await db.execute(stmt)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"账号名称 '{req.name}' 已存在")

    account = CBGAccount(
        name=req.name,
        cookie=req.cookie,
        status="unknown",
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)

    # 记录日志
    log = SystemLog(level="INFO", module="AccountManager", message=f"添加账号: {req.name}")
    db.add(log)
    await db.commit()

    return AccountResponse.from_orm(account)


@router.get("/{account_id}", response_model=AccountResponse)
async def get_account(account_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个账号"""
    account = await _get_account(db, account_id)
    return AccountResponse.from_orm(account)


@router.put("/{account_id}", response_model=AccountResponse)
async def update_account(account_id: int, req: AccountUpdate, db: AsyncSession = Depends(get_db)):
    """更新账号"""
    account = await _get_account(db, account_id)

    updates = req.model_dump(exclude_none=True)
    for key, value in updates.items():
        setattr(account, key, value)

    account.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(account)

    log = SystemLog(level="INFO", module="AccountManager",
                    message=f"更新账号: {account.name}", detail=updates)
    db.add(log)
    await db.commit()

    return AccountResponse.from_orm(account)


@router.delete("/{account_id}")
async def delete_account(account_id: int, db: AsyncSession = Depends(get_db)):
    """删除账号"""
    account = await _get_account(db, account_id)
    name = account.name
    await db.delete(account)
    await db.commit()

    log = SystemLog(level="INFO", module="AccountManager", message=f"删除账号: {name}")
    db.add(log)
    await db.commit()

    return {"message": f"账号 '{name}' 已删除"}


@router.post("/{account_id}/verify")
async def verify_account(account_id: int, db: AsyncSession = Depends(get_db)):
    """验证Cookie有效性"""
    account = await _get_account(db, account_id)

    is_valid, error = await _verify_cookie(account.cookie)

    account.last_checked_at = datetime.utcnow()
    if is_valid:
        account.status = "active"
        account.last_error = None
    else:
        account.status = "expired"
        account.last_error = error

    await db.commit()

    log = SystemLog(
        level="INFO" if is_valid else "WARNING",
        module="AccountManager",
        message=f"验证账号 '{account.name}': {'有效' if is_valid else '已过期'}",
        detail={"status": account.status, "error": account.last_error},
    )
    db.add(log)
    await db.commit()

    return {
        "account_id": account_id,
        "name": account.name,
        "is_valid": is_valid,
        "status": account.status,
        "error": account.last_error,
    }


@router.post("/batch-verify")
async def batch_verify_accounts(db: AsyncSession = Depends(get_db)):
    """批量验证所有启用账号的Cookie"""
    stmt = select(CBGAccount).where(CBGAccount.is_active == True)
    result = await db.execute(stmt)
    accounts = result.scalars().all()

    results = []
    for account in accounts:
        is_valid, error = await _verify_cookie(account.cookie)
        account.last_checked_at = datetime.utcnow()
        account.status = "active" if is_valid else "expired"
        account.last_error = error if not is_valid else None
        results.append({
            "id": account.id,
            "name": account.name,
            "is_valid": is_valid,
            "status": account.status,
        })

    await db.commit()

    valid_count = sum(1 for r in results if r["is_valid"])
    log = SystemLog(
        level="INFO",
        module="AccountManager",
        message=f"批量验证账号: {len(results)}个, 有效{valid_count}个",
    )
    db.add(log)
    await db.commit()

    return {"total": len(results), "valid": valid_count, "results": results}


@router.get("/{account_id}/cookie")
async def get_account_cookie(account_id: int, db: AsyncSession = Depends(get_db)):
    """获取账号的完整Cookie（内网调试用）"""
    account = await _get_account(db, account_id)
    return {
        "id": account.id,
        "name": account.name,
        "cookie": account.cookie,
        "masked": _mask_cookie(account.cookie),
    }


# ─── 辅助 ───

async def _get_account(db: AsyncSession, account_id: int) -> CBGAccount:
    stmt = select(CBGAccount).where(CBGAccount.id == account_id)
    result = await db.execute(stmt)
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail=f"账号ID={account_id} 不存在")
    return account


# 导出工具函数供采集器使用
async def get_active_accounts(db: AsyncSession) -> List[CBGAccount]:
    """获取所有有效的活跃账号"""
    stmt = select(CBGAccount).where(
        CBGAccount.is_active == True,
        CBGAccount.status == "active",
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_active_cookies(db: AsyncSession) -> List[str]:
    """获取所有有效Cookie列表"""
    accounts = await get_active_accounts(db)
    return [a.cookie for a in accounts]