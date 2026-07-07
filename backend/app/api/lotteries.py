"""
API路由 - 抽签管理接口
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database import get_db
from app.models import Lottery, LotteryStatus, Item

router = APIRouter(prefix="/api/lotteries", tags=["抽签管理"])


@router.get("/")
async def list_lotteries(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None, description="抽签状态"),
    db: AsyncSession = Depends(get_db),
):
    """获取抽签记录列表"""
    conditions = []
    if status:
        conditions.append(Lottery.status == status)

    count_stmt = select(func.count(Lottery.id)).where(and_(*conditions))
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    stmt = select(Lottery).where(and_(*conditions)).order_by(
        Lottery.created_at.desc()
    ).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    lotteries = result.scalars().all()

    return {
        "items": [
            {
                "id": l.id,
                "item_id": l.item_id,
                "cbg_item_id": l.cbg_item_id,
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
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/stats")
async def get_lottery_stats(db: AsyncSession = Depends(get_db)):
    """获取抽签统计"""
    status_stmt = select(
        Lottery.status,
        func.count(Lottery.id).label("count"),
    ).group_by(Lottery.status)
    status_result = await db.execute(status_stmt)
    status_counts = {row.status: row.count for row in status_result.all()}

    won_stmt = select(
        func.count(Lottery.id).label("total"),
        func.sum(Lottery.purchase_price).label("total_value"),
        func.avg(Lottery.priority_score).label("avg_priority"),
    ).where(Lottery.status == LotteryStatus.WON.value)
    won_result = await db.execute(won_stmt)
    won = won_result.one()

    return {
        "status_counts": status_counts,
        "total_won": won.total or 0,
        "total_won_value": round(won.total_value or 0, 2),
        "avg_priority": round(won.avg_priority or 0, 2),
    }


@router.get("/won")
async def list_won_lotteries(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取中签物品列表"""
    stmt = select(Lottery).where(
        Lottery.status == LotteryStatus.WON.value
    ).order_by(Lottery.result_time.desc()).offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(stmt)
    lotteries = result.scalars().all()

    count_stmt = select(func.count(Lottery.id)).where(Lottery.status == LotteryStatus.WON.value)
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    items = []
    for l in lotteries:
        item_stmt = select(Item).where(Item.id == l.item_id)
        item_result = await db.execute(item_stmt)
        item = item_result.scalar_one_or_none()

        items.append({
            "lottery_id": l.id,
            "item_id": l.item_id,
            "cbg_item_id": l.cbg_item_id,
            "item_name": item.name if item else "未知",
            "category": item.category if item else "未知",
            "server_name": item.server_name if item else "未知",
            "enter_price": l.enter_price,
            "estimated_price": l.estimated_price,
            "diff_ratio": l.diff_ratio,
            "priority_score": l.priority_score,
            "purchase_price": l.purchase_price,
            "saved_amount": round(l.estimated_price - (l.purchase_price or l.enter_price), 2),
            "result_time": l.result_time.isoformat() if l.result_time else None,
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }