"""
数据采集核心模块：多服务器并发抓取与数据去重
支持真实API采集 + 模拟数据降级
"""
# 导出真实采集器（优先使用）
from app.collector.real_fetcher import RealCBGFetcher, MockDataFallback  # noqa: F401

import asyncio
import hashlib
import random
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Item, ItemCategory, CollectionTask, SystemLog
from app.exceptions import DataCollectionError, ParseError, RateLimitError


class CBGFetcher:
    """藏宝阁数据抓取器"""

    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.semaphore = asyncio.Semaphore(settings.concurrent_servers)
        self._rate_limit_tracker: Dict[str, float] = {}

    async def fetch_all_servers(self, categories: Optional[List[str]] = None) -> Dict[str, Any]:
        """并发抓取所有服务器的数据"""
        if categories is None:
            categories = [c.value for c in ItemCategory]

        total_new = 0
        total_collected = 0
        errors = []

        tasks = []
        for server in settings.game_servers:
            for category in categories:
                tasks.append(self._fetch_server_category(server, category))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                errors.append(str(result))
            elif result:
                total_new += result.get("new", 0)
                total_collected += result.get("collected", 0)

        # 记录采集日志
        await self._log_collection(
            total_collected=total_collected,
            total_new=total_new,
            server_count=len(settings.game_servers),
            error_count=len(errors),
        )

        return {
            "total_servers": len(settings.game_servers),
            "total_collected": total_collected,
            "total_new": total_new,
            "errors": errors,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def _fetch_server_category(self, server: str, category: str) -> Optional[Dict[str, int]]:
        """抓取单个服务器的单个分类数据"""
        async with self.semaphore:
            async with self.session_factory() as db:
                try:
                    # 检查限流
                    await self._check_rate_limit(server)

                    # 创建采集任务记录
                    task_record = CollectionTask(
                        server_name=server,
                        category=category,
                        status="running",
                    )
                    db.add(task_record)
                    await db.commit()

                    # 模拟数据采集（实际应调用藏宝阁API）
                    raw_items = await self._fetch_raw_data(server, category)

                    # 解析并入库
                    new_count = 0
                    for raw_item in raw_items:
                        try:
                            is_new = await self._process_item(db, raw_item, server, category)
                            if is_new:
                                new_count += 1
                        except Exception:
                            continue

                    # 更新任务记录
                    task_record.status = "completed"
                    task_record.items_collected = len(raw_items)
                    task_record.items_new = new_count
                    task_record.completed_at = datetime.utcnow()
                    await db.commit()

                    return {"collected": len(raw_items), "new": new_count}

                except RateLimitError:
                    raise
                except Exception as e:
                    raise DataCollectionError(
                        f"采集失败 [{server}/{category}]: {str(e)}",
                        server=server,
                    )

    async def _fetch_raw_data(self, server: str, category: str) -> List[Dict[str, Any]]:
        """
        从藏宝阁API获取原始数据
        实际项目中应调用藏宝阁的真实API接口
        """
        # 模拟网络延迟
        await asyncio.sleep(random.uniform(0.1, 0.5))

        # 模拟不同服务器和分类的数据量
        item_count = random.randint(20, 100)

        items = []
        for i in range(item_count):
            items.append(self._generate_mock_item(server, category, i))

        return items

    def _generate_mock_item(self, server: str, category: str, index: int) -> Dict[str, Any]:
        """生成模拟物品数据（用于演示，实际应替换为真实API调用）"""
        category_names = {
            "角色": ["大唐官府弟子", "龙宫弟子", "普陀山弟子", "魔王寨弟子", "方寸山弟子",
                     "化生寺弟子", "女儿村弟子", "天宫弟子", "五庄观弟子", "狮驼岭弟子"],
            "召唤兽": ["变异鬼将", "全红须弥画魂", "力劈大力金刚", "善恶吸血鬼", "须弥持国巡守",
                       "全红连善童子", "死亡法防幽灵", "高速净瓶", "壁垒狂豹", "千速泪妖"],
            "装备": ["150级无级别剑", "160级破血头盔", "140级愤怒腰带", "150级晶清项链",
                     "160级罗汉鞋子", "130级野兽之力衣服", "140级流云诀武器", "150级光辉之甲",
                     "120级放下屠刀", "110级慈航普度"],
            "灵饰": ["140三法伤戒指", "140三速度耳饰", "120双气血一防御手镯", "120双防御一气血配饰",
                     "100三伤害戒指", "100三治疗耳饰", "80级三格挡手镯", "80级三抗封配饰",
                     "60级双封印戒指", "60级双法爆耳饰"],
            "梦幻币": ["3000万梦幻币", "5000万梦幻币", "1亿梦幻币", "2亿梦幻币", "500万梦幻币",
                       "1000万梦幻币", "8000万梦幻币", "1.5亿梦幻币", "3亿梦幻币", "2000万梦幻币"],
        }

        names = category_names.get(category, ["未知物品"])
        name = random.choice(names)

        # 生成唯一ID
        raw_id = f"{server}_{category}_{index}_{int(time.time())}"
        cbg_id = hashlib.md5(raw_id.encode()).hexdigest()[:16]

        # 根据分类生成价格
        price_ranges = {
            "角色": (100, 50000),
            "召唤兽": (50, 30000),
            "装备": (100, 100000),
            "灵饰": (50, 50000),
            "梦幻币": (100, 5000),
        }
        min_p, max_p = price_ranges.get(category, (10, 1000))
        price = round(random.uniform(min_p, max_p), 2)

        sellers = ["藏宝阁大佬", "梦幻商人", "退坑玩家", "职业卖家", "散人玩家",
                    "土豪玩家", "平民玩家", "收藏家", "投资客", "游戏达人"]

        return {
            "cbg_item_id": cbg_id,
            "name": name,
            "price": price,
            "original_price": price * random.uniform(1.0, 1.3),
            "seller_name": random.choice(sellers),
            "seller_level": random.randint(60, 175),
            "description": f"{server}服务器 {category} {name}",
            "detail_attrs": self._generate_detail_attrs(category, name),
            "image_url": f"https://cbg-xyq.res.netease.com/images/{cbg_id}.jpg",
            "listing_time": datetime.utcnow() - timedelta(hours=random.randint(1, 168)),
            "expire_time": datetime.utcnow() + timedelta(days=random.randint(1, 14)),
            "view_count": random.randint(10, 5000),
            "collect_count": random.randint(0, 500),
        }

    def _generate_detail_attrs(self, category: str, name: str) -> Dict[str, Any]:
        """生成详细属性"""
        if category == "角色":
            return {
                "level": random.randint(69, 175),
                "school": random.choice(["大唐官府", "龙宫", "普陀山", "魔王寨", "方寸山"]),
                "skills": random.randint(5, 7),
                "cultivation": random.randint(10, 25),
                "title": random.choice(["无", "武状元", "三界菁英", "首席弟子"]),
            }
        elif category == "召唤兽":
            return {
                "level": random.randint(30, 180),
                "growth": round(random.uniform(1.1, 1.3), 3),
                "skills": random.randint(4, 12),
                "aptitude_attack": random.randint(1200, 1650),
                "aptitude_defense": random.randint(1200, 1600),
                "aptitude_hp": random.randint(3000, 6000),
                "aptitude_speed": random.randint(1200, 1600),
                "is_mutated": random.choice([True, False]),
            }
        elif category == "装备":
            return {
                "level": random.choice([60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160]),
                "equip_type": random.choice(["武器", "头盔", "项链", "衣服", "腰带", "鞋子"]),
                "damage": random.randint(300, 1000),
                "defense": random.randint(50, 300),
                "special_effect": random.choice(["无级别限制", "破血狂攻", "晶清诀", "罗汉金钟", "愤怒", "无"]),
                "gem_level": random.randint(0, 15),
            }
        elif category == "灵饰":
            return {
                "level": random.choice([60, 80, 100, 120, 140]),
                "accessory_type": random.choice(["戒指", "耳饰", "手镯", "配饰"]),
                "attr1": random.choice(["伤害", "法术伤害", "速度", "气血", "防御", "封印命中"]),
                "attr2": random.choice(["伤害", "法术伤害", "速度", "气血", "防御", "封印命中"]),
                "attr3": random.choice(["伤害", "法术伤害", "速度", "气血", "防御", "封印命中", "无"]),
                "star_level": random.randint(1, 5),
            }
        elif category == "梦幻币":
            return {
                "amount_type": random.choice(["万", "亿"]),
                "unit_price": round(random.uniform(0.06, 0.12), 4),
            }
        return {}

    async def _process_item(self, db, raw_item: Dict[str, Any], server: str, category: str) -> bool:
        """处理单个物品数据，去重后入库"""
        cbg_id = raw_item["cbg_item_id"]

        # 检查是否已存在
        stmt = select(Item).where(Item.cbg_item_id == cbg_id)
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            # 更新现有记录
            existing.price = raw_item["price"]
            existing.view_count = raw_item.get("view_count", 0)
            existing.collect_count = raw_item.get("collect_count", 0)
            existing.updated_at = datetime.utcnow()
            existing.is_active = True
            await db.commit()
            return False
        else:
            # 新增记录
            item = Item(
                cbg_item_id=cbg_id,
                category=category,
                name=raw_item["name"],
                server_name=server,
                price=raw_item["price"],
                original_price=raw_item.get("original_price"),
                seller_name=raw_item.get("seller_name"),
                seller_level=raw_item.get("seller_level"),
                description=raw_item.get("description"),
                detail_attrs=raw_item.get("detail_attrs"),
                image_url=raw_item.get("image_url"),
                listing_time=raw_item.get("listing_time"),
                expire_time=raw_item.get("expire_time"),
                view_count=raw_item.get("view_count", 0),
                collect_count=raw_item.get("collect_count", 0),
            )
            db.add(item)
            await db.commit()
            return True

    async def _check_rate_limit(self, server: str):
        """检查请求频率限制"""
        now = time.time()
        if server in self._rate_limit_tracker:
            elapsed = now - self._rate_limit_tracker[server]
            if elapsed < 1.0:  # 同一服务器请求间隔至少1秒
                await asyncio.sleep(1.0 - elapsed)
        self._rate_limit_tracker[server] = time.time()

    async def _log_collection(self, total_collected: int, total_new: int, server_count: int, error_count: int):
        """记录采集日志"""
        async with self.session_factory() as db:
            log = SystemLog(
                level="INFO" if error_count == 0 else "WARNING",
                module="DataCollector",
                message=f"数据采集完成: {server_count}个服务器, 采集{total_collected}条, 新增{total_new}条",
                detail={
                    "total_collected": total_collected,
                    "total_new": total_new,
                    "server_count": server_count,
                    "error_count": error_count,
                },
            )
            db.add(log)
            await db.commit()


class DataDeduplicator:
    """数据去重器"""

    @staticmethod
    def generate_item_hash(item_data: Dict[str, Any]) -> str:
        """生成物品唯一哈希"""
        key_fields = [
            item_data.get("category", ""),
            item_data.get("name", ""),
            item_data.get("server_name", ""),
            str(item_data.get("price", 0)),
            str(item_data.get("detail_attrs", {})),
        ]
        raw = "|".join(key_fields)
        return hashlib.sha256(raw.encode()).hexdigest()

    @staticmethod
    async def cleanup_duplicates(db: AsyncSession):
        """清理数据库中的重复记录"""
        stmt = select(Item).order_by(Item.cbg_item_id, Item.collected_at.desc())
        result = await db.execute(stmt)
        items = result.scalars().all()

        seen = set()
        duplicates = []
        for item in items:
            if item.cbg_item_id in seen:
                duplicates.append(item)
            else:
                seen.add(item.cbg_item_id)

        for dup in duplicates:
            await db.delete(dup)

        await db.commit()
        return len(duplicates)