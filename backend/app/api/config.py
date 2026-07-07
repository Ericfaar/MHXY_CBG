"""
API路由 - 配置管理
"""
from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.config import settings

router = APIRouter(prefix="/api/config", tags=["配置管理"])


class ConfigResponse(BaseModel):
    """系统配置项"""
    # 采集配置
    cbg_cookie: str = ""
    cbg_use_real_api: bool = True
    collect_interval_minutes: int
    concurrent_servers: int
    request_timeout: int
    max_retries: int
    collect_servers_per_category: int
    # AI估价配置
    ai_price_diff_threshold: float
    ai_history_days: int
    ai_model_update_interval_hours: int
    # 还价配置
    bargain_max_rounds: int
    bargain_min_amount: float
    bargain_rate_steps: list
    bargain_min_diff_ratio: float
    # 抽签配置
    lottery_max_participants: int
    lottery_min_price: float
    lottery_max_price: float
    lottery_diff_priority_weight: float
    lottery_rarity_priority_weight: float
    lottery_supply_priority_weight: float
    # 定时任务
    scheduler_collect_cron: str
    scheduler_valuation_cron: str
    scheduler_bargain_cron: str
    scheduler_lottery_cron: str


class ConfigUpdateRequest(BaseModel):
    """可更新的配置项"""
    cbg_cookie: Optional[str] = None
    cbg_use_real_api: Optional[bool] = None
    collect_interval_minutes: Optional[int] = None
    concurrent_servers: Optional[int] = None
    request_timeout: Optional[int] = None
    max_retries: Optional[int] = None
    collect_servers_per_category: Optional[int] = None
    ai_price_diff_threshold: Optional[float] = None
    ai_history_days: Optional[int] = None
    bargain_max_rounds: Optional[int] = None
    bargain_min_amount: Optional[float] = None
    bargain_rate_steps: Optional[list] = None
    bargain_min_diff_ratio: Optional[float] = None
    lottery_max_participants: Optional[int] = None
    lottery_min_price: Optional[float] = None
    lottery_max_price: Optional[float] = None
    lottery_diff_priority_weight: Optional[float] = None
    lottery_rarity_priority_weight: Optional[float] = None
    lottery_supply_priority_weight: Optional[float] = None
    scheduler_collect_cron: Optional[str] = None
    scheduler_valuation_cron: Optional[str] = None
    scheduler_bargain_cron: Optional[str] = None
    scheduler_lottery_cron: Optional[str] = None


@router.get("/", response_model=ConfigResponse)
async def get_config():
    """获取当前系统配置"""
    return ConfigResponse(
        cbg_cookie="***" if settings.cbg_cookie else "",
        cbg_use_real_api=settings.cbg_use_real_api,
        collect_interval_minutes=settings.collect_interval_minutes,
        concurrent_servers=settings.concurrent_servers,
        request_timeout=settings.request_timeout,
        max_retries=settings.max_retries,
        collect_servers_per_category=settings.collect_servers_per_category,
        ai_price_diff_threshold=settings.ai_price_diff_threshold,
        ai_history_days=settings.ai_history_days,
        ai_model_update_interval_hours=settings.ai_model_update_interval_hours,
        bargain_max_rounds=settings.bargain_max_rounds,
        bargain_min_amount=settings.bargain_min_amount,
        bargain_rate_steps=settings.bargain_rate_steps,
        bargain_min_diff_ratio=settings.bargain_min_diff_ratio,
        lottery_max_participants=settings.lottery_max_participants,
        lottery_min_price=settings.lottery_min_price,
        lottery_max_price=settings.lottery_max_price,
        lottery_diff_priority_weight=settings.lottery_diff_priority_weight,
        lottery_rarity_priority_weight=settings.lottery_rarity_priority_weight,
        lottery_supply_priority_weight=settings.lottery_supply_priority_weight,
        scheduler_collect_cron=settings.scheduler_collect_cron,
        scheduler_valuation_cron=settings.scheduler_valuation_cron,
        scheduler_bargain_cron=settings.scheduler_bargain_cron,
        scheduler_lottery_cron=settings.scheduler_lottery_cron,
    )


@router.put("/")
async def update_config(req: ConfigUpdateRequest):
    """更新系统配置（热更新）"""
    updates = req.model_dump(exclude_none=True)
    for key, value in updates.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
    return {"message": "配置已更新", "updated_fields": list(updates.keys())}


@router.get("/servers")
async def get_server_list():
    """获取服务器列表"""
    return {"servers": settings.game_servers, "count": len(settings.game_servers)}


@router.get("/rarity-scores")
async def get_rarity_scores():
    """获取稀有度评分配置"""
    return {"rarity_scores": settings.rarity_scores}


class AuthConfigRequest(BaseModel):
    """CBG认证配置"""
    cookie: str

@router.post("/auth")
async def set_cbg_auth(req: AuthConfigRequest):
    """设置CBG Cookie"""
    settings.cbg_cookie = req.cookie
    return {"message": "CBG Cookie已设置", "length": len(req.cookie)}

@router.get("/auth")
async def get_cbg_auth_status():
    """获取CBG认证状态"""
    has_cookie = bool(settings.cbg_cookie)
    return {
        "has_cookie": has_cookie,
        "use_real_api": settings.cbg_use_real_api,
        "cookie_length": len(settings.cbg_cookie) if has_cookie else 0,
    }