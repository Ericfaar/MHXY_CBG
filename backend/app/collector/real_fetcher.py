"""
藏宝阁真实数据采集器 - 对接 xyq.cbg.163.com 真实API
通过 recommend.py 接口获取数据，支持多账号Cookie轮换，失败降级为模拟数据
"""
import asyncio
import hashlib
import json
import random
import re
import time
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

import httpx
from sqlalchemy import select, update as sql_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Item, ItemCategory, CBGAccount, CollectionTask, SystemLog
from app.exceptions import DataCollectionError, RateLimitError, ParseError


# ─── 藏宝阁API端点定义 ───
CBG_BASE = "https://xyq.cbg.163.com"
CBG_RECOMMEND_API = f"{CBG_BASE}/cgi-bin/recommend.py"
CBG_SERVER_LIST_JS = "https://cbg-xyq.res.netease.com/js/server_list_data.js"

# 各分类对应的 search_type 参数（用于 recommend.py）
CATEGORY_SEARCH_TYPE = {
    "角色": "overall_search_role",
    "召唤兽": "overall_search_pet",
    "装备": "overall_search_equip",
    "灵饰": "overall_search_equip",
    "梦幻币": "overall_search_equip",
}

# 默认请求头
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Referer": f"{CBG_BASE}/",
}


class AccountRotator:
    """多账号Cookie轮换器

    从数据库加载活跃账号，随机分配Cookie给每个请求，
    自动处理Cookie过期并标记失效账号。
    """

    def __init__(self):
        self._accounts: List[Dict[str, Any]] = []
        self._lock = asyncio.Lock()
        self._dead: set = set()  # 已失效的账号ID，本轮不再使用

    async def load(self, session_factory) -> int:
        """从数据库加载所有活跃的有效账号"""
        async with session_factory() as db:
            stmt = select(CBGAccount).where(
                CBGAccount.is_active == True,
                CBGAccount.status == "active",
            )
            result = await db.execute(stmt)
            accounts = result.scalars().all()

            self._accounts = [
                {"id": a.id, "name": a.name, "cookie": a.cookie}
                for a in accounts
            ]
            self._dead.clear()
            return len(self._accounts)

    def pick(self) -> Optional[Dict[str, Any]]:
        """随机选取一个可用账号"""
        alive = [a for a in self._accounts if a["id"] not in self._dead]
        if not alive:
            return None
        return random.choice(alive)

    def mark_dead(self, account_id: int):
        """标记账号失效（Cookie过期）"""
        self._dead.add(account_id)

    async def inc_usage(self, session_factory, account_id: int):
        """增加账号使用次数"""
        async with session_factory() as db:
            stmt = sql_update(CBGAccount).where(CBGAccount.id == account_id).values(
                usage_count=CBGAccount.usage_count + 1,
                last_checked_at=datetime.utcnow(),
            )
            await db.execute(stmt)
            await db.commit()

    async def mark_expired(self, session_factory, account_id: int):
        """标记账号为过期"""
        async with session_factory() as db:
            stmt = sql_update(CBGAccount).where(CBGAccount.id == account_id).values(
                status="expired",
                last_checked_at=datetime.utcnow(),
                last_error="Cookie已过期",
            )
            await db.execute(stmt)
            await db.commit()

    @property
    def is_available(self) -> bool:
        return len(self._accounts) > 0 and len(self._dead) < len(self._accounts)

    @property
    def total_count(self) -> int:
        return len(self._accounts)

    @property
    def alive_count(self) -> int:
        return len(self._accounts) - len(self._dead)

    @property
    def dead_count(self) -> int:
        return len(self._dead)


class RealCBGFetcher:
    """藏宝阁真实数据采集器

    使用 recommend.py 接口获取数据，支持多账号Cookie轮换。
    从数据库加载活跃账号，随机分配Cookie给每个请求。
    无活跃账号时自动降级为模拟数据。
    """

    def __init__(self, session_factory):
        self.session_factory = session_factory
        self.semaphore = asyncio.Semaphore(settings.concurrent_servers)
        self._rate_limit_tracker: Dict[str, float] = {}
        self._server_cache: Optional[Dict[int, Dict]] = None
        self._http_client: Optional[httpx.AsyncClient] = None
        self._rotator = AccountRotator()
        self._is_authenticated: Optional[bool] = None

    async def _get_client(self, cookie: Optional[str] = None) -> httpx.AsyncClient:
        """获取或创建HTTP客户端（不缓存Cookie，每次请求独立）"""
        headers = dict(DEFAULT_HEADERS)
        if cookie:
            headers["Cookie"] = cookie

        return httpx.AsyncClient(
            timeout=httpx.Timeout(settings.request_timeout),
            headers=headers,
            follow_redirects=True,
        )

    async def close(self):
        """关闭HTTP客户端"""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None

    async def check_auth(self) -> bool:
        """检查是否有可用的CBG账号"""
        if self._is_authenticated is not None:
            return self._is_authenticated

        count = await self._rotator.load(self.session_factory)
        self._is_authenticated = self._rotator.is_available
        return self._is_authenticated

    # ═══════════════════════════════════════════════════════════════
    # 服务器列表
    # ═══════════════════════════════════════════════════════════════

    async def fetch_server_list(self) -> Dict[int, Dict]:
        """从CBG JS文件获取服务器列表（无需认证）"""
        if self._server_cache:
            return self._server_cache

        client = await self._get_client()  # 无需Cookie
        try:
            resp = await client.get(CBG_SERVER_LIST_JS)
            resp.raise_for_status()

            text = resp.text
            match = re.search(r'var server_data\s*=\s*(\{.*?\});', text, re.DOTALL)
            if not match:
                raise ParseError("无法解析服务器列表数据", raw_data=text[:200])

            server_data = json.loads(match.group(1))
            servers = {}

            for area_id, area_data in server_data.items():
                area_info = area_data[0]
                area_name = area_info[0]
                server_list = area_data[1]

                for server_entry in server_list:
                    sid = server_entry[0]
                    name = server_entry[1]
                    servers[sid] = {
                        "server_id": sid,
                        "server_name": name,
                        "area_id": int(area_id) if area_id.isdigit() else 0,
                        "area_name": area_name,
                    }

            self._server_cache = servers
            return servers

        except Exception as e:
            raise DataCollectionError(f"获取服务器列表失败: {e}", server="all")

    # ═══════════════════════════════════════════════════════════════
    # 主采集流程
    # ═══════════════════════════════════════════════════════════════

    async def fetch_all_servers(self, categories: Optional[List[str]] = None) -> Dict[str, Any]:
        """并发抓取所有服务器的数据

        优先使用真实API（需Cookie），未认证或全部失败时降级为模拟数据。
        """
        if categories is None:
            categories = [c.value for c in ItemCategory]

        # 检查认证状态
        is_authed = await self.check_auth()

        if not is_authed:
            return await self._fetch_mock_data(categories)

        # 获取服务器列表
        try:
            all_servers = await self.fetch_server_list()
            server_ids = list(all_servers.keys())
        except Exception:
            server_ids = list(range(1, len(settings.game_servers) + 1))
            all_servers = {}

        total_new = 0
        total_collected = 0
        errors = []

        tasks = []
        limit = min(len(server_ids), settings.collect_servers_per_category)
        for category in categories:
            sample_servers = server_ids[:limit]
            for sid in sample_servers:
                tasks.append(self._fetch_category(category, sid, all_servers.get(sid, {})))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                errors.append(str(result))
            elif result:
                total_new += result.get("new", 0)
                total_collected += result.get("collected", 0)

        # 真实API全部失败 → 降级为模拟数据
        if total_collected == 0 and len(errors) > 0:
            await self._log_collection(
                0, 0, len(server_ids), len(errors), True,
                account_count=self._rotator.total_count,
            )
            await self.close()
            return await self._fetch_mock_data(categories)

        await self._log_collection(
            total_collected, total_new, len(server_ids), len(errors), is_authed,
            account_count=self._rotator.total_count,
        )
        await self.close()

        return {
            "total_servers": len(server_ids),
            "total_collected": total_collected,
            "total_new": total_new,
            "errors": errors,
            "is_real_data": True,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def _fetch_mock_data(self, categories: List[str]) -> Dict[str, Any]:
        """使用模拟数据降级"""
        total_new = 0
        total_collected = 0
        mock = MockDataFallback()

        for server_name in settings.game_servers[:20]:
            for category in categories:
                items = mock.generate_items(server_name, category, count=15)
                async with self.session_factory() as db:
                    for raw_item in items:
                        try:
                            is_new = await self._process_item(db, raw_item, server_name, category)
                            if is_new:
                                total_new += 1
                            total_collected += 1
                        except Exception:
                            continue

        await self._log_collection(total_collected, total_new, len(settings.game_servers[:20]), 0, False)
        await self.close()

        return {
            "total_servers": len(settings.game_servers[:20]),
            "total_collected": total_collected,
            "total_new": total_new,
            "errors": [],
            "is_real_data": False,
            "message": "未配置CBG Cookie，使用模拟数据",
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def _fetch_category(self, category: str, server_id: int, server_info: Dict) -> Optional[Dict[str, int]]:
        """抓取单个分类在指定服务器的数据"""
        async with self.semaphore:
            async with self.session_factory() as db:
                server_name = server_info.get("server_name", f"server_{server_id}")

                try:
                    await self._check_rate_limit(str(server_id))

                    task_record = CollectionTask(
                        server_name=server_name,
                        category=category,
                        status="running",
                    )
                    db.add(task_record)
                    await db.commit()

                    # 调用 recommend.py API
                    raw_items = await self._fetch_recommend(category, server_id, page=1)

                    new_count = 0
                    for raw_item in raw_items:
                        try:
                            is_new = await self._process_item(db, raw_item, server_name, category)
                            if is_new:
                                new_count += 1
                        except Exception:
                            continue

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
                        f"采集失败 [{server_name}/{category}]: {str(e)}",
                        server=server_name,
                    )

    async def _fetch_recommend(self, category: str, server_id: int, page: int = 1) -> List[Dict[str, Any]]:
        """调用 recommend.py API 获取数据（使用账号轮换）"""
        search_type = CATEGORY_SEARCH_TYPE.get(category, "overall_search_equip")
        params = {
            "act": "recommd_by_role",
            "search_type": search_type,
            "server_id": str(server_id),
            "page": str(page),
            "count": "15",
            "view_loc": "overall_search",
        }

        # 尝试多个账号
        max_retries = min(settings.max_retries, self._rotator.alive_count)
        last_error = None

        for attempt in range(max_retries):
            account = self._rotator.pick()
            if not account:
                raise DataCollectionError("无可用账号", server=str(server_id))

            client = await self._get_client(cookie=account["cookie"])
            try:
                resp = await client.get(CBG_RECOMMEND_API, params=params)
                resp.raise_for_status()

                data = resp.json()

                if data.get("status") == 2:
                    # Cookie过期，标记此账号失效，换下一个
                    self._rotator.mark_dead(account["id"])
                    await self._rotator.mark_expired(self.session_factory, account["id"])
                    last_error = f"账号 '{account['name']}' Cookie已过期"
                    continue

                # 成功，记录使用次数
                await self._rotator.inc_usage(self.session_factory, account["id"])

                if data.get("status") != 0 and data.get("status") != 1:
                    return []

                items = data.get("equip_list", [])
                return items

            except httpx.HTTPStatusError as e:
                if e.response.status_code == 429:
                    raise RateLimitError(f"CBG API限流 (server_id={server_id})")
                last_error = f"HTTP {e.response.status_code}"
                continue
            except (json.JSONDecodeError, httpx.RequestError):
                last_error = "请求失败"
                continue
            finally:
                await client.aclose()

        raise DataCollectionError(
            f"所有账号尝试失败: {last_error}", server=str(server_id)
        )

    # ═══════════════════════════════════════════════════════════════
    # 数据解析与入库
    # ═══════════════════════════════════════════════════════════════

    async def _process_item(self, db, raw_item: Dict[str, Any], server: str, category: str) -> bool:
        """解析CBG返回的原始数据并入库"""
        # CBG API 返回的字段: eid, name, price, equip_face_img, serverid, etc.
        cbg_id = str(raw_item.get("eid", raw_item.get("equip_uid", raw_item.get("pet_uid", ""))))
        if not cbg_id:
            return False

        item_info = self._parse_item_info(raw_item, category, server, cbg_id)

        stmt = select(Item).where(Item.cbg_item_id == cbg_id)
        result = await db.execute(stmt)
        existing = result.scalar_one_or_none()

        if existing:
            existing.price = item_info["price"]
            existing.view_count = item_info.get("view_count", 0)
            existing.collect_count = item_info.get("collect_count", 0)
            existing.updated_at = datetime.utcnow()
            existing.is_active = True
            await db.commit()
            return False
        else:
            item = Item(
                cbg_item_id=cbg_id,
                category=item_info["category"],
                name=item_info["name"],
                server_name=server,
                price=item_info["price"],
                original_price=item_info.get("original_price"),
                seller_name=item_info.get("seller_name"),
                seller_level=item_info.get("seller_level"),
                description=item_info.get("description"),
                detail_attrs=item_info.get("detail_attrs"),
                image_url=item_info.get("image_url"),
                listing_time=item_info.get("listing_time"),
                expire_time=item_info.get("expire_time"),
                view_count=item_info.get("view_count", 0),
                collect_count=item_info.get("collect_count", 0),
            )
            db.add(item)
            await db.commit()
            return True

    def _parse_item_info(self, raw: Dict[str, Any], category: str, server: str, cbg_id: str) -> Dict[str, Any]:
        """解析CBG API返回的原始物品数据

        recommend.py 返回的字段示例:
        - eid: 物品唯一ID
        - name: 物品名称
        - price: 价格（分为单位，需转换）
        - serverid: 服务器ID
        - server_name: 服务器名称
        - equip_face_img: 图片文件名
        - icon_url: 图标URL
        - equip_type_name / kind_name: 物品类型
        - level: 等级
        - seller_name / seller: 卖家名称
        - seller_level / seller_lv: 卖家等级
        - on_shelf_time: 上架时间
        - expire_time: 过期时间
        - view_count / views: 浏览次数
        - collect_count / follows: 收藏次数
        - other_info: 额外信息（角色详细属性等）
        - description: 描述
        """
        name = raw.get("name", raw.get("equip_name", raw.get("pet_name", "未知")))
        price = float(raw.get("price", 0))
        # price 单位是分，转换为元
        if price > 10000000:
            price = price / 100

        original_price = float(raw.get("original_price", raw.get("price_original", 0)))
        if original_price > 10000000:
            original_price = original_price / 100

        seller_name = raw.get("seller_name", raw.get("seller", ""))
        seller_level = raw.get("seller_level", raw.get("seller_lv", 0))
        if isinstance(seller_level, str):
            seller_level = int(seller_level) if seller_level.isdigit() else 0

        description = raw.get("description", raw.get("desc", ""))

        # 图片URL
        image_url = raw.get("icon_url", raw.get("icon", raw.get("img_url", "")))
        if image_url and not image_url.startswith("http"):
            equip_face = raw.get("equip_face_img", "")
            if equip_face:
                image_url = f"https://cbg-xyq.res.netease.com/images/small/{equip_face}"
            elif image_url.startswith("/"):
                image_url = f"https://cbg-xyq.res.netease.com{image_url}"

        # 时间字段
        listing_time = self._parse_time(raw.get("on_shelf_time", raw.get("create_time", raw.get("listing_time"))))
        expire_time = self._parse_time(raw.get("expire_time", raw.get("off_shelf_time")))

        # 浏览/收藏
        view_count = int(raw.get("view_count", raw.get("views", 0)))
        collect_count = int(raw.get("collect_count", raw.get("follows", raw.get("fav_count", 0))))

        # 详细属性
        detail_attrs = self._parse_detail_attrs(raw, category)

        return {
            "category": category,
            "name": name,
            "price": price,
            "original_price": original_price if original_price > 0 else None,
            "seller_name": seller_name,
            "seller_level": seller_level if seller_level > 0 else None,
            "description": description,
            "detail_attrs": detail_attrs,
            "image_url": image_url,
            "listing_time": listing_time,
            "expire_time": expire_time,
            "view_count": view_count,
            "collect_count": collect_count,
        }

    def _parse_detail_attrs(self, raw: Dict[str, Any], category: str) -> Dict[str, Any]:
        """解析分类详细属性"""
        if category == "角色":
            return {
                "level": raw.get("level", 0),
                "school": raw.get("school_name", raw.get("school", "")),
                "race": raw.get("race_name", raw.get("race", "")),
                "skills": raw.get("skill_num", raw.get("skills_count", 0)),
                "cultivation": raw.get("xiuwei", raw.get("cultivation", 0)),
                "title": raw.get("title", ""),
                "total_exp": raw.get("total_exp", 0),
            }
        elif category == "召唤兽":
            return {
                "level": raw.get("level", 0),
                "growth": raw.get("growth_rate", raw.get("growth", 0)),
                "skills": raw.get("skill_num", raw.get("skills_count", 0)),
                "skill_list": raw.get("skill_list", raw.get("skills", [])),
                "aptitude_attack": raw.get("atk_aptitude", raw.get("aptitude_attack", 0)),
                "aptitude_defense": raw.get("def_aptitude", raw.get("aptitude_defense", 0)),
                "aptitude_hp": raw.get("hp_aptitude", raw.get("aptitude_hp", 0)),
                "aptitude_speed": raw.get("spd_aptitude", raw.get("aptitude_speed", 0)),
                "is_mutated": raw.get("is_mutated", False),
                "pet_type": raw.get("pet_type", raw.get("kind_name", "")),
            }
        elif category == "装备":
            return {
                "level": raw.get("level", raw.get("equip_level", 0)),
                "equip_type": raw.get("equip_type_name", raw.get("kind_name", "")),
                "damage": raw.get("damage", raw.get("hit", 0)),
                "defense": raw.get("defense", 0),
                "special_effect": raw.get("special_effect", raw.get("spe_effect", "")),
                "special_skill": raw.get("special_skill", raw.get("spe_skill", "")),
                "gem_level": raw.get("gem_level", raw.get("gem_lv", 0)),
                "suit_effect": raw.get("suit_effect", ""),
                "durability": raw.get("durability", 0),
            }
        elif category == "灵饰":
            return {
                "level": raw.get("level", raw.get("equip_level", 0)),
                "accessory_type": raw.get("equip_type_name", raw.get("kind_name", "")),
                "attr1": raw.get("attr1_name", raw.get("attr1", "")),
                "attr2": raw.get("attr2_name", raw.get("attr2", "")),
                "attr3": raw.get("attr3_name", raw.get("attr3", "")),
                "star_level": raw.get("star", raw.get("star_level", 0)),
                "main_attr": raw.get("main_attr", ""),
            }
        elif category == "梦幻币":
            return {
                "amount": raw.get("amount", raw.get("gold_amount", 0)),
                "unit_price": raw.get("unit_price", raw.get("price_per_wan", 0)),
            }
        return {}

    @staticmethod
    def _parse_time(time_val) -> Optional[datetime]:
        """解析时间字符串"""
        if not time_val:
            return None
        if isinstance(time_val, datetime):
            return time_val
        if isinstance(time_val, (int, float)):
            return datetime.fromtimestamp(time_val / 1000 if time_val > 1e12 else time_val)

        for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S"]:
            try:
                return datetime.strptime(str(time_val), fmt)
            except ValueError:
                continue
        return None

    # ═══════════════════════════════════════════════════════════════
    # 辅助方法
    # ═══════════════════════════════════════════════════════════════

    async def _check_rate_limit(self, server: str):
        """检查请求频率限制"""
        now = time.time()
        if server in self._rate_limit_tracker:
            elapsed = now - self._rate_limit_tracker[server]
            if elapsed < 2.0:
                await asyncio.sleep(2.0 - elapsed)
        self._rate_limit_tracker[server] = time.time()

    async def _log_collection(self, total_collected: int, total_new: int, server_count: int, error_count: int, is_real: bool, account_count: int = 0):
        """记录采集日志"""
        async with self.session_factory() as db:
            data_source = "真实数据" if is_real else "模拟数据"
            msg = f"数据采集完成[{data_source}]: {server_count}个服务器, 采集{total_collected}条, 新增{total_new}条"
            detail = {
                "total_collected": total_collected,
                "total_new": total_new,
                "server_count": server_count,
                "error_count": error_count,
                "is_real_data": is_real,
            }
            if account_count > 0:
                msg += f", 使用{account_count}个账号"
                detail["account_count"] = account_count

            log = SystemLog(
                level="INFO" if error_count == 0 else "WARNING",
                module="DataCollector",
                message=msg,
                detail=detail,
            )
            db.add(log)
            await db.commit()


class MockDataFallback:
    """模拟数据降级 - 当真实API不可用时使用"""

    @staticmethod
    def generate_items(server_name: str, category: str, count: int = 30) -> List[Dict[str, Any]]:
        """生成模拟数据"""
        import random

        category_names = {
            "角色": ["大唐官府弟子", "龙宫弟子", "普陀山弟子", "魔王寨弟子", "方寸山弟子",
                     "化生寺弟子", "女儿村弟子", "天宫弟子", "五庄观弟子", "狮驼岭弟子"],
            "召唤兽": ["变异鬼将", "全红须弥画魂", "力劈大力金刚", "善恶吸血鬼", "须弥持国巡守",
                       "全红连善童子", "死亡法防幽灵", "高速净瓶女娲", "壁垒狂豹", "千速泪妖"],
            "装备": ["150级无级别剑", "160级破血头盔", "140级愤怒腰带", "150级晶清项链",
                     "160级罗汉鞋子", "130级野兽之力衣服", "140级流云诀武器"],
            "灵饰": ["140三法伤戒指", "140三速度耳饰", "120双气血一防御手镯", "120双防御一气血配饰",
                     "100三伤害戒指", "100三治疗耳饰"],
            "梦幻币": ["3000万梦幻币", "5000万梦幻币", "1亿梦幻币", "2亿梦幻币", "500万梦幻币"],
        }

        price_ranges = {
            "角色": (100, 50000), "召唤兽": (50, 30000),
            "装备": (100, 100000), "灵饰": (50, 50000), "梦幻币": (100, 5000),
        }

        names = category_names.get(category, ["未知"])
        min_p, max_p = price_ranges.get(category, (10, 1000))
        sellers = ["藏宝阁大佬", "梦幻商人", "退坑玩家", "职业卖家", "散人玩家"]

        items = []
        for i in range(count):
            raw_id = f"{server_name}_{category}_{i}_{int(time.time())}"
            cbg_id = hashlib.md5(raw_id.encode()).hexdigest()[:16]
            price = round(random.uniform(min_p, max_p), 2)

            items.append({
                "eid": cbg_id,
                "name": random.choice(names),
                "price": price,
                "original_price": price * random.uniform(1.0, 1.3),
                "seller_name": random.choice(sellers),
                "seller_level": random.randint(60, 175),
                "description": f"{server_name} {category}",
                "view_count": random.randint(10, 5000),
                "collect_count": random.randint(0, 500),
                "listing_time": (datetime.utcnow() - timedelta(hours=random.randint(1, 168))).isoformat(),
                "expire_time": (datetime.utcnow() + timedelta(days=random.randint(1, 14))).isoformat(),
            })
        return items