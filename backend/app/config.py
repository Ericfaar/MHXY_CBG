"""
系统配置管理
"""
from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # 应用配置
    app_name: str = "MHXY_CBG 自动还价与抽签系统"
    app_version: str = "1.0.0"
    debug: bool = True

    # 数据库
    database_url: str = "sqlite+aiosqlite:///./data/mhxy_cbg.db"

    # 藏宝阁采集配置
    cbg_base_url: str = "https://cbg-xyq.res.netease.com"
    cbg_cookie: str = ""  # CBG登录Cookie，从浏览器获取
    cbg_use_real_api: bool = True  # 是否使用真实API（需要Cookie）
    collect_interval_minutes: int = 5
    concurrent_servers: int = 10
    request_timeout: int = 30
    max_retries: int = 3
    collect_servers_per_category: int = 50  # 每个分类采集的服务器数量

    # 梦幻西游服务器列表（主要服务器）
    game_servers: List[str] = [
        "紫禁城", "2008", "生日快乐", "钓鱼岛", "兰亭序",
        "再续前缘", "将军", "青花瓷", "珍宝阁", "西栅老街",
        "曲阜孔庙", "明秀园", "沂水雪山", "千里之外", "罗浮山",
        "流花湖", "齐云楼", "苏堤春晓", "绍兴兰亭", "小梅沙",
        "太和殿", "白云山", "慈光阁", "喜大普奔", "百花村",
        "燕赵风云", "世界之窗", "德阳文庙", "姑苏城", "蓬莱岛",
    ]

    # AI估价配置
    ai_price_diff_threshold: float = 0.05  # 差价阈值5%
    ai_history_days: int = 30  # 历史数据参考天数
    ai_model_update_interval_hours: int = 24

    # 还价策略配置
    bargain_max_rounds: int = 3  # 最大还价轮次
    bargain_min_amount: float = 100.0  # 最低还价金额（元）
    bargain_rate_steps: List[float] = [0.85, 0.90, 0.95]  # 每轮还价比例
    bargain_min_diff_ratio: float = 0.03  # 触发还价的最小差价比例

    # 抽签策略配置
    lottery_max_participants: int = 100  # 每轮最大参与物品数
    lottery_min_price: float = 50.0  # 参与抽签最低价格
    lottery_max_price: float = 50000.0  # 参与抽签最高价格
    lottery_diff_priority_weight: float = 0.5  # 差价权重
    lottery_rarity_priority_weight: float = 0.3  # 稀有度权重
    lottery_supply_priority_weight: float = 0.2  # 供需权重

    # 物品分类稀有度评分
    rarity_scores: dict = {
        "角色": {"base": 3, "special_title": 2, "rare_skill": 3},
        "召唤兽": {"base": 2, "special_skill": 3, "full_skill": 3, "mutated": 2},
        "装备": {"base": 2, "wjb": 5, "high_damage": 4, "special_effect": 3},
        "灵饰": {"base": 2, "triple_attr": 5, "high_value": 3},
        "梦幻币": {"base": 1},
    }

    # 定时任务配置
    scheduler_collect_cron: str = "*/5 * * * *"  # 每5分钟采集
    scheduler_valuation_cron: str = "*/10 * * * *"  # 每10分钟估价
    scheduler_bargain_cron: str = "*/3 * * * *"  # 每3分钟还价
    scheduler_lottery_cron: str = "0 * * * *"  # 每小时抽签

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()