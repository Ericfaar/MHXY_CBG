"""
API路由 - 数据导出
"""
import csv
import io
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Item, Bargain, BargainStatus, Lottery, LotteryStatus

router = APIRouter(prefix="/api/export", tags=["数据导出"])


@router.get("/items/csv")
async def export_items_csv(
    category: Optional[str] = Query(None),
    server_name: Optional[str] = Query(None),
    min_diff: Optional[float] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """导出物品数据为CSV"""
    conditions = [Item.is_active == True]
    if category:
        conditions.append(Item.category == category)
    if server_name:
        conditions.append(Item.server_name == server_name)
    if min_diff is not None:
        conditions.append(Item.price_diff_ratio >= min_diff)

    stmt = select(Item).where(and_(*conditions)).order_by(Item.price_diff_ratio.desc()).limit(5000)
    result = await db.execute(stmt)
    items = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "物品ID", "分类", "名称", "服务器", "标价", "AI估价", "差价比例(%)",
        "稀有度评分", "卖家", "浏览数", "收藏数", "采集时间"
    ])
    for item in items:
        writer.writerow([
            item.cbg_item_id,
            item.category,
            item.name,
            item.server_name,
            item.price,
            item.estimated_price or "",
            round(item.price_diff_ratio * 100, 2) if item.price_diff_ratio else "",
            round(item.rarity_score, 1) if item.rarity_score else "",
            item.seller_name or "",
            item.view_count or 0,
            item.collect_count or 0,
            item.collected_at.isoformat() if item.collected_at else "",
        ])

    output.seek(0)
    filename = f"items_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/bargains/csv")
async def export_bargains_csv(
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """导出还价记录为CSV"""
    conditions = []
    if status:
        conditions.append(Bargain.status == status)

    stmt = select(Bargain).where(and_(*conditions)).order_by(Bargain.started_at.desc()).limit(5000)
    result = await db.execute(stmt)
    bargains = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "物品ID", "状态", "原始标价", "AI估价", "还价轮次",
        "最终成交价", "节省金额", "开始时间", "完成时间"
    ])
    for b in bargains:
        writer.writerow([
            b.id,
            b.cbg_item_id,
            b.status,
            b.original_price,
            b.estimated_price,
            f"{b.current_round}/{b.max_rounds}",
            b.final_price or "",
            b.saved_amount or "",
            b.started_at.isoformat() if b.started_at else "",
            b.completed_at.isoformat() if b.completed_at else "",
        ])

    output.seek(0)
    filename = f"bargains_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/lotteries/csv")
async def export_lotteries_csv(
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """导出抽签记录为CSV"""
    conditions = []
    if status:
        conditions.append(Lottery.status == status)

    stmt = select(Lottery).where(and_(*conditions)).order_by(Lottery.created_at.desc()).limit(5000)
    result = await db.execute(stmt)
    lotteries = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "物品ID", "状态", "优先级评分", "参与价格", "AI估价",
        "差价比例(%)", "中签价格", "结果时间", "参与时间"
    ])
    for l in lotteries:
        writer.writerow([
            l.id,
            l.cbg_item_id,
            l.status,
            round(l.priority_score, 2) if l.priority_score else "",
            l.enter_price,
            l.estimated_price,
            round(l.diff_ratio * 100, 2) if l.diff_ratio else "",
            l.purchase_price or "",
            l.result_time.isoformat() if l.result_time else "",
            l.created_at.isoformat() if l.created_at else "",
        ])

    output.seek(0)
    filename = f"lotteries_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )