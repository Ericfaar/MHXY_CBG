"""
API路由 - 交易记录管理
"""
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Transaction, Bargain, BargainStatus, Lottery, LotteryStatus

router = APIRouter(prefix="/api/transactions", tags=["交易记录"])


@router.get("/summary")
async def get_transaction_summary(db: AsyncSession = Depends(get_db)):
    """获取交易汇总"""
    # 还价成交统计
    bargain_success = select(
        func.count(Bargain.id).label("count"),
        func.sum(Bargain.final_price).label("total_value"),
        func.sum(Bargain.saved_amount).label("total_saved"),
        func.avg(Bargain.saved_amount).label("avg_saved"),
    ).where(Bargain.status == BargainStatus.ACCEPTED.value)
    bargain_result = await db.execute(bargain_success)
    bargain_row = bargain_result.one()

    # 抽签中签统计
    lottery_won = select(
        func.count(Lottery.id).label("count"),
        func.sum(Lottery.enter_price).label("total_value"),
    ).where(Lottery.status == LotteryStatus.WON.value)
    lottery_result = await db.execute(lottery_won)
    lottery_row = lottery_result.one()

    # 总成交
    total_deals = (bargain_row.count or 0) + (lottery_row.count or 0)
    total_value = (bargain_row.total_value or 0) + (lottery_row.total_value or 0)

    return {
        "total_deals": total_deals,
        "total_value": round(total_value, 2),
        "bargain_deals": {
            "count": bargain_row.count or 0,
            "total_value": round(bargain_row.total_value or 0, 2),
            "total_saved": round(bargain_row.total_saved or 0, 2),
            "avg_saved": round(bargain_row.avg_saved or 0, 2),
        },
        "lottery_deals": {
            "count": lottery_row.count or 0,
            "total_value": round(lottery_row.total_value or 0, 2),
        },
    }


@router.get("/recent")
async def get_recent_deals(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """获取最近成交记录"""
    deals = []

    # 还价成交
    bargain_stmt = select(Bargain).where(
        Bargain.status == BargainStatus.ACCEPTED.value
    ).order_by(Bargain.completed_at.desc()).limit(limit)
    bargain_result = await db.execute(bargain_stmt)
    for b in bargain_result.scalars().all():
        from app.models import Item
        item_stmt = select(Item).where(Item.id == b.item_id)
        item_result = await db.execute(item_stmt)
        item = item_result.scalar_one_or_none()
        deals.append({
            "type": "bargain",
            "id": b.id,
            "item_name": item.name if item else "未知",
            "category": item.category if item else "未知",
            "server_name": item.server_name if item else "未知",
            "original_price": b.original_price,
            "final_price": b.final_price,
            "saved_amount": b.saved_amount,
            "time": b.completed_at.isoformat() if b.completed_at else None,
        })

    # 抽签中签
    lottery_stmt = select(Lottery).where(
        Lottery.status == LotteryStatus.WON.value
    ).order_by(Lottery.result_time.desc()).limit(limit)
    lottery_result = await db.execute(lottery_stmt)
    for l in lottery_result.scalars().all():
        from app.models import Item
        item_stmt = select(Item).where(Item.id == l.item_id)
        item_result = await db.execute(item_stmt)
        item = item_result.scalar_one_or_none()
        deals.append({
            "type": "lottery",
            "id": l.id,
            "item_name": item.name if item else "未知",
            "category": item.category if item else "未知",
            "server_name": item.server_name if item else "未知",
            "original_price": l.enter_price,
            "final_price": l.purchase_price,
            "saved_amount": round(l.estimated_price - (l.purchase_price or l.enter_price), 2),
            "time": l.result_time.isoformat() if l.result_time else None,
        })

    # 按时间排序
    deals.sort(key=lambda x: x.get("time") or "", reverse=True)
    return {"deals": deals[:limit], "total": len(deals)}


@router.get("/daily-stats")
async def get_daily_stats(days: int = Query(7, ge=1, le=30), db: AsyncSession = Depends(get_db)):
    """获取每日成交统计"""
    cutoff = datetime.utcnow() - timedelta(days=days)

    # 每日还价成交
    bargain_daily = select(
        func.date(Bargain.completed_at).label("date"),
        func.count(Bargain.id).label("count"),
        func.sum(Bargain.final_price).label("value"),
        func.sum(Bargain.saved_amount).label("saved"),
    ).where(
        and_(
            Bargain.status == BargainStatus.ACCEPTED.value,
            Bargain.completed_at >= cutoff,
        )
    ).group_by(func.date(Bargain.completed_at)).order_by("date")
    bargain_result = await db.execute(bargain_daily)
    bargain_daily_data = {str(row.date): {"count": row.count, "value": round(row.value or 0, 2), "saved": round(row.saved or 0, 2)} for row in bargain_result.all()}

    # 每日抽签中签
    lottery_daily = select(
        func.date(Lottery.result_time).label("date"),
        func.count(Lottery.id).label("count"),
        func.sum(Lottery.enter_price).label("value"),
    ).where(
        and_(
            Lottery.status == LotteryStatus.WON.value,
            Lottery.result_time >= cutoff,
        )
    ).group_by(func.date(Lottery.result_time)).order_by("date")
    lottery_result = await db.execute(lottery_daily)
    lottery_daily_data = {str(row.date): {"count": row.count, "value": round(row.value or 0, 2)} for row in lottery_result.all()}

    # 合并
    all_dates = sorted(set(list(bargain_daily_data.keys()) + list(lottery_daily_data.keys())))
    daily_stats = []
    for date in all_dates:
        b = bargain_daily_data.get(date, {"count": 0, "value": 0, "saved": 0})
        l = lottery_daily_data.get(date, {"count": 0, "value": 0})
        daily_stats.append({
            "date": date,
            "bargain_count": b["count"],
            "bargain_value": b["value"],
            "bargain_saved": b["saved"],
            "lottery_count": l["count"],
            "lottery_value": l["value"],
            "total_count": b["count"] + l["count"],
            "total_value": round(b["value"] + l["value"], 2),
        })

    return {"daily_stats": daily_stats}