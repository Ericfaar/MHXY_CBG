"""
API路由 - 统计图表接口
"""
from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Item, Bargain, BargainStatus, Lottery, LotteryStatus, Transaction, CollectionTask

router = APIRouter(prefix="/api/stats", tags=["统计图表"])


@router.get("/dashboard")
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    """获取仪表盘总览数据"""
    # 物品总数
    total_stmt = select(func.count(Item.id)).where(Item.is_active == True)
    total_items = (await db.execute(total_stmt)).scalar()

    # 分类统计
    cat_stmt = select(Item.category, func.count(Item.id)).where(Item.is_active == True).group_by(Item.category)
    cat_result = await db.execute(cat_stmt)
    category_stats = {row[0]: row[1] for row in cat_result.all()}

    # 还价统计
    bargain_success_stmt = select(func.count(Bargain.id)).where(Bargain.status == BargainStatus.ACCEPTED.value)
    bargain_success = (await db.execute(bargain_success_stmt)).scalar()

    bargain_total_stmt = select(func.count(Bargain.id))
    bargain_total = (await db.execute(bargain_total_stmt)).scalar()

    saved_stmt = select(func.sum(Bargain.saved_amount)).where(Bargain.status == BargainStatus.ACCEPTED.value)
    total_saved = (await db.execute(saved_stmt)).scalar() or 0

    # 抽签统计
    lottery_won_stmt = select(func.count(Lottery.id)).where(Lottery.status == LotteryStatus.WON.value)
    lottery_won = (await db.execute(lottery_won_stmt)).scalar()

    lottery_total_stmt = select(func.count(Lottery.id))
    lottery_total = (await db.execute(lottery_total_stmt)).scalar()

    # 今日数据
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_items_stmt = select(func.count(Item.id)).where(Item.collected_at >= today)
    today_items = (await db.execute(today_items_stmt)).scalar()

    today_bargains_stmt = select(func.count(Bargain.id)).where(Bargain.started_at >= today)
    today_bargains = (await db.execute(today_bargains_stmt)).scalar()

    return {
        "total_items": total_items,
        "category_stats": category_stats,
        "bargain": {
            "total": bargain_total,
            "success": bargain_success,
            "success_rate": round(bargain_success / bargain_total * 100, 1) if bargain_total > 0 else 0,
            "total_saved": round(total_saved, 2),
        },
        "lottery": {
            "total": lottery_total,
            "won": lottery_won,
            "win_rate": round(lottery_won / lottery_total * 100, 1) if lottery_total > 0 else 0,
        },
        "today": {
            "new_items": today_items,
            "new_bargains": today_bargains,
        },
    }


@router.get("/price-distribution")
async def get_price_distribution(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """获取价格分布数据"""
    conditions = [Item.is_active == True]
    if category:
        conditions.append(Item.category == category)

    stmt = select(Item.price).where(and_(*conditions))
    result = await db.execute(stmt)
    prices = [row[0] for row in result.all()]

    if not prices:
        return {"buckets": [], "counts": []}

    # 价格分桶
    buckets = [
        (0, 100), (100, 500), (500, 1000), (1000, 3000),
        (3000, 5000), (5000, 10000), (10000, 20000),
        (20000, 50000), (50000, 100000), (100000, float("inf")),
    ]

    distribution = []
    for low, high in buckets:
        count = sum(1 for p in prices if low <= p < high)
        label = f"{low}-{high}" if high != float("inf") else f"{low}+"
        distribution.append({"range": label, "count": count})

    return {"distribution": distribution, "total": len(prices)}


@router.get("/diff-analysis")
async def get_diff_analysis(db: AsyncSession = Depends(get_db)):
    """获取差价分析数据"""
    stmt = select(
        Item.category,
        func.avg(Item.price_diff_ratio).label("avg_diff"),
        func.count(Item.id).label("count"),
        func.sum(
            func.case((Item.price_diff_ratio >= 0.10, 1), else_=0)
        ).label("high_diff_count"),
    ).where(
        and_(Item.is_active == True, Item.price_diff_ratio.isnot(None))
    ).group_by(Item.category)

    result = await db.execute(stmt)
    return [
        {
            "category": row.category,
            "avg_diff": round(row.avg_diff * 100, 2) if row.avg_diff else 0,
            "total": row.count,
            "high_diff_count": row.high_diff_count,
            "high_diff_ratio": round(row.high_diff_count / row.count * 100, 1) if row.count > 0 else 0,
        }
        for row in result.all()
    ]


@router.get("/bargain-trend")
async def get_bargain_trend(days: int = Query(7, ge=1, le=30), db: AsyncSession = Depends(get_db)):
    """获取还价趋势"""
    cutoff = datetime.utcnow() - timedelta(days=days)
    stmt = select(
        func.date(Bargain.started_at).label("date"),
        func.count(Bargain.id).label("total"),
        func.sum(func.case((Bargain.status == BargainStatus.ACCEPTED.value, 1), else_=0)).label("success"),
    ).where(Bargain.started_at >= cutoff).group_by(func.date(Bargain.started_at)).order_by("date")

    result = await db.execute(stmt)
    return [
        {"date": str(row.date), "total": row.total, "success": row.success}
        for row in result.all()
    ]


@router.get("/lottery-trend")
async def get_lottery_trend(days: int = Query(7, ge=1, le=30), db: AsyncSession = Depends(get_db)):
    """获取抽签趋势"""
    cutoff = datetime.utcnow() - timedelta(days=days)
    stmt = select(
        func.date(Lottery.created_at).label("date"),
        func.count(Lottery.id).label("total"),
        func.sum(func.case((Lottery.status == LotteryStatus.WON.value, 1), else_=0)).label("won"),
    ).where(Lottery.created_at >= cutoff).group_by(func.date(Lottery.created_at)).order_by("date")

    result = await db.execute(stmt)
    return [
        {"date": str(row.date), "total": row.total, "won": row.won}
        for row in result.all()
    ]


@router.get("/server-ranking")
async def get_server_ranking(db: AsyncSession = Depends(get_db)):
    """获取服务器排名（按物品数量）"""
    stmt = select(
        Item.server_name,
        func.count(Item.id).label("count"),
        func.avg(Item.price).label("avg_price"),
    ).where(Item.is_active == True).group_by(Item.server_name).order_by(
        func.count(Item.id).desc()
    ).limit(20)

    result = await db.execute(stmt)
    return [
        {"server": row.server_name, "count": row.count, "avg_price": round(row.avg_price or 0, 2)}
        for row in result.all()
    ]


@router.get("/collection-status")
async def get_collection_status(db: AsyncSession = Depends(get_db)):
    """获取采集任务状态"""
    stmt = select(CollectionTask).order_by(CollectionTask.started_at.desc()).limit(50)
    result = await db.execute(stmt)
    tasks = result.scalars().all()

    return [
        {
            "id": t.id,
            "server_name": t.server_name,
            "category": t.category,
            "status": t.status,
            "items_collected": t.items_collected,
            "items_new": t.items_new,
            "error_message": t.error_message,
            "started_at": t.started_at.isoformat() if t.started_at else None,
            "completed_at": t.completed_at.isoformat() if t.completed_at else None,
        }
        for t in tasks
    ]