"""
API路由 - 物品管理接口
"""
from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field, model_validator

from app.database import get_db
from app.models import Item, ItemCategory, Bargain, Lottery

router = APIRouter(prefix="/api/items", tags=["物品管理"])


class ItemResponse(BaseModel):
    id: int
    cbg_item_id: str
    category: str
    name: str
    server_name: str
    price: float
    original_price: Optional[float] = None
    seller_name: Optional[str] = None
    seller_level: Optional[int] = None
    description: Optional[str] = None
    detail_attrs: Optional[dict] = None
    image_url: Optional[str] = None
    listing_time: Optional[str] = None
    expire_time: Optional[str] = None
    view_count: int = 0
    collect_count: int = 0
    estimated_price: Optional[float] = None
    price_diff_ratio: Optional[float] = None
    valuation_confidence: Optional[float] = None
    rarity_score: Optional[float] = None
    supply_count: int = 0
    demand_score: Optional[float] = None
    is_active: bool = True
    collected_at: Optional[str] = None
    updated_at: Optional[str] = None

    class Config:
        from_attributes = True

    @classmethod
    def from_orm(cls, obj):
        return cls(
            id=obj.id,
            cbg_item_id=obj.cbg_item_id,
            category=obj.category,
            name=obj.name,
            server_name=obj.server_name,
            price=obj.price,
            original_price=obj.original_price,
            seller_name=obj.seller_name,
            seller_level=obj.seller_level,
            description=obj.description,
            detail_attrs=obj.detail_attrs,
            image_url=obj.image_url,
            listing_time=obj.listing_time.isoformat() if obj.listing_time else None,
            expire_time=obj.expire_time.isoformat() if obj.expire_time else None,
            view_count=obj.view_count or 0,
            collect_count=obj.collect_count or 0,
            estimated_price=obj.estimated_price,
            price_diff_ratio=obj.price_diff_ratio,
            valuation_confidence=obj.valuation_confidence,
            rarity_score=obj.rarity_score,
            supply_count=obj.supply_count or 0,
            demand_score=obj.demand_score,
            is_active=obj.is_active if obj.is_active is not None else True,
            collected_at=obj.collected_at.isoformat() if obj.collected_at else None,
            updated_at=obj.updated_at.isoformat() if obj.updated_at else None,
        )


class PaginatedResponse(BaseModel):
    items: List[ItemResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


@router.get("/", response_model=PaginatedResponse)
async def list_items(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    category: Optional[str] = Query(None, description="物品分类"),
    server_name: Optional[str] = Query(None, description="服务器名称"),
    min_price: Optional[float] = Query(None, description="最低价格"),
    max_price: Optional[float] = Query(None, description="最高价格"),
    min_diff: Optional[float] = Query(None, description="最低差价比例"),
    sort_by: str = Query("updated_at", description="排序字段"),
    sort_order: str = Query("desc", description="排序方向 asc/desc"),
    search: Optional[str] = Query(None, description="搜索关键词"),
    db: AsyncSession = Depends(get_db),
):
    """获取物品列表，支持多条件筛选与排序"""
    conditions = [Item.is_active == True]

    if category:
        conditions.append(Item.category == category)
    if server_name:
        conditions.append(Item.server_name == server_name)
    if min_price is not None:
        conditions.append(Item.price >= min_price)
    if max_price is not None:
        conditions.append(Item.price <= max_price)
    if min_diff is not None:
        conditions.append(Item.price_diff_ratio >= min_diff)
    if search:
        conditions.append(
            or_(
                Item.name.contains(search),
                Item.seller_name.contains(search),
                Item.description.contains(search),
            )
        )

    # 查询总数
    count_stmt = select(func.count(Item.id)).where(and_(*conditions))
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    # 排序
    sort_col = getattr(Item, sort_by, Item.updated_at)
    if sort_order == "asc":
        order_by = sort_col.asc()
    else:
        order_by = sort_col.desc()

    # 分页查询
    stmt = select(Item).where(and_(*conditions)).order_by(order_by).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    items = result.scalars().all()

    return PaginatedResponse(
        items=[ItemResponse.from_orm(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=max(1, (total + page_size - 1) // page_size),
    )


@router.get("/{item_id}", response_model=ItemResponse)
async def get_item(item_id: int, db: AsyncSession = Depends(get_db)):
    """获取物品详情"""
    stmt = select(Item).where(Item.id == item_id)
    result = await db.execute(stmt)
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="物品不存在")
    return ItemResponse.from_orm(item)


@router.get("/{item_id}/bargains")
async def get_item_bargains(item_id: int, db: AsyncSession = Depends(get_db)):
    """获取物品的还价记录"""
    stmt = select(Bargain).where(Bargain.item_id == item_id).order_by(Bargain.started_at.desc())
    result = await db.execute(stmt)
    bargains = result.scalars().all()
    return [
        {
            "id": b.id,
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
    ]


@router.get("/{item_id}/lotteries")
async def get_item_lotteries(item_id: int, db: AsyncSession = Depends(get_db)):
    """获取物品的抽签记录"""
    stmt = select(Lottery).where(Lottery.item_id == item_id).order_by(Lottery.created_at.desc())
    result = await db.execute(stmt)
    lotteries = result.scalars().all()
    return [
        {
            "id": l.id,
            "status": l.status,
            "priority_score": l.priority_score,
            "enter_price": l.enter_price,
            "estimated_price": l.estimated_price,
            "diff_ratio": l.diff_ratio,
            "lottery_round": l.lottery_round,
            "result_time": l.result_time.isoformat() if l.result_time else None,
            "purchase_price": l.purchase_price,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in lotteries
    ]


@router.get("/categories/list")
async def list_categories(db: AsyncSession = Depends(get_db)):
    """获取各分类物品数量统计"""
    stmt = select(
        Item.category,
        func.count(Item.id).label("count"),
        func.avg(Item.price).label("avg_price"),
        func.avg(Item.price_diff_ratio).label("avg_diff"),
    ).where(Item.is_active == True).group_by(Item.category)

    result = await db.execute(stmt)
    return [
        {
            "category": row.category,
            "count": row.count,
            "avg_price": round(row.avg_price or 0, 2),
            "avg_diff": round(row.avg_diff or 0, 4),
        }
        for row in result.all()
    ]


@router.get("/servers/list")
async def list_servers(db: AsyncSession = Depends(get_db)):
    """获取各服务器物品数量统计"""
    stmt = select(
        Item.server_name,
        func.count(Item.id).label("count"),
    ).where(Item.is_active == True).group_by(Item.server_name).order_by(func.count(Item.id).desc())

    result = await db.execute(stmt)
    return [
        {"server_name": row.server_name, "count": row.count}
        for row in result.all()
    ]