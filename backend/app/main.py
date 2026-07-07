"""
FastAPI 主入口 - 梦幻西游藏宝阁自动还价与抽签系统
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import settings
from app.database import init_db, async_session
from app.api import items, bargains, lotteries, stats, ws, logs, config, export, transactions, accounts
from app.decision_engine import TaskScheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库和定时任务
    await init_db()
    scheduler = AsyncIOScheduler(timezone="Asia/Shanghai")

    task_scheduler = TaskScheduler(async_session)

    # 注册定时任务
    scheduler.add_job(
        task_scheduler.run_collection,
        "cron",
        minute="*/5",
        id="data_collection",
        name="数据采集",
    )
    scheduler.add_job(
        task_scheduler.run_valuation,
        "cron",
        minute="*/10",
        id="ai_valuation",
        name="AI估价",
    )
    scheduler.add_job(
        task_scheduler.run_bargain,
        "cron",
        minute="*/3",
        id="bargain_cycle",
        name="自动还价",
    )
    scheduler.add_job(
        task_scheduler.run_lottery,
        "cron",
        hour="*",
        minute="0",
        id="lottery_cycle",
        name="自动抽签",
    )

    scheduler.start()
    app.state.scheduler = scheduler
    app.state.task_scheduler = task_scheduler

    yield

    # 关闭时清理
    scheduler.shutdown(wait=False)


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="梦幻西游藏宝阁自动还价与抽签系统 - 支持多服务器并发数据采集、AI智能估价、自动化决策执行",
    lifespan=lifespan,
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境应限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(items.router)
app.include_router(bargains.router)
app.include_router(lotteries.router)
app.include_router(stats.router)
app.include_router(ws.router)
app.include_router(logs.router)
app.include_router(config.router)
app.include_router(export.router)
app.include_router(transactions.router)
app.include_router(accounts.router)


@app.get("/")
async def root():
    """系统首页"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "items": "/api/items/",
            "bargains": "/api/bargains/",
            "lotteries": "/api/lotteries/",
            "stats": "/api/stats/",
            "logs": "/api/logs/",
            "config": "/api/config/",
            "websocket": "/ws/{channel}",
        },
    }


@app.get("/api/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "timestamp": "OK"}


@app.post("/api/trigger/collection")
async def trigger_collection(background_tasks: BackgroundTasks):
    """手动触发数据采集"""
    scheduler = app.state.task_scheduler
    background_tasks.add_task(scheduler.run_collection)
    return {"message": "数据采集任务已触发"}


@app.post("/api/trigger/valuation")
async def trigger_valuation(background_tasks: BackgroundTasks):
    """手动触发AI估价"""
    scheduler = app.state.task_scheduler
    background_tasks.add_task(scheduler.run_valuation)
    return {"message": "AI估价任务已触发"}


@app.post("/api/trigger/bargain")
async def trigger_bargain(background_tasks: BackgroundTasks):
    """手动触发还价"""
    scheduler = app.state.task_scheduler
    background_tasks.add_task(scheduler.run_bargain)
    return {"message": "还价任务已触发"}


@app.post("/api/trigger/lottery")
async def trigger_lottery(background_tasks: BackgroundTasks):
    """手动触发抽签"""
    scheduler = app.state.task_scheduler
    background_tasks.add_task(scheduler.run_lottery)
    return {"message": "抽签任务已触发"}


@app.post("/api/trigger/full-cycle")
async def trigger_full_cycle(background_tasks: BackgroundTasks):
    """手动触发完整流程"""
    scheduler = app.state.task_scheduler
    background_tasks.add_task(scheduler.run_full_cycle)
    return {"message": "完整流程已触发"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.debug)