"""
API路由 - 还价管理接口
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database import get_db
from app.models import Bargain, BargainStatus, Item

router = APIRouter(prefix="/api/bargains", tags=["还价管理"])


class BargainResponse(BaseModel):
    id: int
    item_id: int
    cbg_item_id: str
    status: str
    original_price: float
    estimated_price: float
    current_round: int
    max_rounds: int
    bargain_log: Optional[list]
    final_price: Optional[float]
    saved_amount: Optional[float]
    started_at: Optional[str]
    completed_at: Optional[str]

    class Config:
        from_attributes = True


@router.get("/")
async def list_bargains(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, description="还价状态"),
    db: AsyncSession = Depends(get_db),
):
    """获取还价记录列表"""
    conditions = []
    if status:
        conditions.append(Bargain.status == status)

    count_stmt = select(func.count(Bargain.id)).where(and_(*conditions))
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    stmt = select(Bargain).where(and_(*conditions)).order_by(
        Bargain.started_at.desc()
    ).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    bargains = result.scalars().all()

    return {
        "items": [
            {
                "id": b.id,
                "item_id": b.item_id,
                "cbg_item_id": b.cbg_item_id,
                "status": b.status,
                "original_price": b.original_price,
                "estimated_price": b.estimated_price,
                "current_round": b.current_round,
                "max_rounds": b.max_rounds,
                "bargain_log": b.bargain_log,
                "final_price": b.final_price,
                "saved_amount": b.saved_amount,
                "started_at": b.started_at.isoformat() if b.started_at else None,
                "completed_at": b.completed_at.isoformat() if b.completed_at else None,
            }
            for b in bargains
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/stats")
async def get_bargain_stats(db: AsyncSession = Depends(get_db)):
    """获取还价统计"""
    # 各状态数量
    status_stmt = select(
        Bargain.status,
        func.count(Bargain.id).label("count"),
    ).group_by(Bargain.status)
    status_result = await db.execute(status_stmt)
    status_counts = {row.status: row.count for row in status_result.all()}

    # 成交统计
    success_stmt = select(
        func.count(Bargain.id).label("total"),
        func.sum(Bargain.saved_amount).label("total_saved"),
        func.avg(Bargain.saved_amount).label("avg_saved"),
    ).where(Bargain.status == BargainStatus.ACCEPTED.value)
    success_result = await db.execute(success_stmt)
    success = success_result.one()

    return {
        "status_counts": status_counts,
        "total_success": success.total or 0,
        "total_saved": round(success.total_saved or 0, 2),
        "avg_saved": round(success.avg_saved or 0, 2),
    }


@router.get("/success")
async def list_success_bargains(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取还价成功的物品列表"""
    stmt = select(Bargain).where(
        Bargain.status == BargainStatus.ACCEPTED.value
    ).order_by(Bargain.completed_at.desc()).offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(stmt)
    bargains = result.scalars().all()

    count_stmt = select(func.count(Bargain.id)).where(Bargain.status == BargainStatus.ACCEPTED.value)
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    items = []
    for b in bargains:
        item_stmt = select(Item).where(Item.id == b.item_id)
        item_result = await db.execute(item_stmt)
        item = item_result.scalar_one_or_none()

        items.append({
            "bargain_id": b.id,
            "item_id": b.item_id,
            "cbg_item_id": b.cbg_item_id,
            "item_name": item.name if item else "未知",
            "category": item.category if item else "未知",
            "server_name": item.server_name if item else "未知",
            "original_price": b.original_price,
            "final_price": b.final_price,
            "saved_amount": b.saved_amount,
            "saved_percent": round((b.saved_amount / b.original_price * 100), 1) if b.original_price and b.saved_amount else 0,
            "completed_at": b.completed_at.isoformat() if b.completed_at else None,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }