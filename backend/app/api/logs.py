"""
API路由 - 系统日志与监控
"""
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import SystemLog, CollectionTask

router = APIRouter(prefix="/api/logs", tags=["系统日志"])


@router.get("/")
async def list_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    level: Optional[str] = Query(None, description="日志级别: INFO/WARNING/ERROR"),
    module: Optional[str] = Query(None, description="模块名称"),
    hours: int = Query(24, ge=1, le=168, description="最近N小时"),
    db: AsyncSession = Depends(get_db),
):
    """获取系统日志"""
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    conditions = [SystemLog.created_at >= cutoff]
    if level:
        conditions.append(SystemLog.level == level.upper())
    if module:
        conditions.append(SystemLog.module == module)

    count_stmt = select(func.count(SystemLog.id)).where(and_(*conditions))
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    stmt = select(SystemLog).where(and_(*conditions)).order_by(
        desc(SystemLog.created_at)
    ).offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(stmt)
    logs = result.scalars().all()

    return {
        "items": [
            {
                "id": l.id,
                "level": l.level,
                "module": l.module,
                "message": l.message,
                "detail": l.detail,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/stats")
async def get_log_stats(hours: int = Query(24, ge=1, le=168), db: AsyncSession = Depends(get_db)):
    """获取日志统计"""
    cutoff = datetime.utcnow() - timedelta(hours=hours)

    # 按级别统计
    level_stmt = select(
        SystemLog.level, func.count(SystemLog.id)
    ).where(SystemLog.created_at >= cutoff).group_by(SystemLog.level)
    level_result = await db.execute(level_stmt)
    level_stats = {row[0]: row[1] for row in level_result.all()}

    # 按模块统计
    module_stmt = select(
        SystemLog.module, func.count(SystemLog.id)
    ).where(SystemLog.created_at >= cutoff).group_by(SystemLog.module)
    module_result = await db.execute(module_stmt)
    module_stats = {row[0]: row[1] for row in module_result.all()}

    # 错误率
    total = sum(level_stats.values())
    error_count = level_stats.get("ERROR", 0)
    warning_count = level_stats.get("WARNING", 0)

    return {
        "total_logs": total,
        "level_stats": level_stats,
        "module_stats": module_stats,
        "error_rate": round(error_count / total * 100, 2) if total > 0 else 0,
        "warning_rate": round(warning_count / total * 100, 2) if total > 0 else 0,
    }


@router.get("/collection-tasks")
async def list_collection_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """获取采集任务记录"""
    conditions = []
    if status:
        conditions.append(CollectionTask.status == status)

    count_stmt = select(func.count(CollectionTask.id)).where(and_(*conditions))
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()

    stmt = select(CollectionTask).where(and_(*conditions)).order_by(
        desc(CollectionTask.started_at)
    ).offset((page - 1) * page_size).limit(page_size)

    result = await db.execute(stmt)
    tasks = result.scalars().all()

    return {
        "items": [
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
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/collection-summary")
async def get_collection_summary(hours: int = Query(24, ge=1, le=168), db: AsyncSession = Depends(get_db)):
    """获取采集任务汇总"""
    cutoff = datetime.utcnow() - timedelta(hours=hours)

    summary_stmt = select(
        func.count(CollectionTask.id).label("total"),
        func.sum(CollectionTask.items_collected).label("total_collected"),
        func.sum(CollectionTask.items_new).label("total_new"),
        func.count(func.case((CollectionTask.status == "completed", 1))).label("completed"),
        func.count(func.case((CollectionTask.status != "completed", 1))).label("failed"),
    ).where(CollectionTask.started_at >= cutoff)

    result = await db.execute(summary_stmt)
    row = result.one()

    return {
        "total_tasks": row.total,
        "total_collected": row.total_collected or 0,
        "total_new": row.total_new or 0,
        "completed": row.completed,
        "failed": row.failed,
        "success_rate": round(row.completed / row.total * 100, 1) if row.total > 0 else 0,
    }