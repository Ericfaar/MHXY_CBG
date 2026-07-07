"""
AI智能估价模块：基于历史成交数据与市场行情构建估价模型
"""
import math
import statistics
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Item, ItemCategory, Transaction, SystemLog


class AIValuationEngine:
    """AI智能估价引擎"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def estimate_all_items(self) -> Dict[str, Any]:
        """对所有在售物品进行估价"""
        total_estimated = 0
        total_errors = 0
        high_diff_items = []

        stmt = select(Item).where(Item.is_active == True)
        result = await self.db.execute(stmt)
        items = result.scalars().all()

        for item in items:
            try:
                estimate = await self.estimate_item(item)
                if estimate:
                    item.estimated_price = estimate["price"]
                    item.price_diff_ratio = estimate["diff_ratio"]
                    item.valuation_confidence = estimate["confidence"]
                    item.rarity_score = estimate["rarity_score"]
                    item.supply_count = estimate["supply_count"]
                    item.demand_score = estimate["demand_score"]
                    item.updated_at = datetime.utcnow()
                    total_estimated += 1

                    if estimate["diff_ratio"] >= settings.bargain_min_diff_ratio:
                        high_diff_items.append({
                            "id": item.id,
                            "cbg_item_id": item.cbg_item_id,
                            "name": item.name,
                            "price": item.price,
                            "estimated": estimate["price"],
                            "diff_ratio": estimate["diff_ratio"],
                        })
            except Exception as e:
                total_errors += 1
                continue

        await self.db.commit()

        # 记录日志
        log = SystemLog(
            level="INFO",
            module="AIValuation",
            message=f"估价完成: 共{total_estimated}件, 高差价{len(high_diff_items)}件",
            detail={"total": total_estimated, "high_diff": len(high_diff_items), "errors": total_errors},
        )
        self.db.add(log)
        await self.db.commit()

        return {
            "total_estimated": total_estimated,
            "high_diff_count": len(high_diff_items),
            "high_diff_items": high_diff_items,
            "errors": total_errors,
        }

    async def estimate_item(self, item: Item) -> Optional[Dict[str, Any]]:
        """对单个物品进行AI估价"""
        # 1. 获取同类物品历史成交数据
        history = await self._get_history_data(item.category, item.name, item.server_name)

        # 2. 获取当前市场同类物品价格
        market_prices = await self._get_market_prices(item.category, item.server_name)

        # 3. 基于历史数据计算基准价格
        history_price = self._calculate_history_price(history)

        # 4. 基于市场行情调整价格
        market_price = self._calculate_market_price(market_prices)

        # 5. 基于物品属性调整价格
        attr_adjustment = self._calculate_attr_adjustment(item)

        # 6. 综合计算最终估价
        if history_price and market_price:
            base_price = history_price * 0.6 + market_price * 0.4
        elif history_price:
            base_price = history_price
        elif market_price:
            base_price = market_price
        else:
            base_price = item.price * 0.9  # 无参考数据时保守估计

        estimated_price = base_price * attr_adjustment
        estimated_price = round(estimated_price, 2)

        # 7. 计算差价比例
        diff_ratio = round((item.price - estimated_price) / estimated_price, 4) if estimated_price > 0 else 0

        # 8. 计算置信度
        confidence = self._calculate_confidence(history, market_prices)

        # 9. 计算稀有度评分
        rarity_score = self._calculate_rarity(item)

        # 10. 计算供需评分
        supply_count = len(market_prices)
        demand_score = self._calculate_demand_score(item)

        return {
            "price": estimated_price,
            "diff_ratio": diff_ratio,
            "confidence": confidence,
            "rarity_score": rarity_score,
            "supply_count": supply_count,
            "demand_score": demand_score,
        }

    async def _get_history_data(self, category: str, name: str, server: str) -> List[Transaction]:
        """获取历史成交数据"""
        cutoff = datetime.utcnow() - timedelta(days=settings.ai_history_days)

        stmt = select(Transaction).where(
            and_(
                Transaction.category == category,
                Transaction.deal_time >= cutoff,
            )
        ).order_by(Transaction.deal_time.desc()).limit(200)

        result = await self.db.execute(stmt)
        return result.scalars().all()

    def _calculate_history_price(self, history: List[Transaction]) -> Optional[float]:
        """基于历史数据计算基准价格"""
        if not history:
            return None

        prices = [t.deal_price for t in history]

        if len(prices) >= 5:
            # 去除异常值后计算加权平均
            prices_sorted = sorted(prices)
            # 去除最高和最低的10%
            trim = max(1, len(prices_sorted) // 10)
            trimmed = prices_sorted[trim:-trim] if len(prices_sorted) > trim * 2 else prices_sorted

            # 加权平均：近期价格权重更高
            total_weight = 0
            weighted_sum = 0
            for i, price in enumerate(trimmed):
                weight = (i + 1) / len(trimmed)
                weighted_sum += price * weight
                total_weight += weight

            return round(weighted_sum / total_weight, 2) if total_weight > 0 else statistics.mean(trimmed)
        else:
            return statistics.mean(prices)

    async def _get_market_prices(self, category: str, server: str) -> List[float]:
        """获取当前市场同类物品价格"""
        stmt = select(Item.price).where(
            and_(
                Item.category == category,
                Item.server_name == server,
                Item.is_active == True,
            )
        ).limit(100)

        result = await self.db.execute(stmt)
        return [row[0] for row in result.all()]

    def _calculate_market_price(self, prices: List[float]) -> Optional[float]:
        """基于市场行情计算价格"""
        if not prices:
            return None

        prices_sorted = sorted(prices)
        n = len(prices_sorted)

        if n >= 10:
            # 使用中位数而不是均值，减少极端值影响
            return statistics.median(prices_sorted)

        return statistics.mean(prices_sorted)

    def _calculate_attr_adjustment(self, item: Item) -> float:
        """基于物品属性计算价格调整系数"""
        attrs = item.detail_attrs or {}
        adjustment = 1.0

        if item.category == ItemCategory.ROLE.value:
            level = attrs.get("level", 100)
            cultivation = attrs.get("cultivation", 10)
            # 高等级、高修炼的角色溢价
            if level >= 150:
                adjustment *= 1.3
            if cultivation >= 20:
                adjustment *= 1.2
            if attrs.get("title") not in ["无", None]:
                adjustment *= 1.15

        elif item.category == ItemCategory.PET.value:
            growth = attrs.get("growth", 1.2)
            skills = attrs.get("skills", 4)
            # 高成长、多技能召唤兽溢价
            if growth >= 1.275:
                adjustment *= 1.4
            elif growth >= 1.25:
                adjustment *= 1.2
            if skills >= 8:
                adjustment *= 1.5
            elif skills >= 6:
                adjustment *= 1.2
            if attrs.get("is_mutated"):
                adjustment *= 1.1

        elif item.category == ItemCategory.EQUIPMENT.value:
            level = attrs.get("level", 80)
            effect = attrs.get("special_effect", "无")
            # 无级别限制装备大幅溢价
            if effect == "无级别限制":
                adjustment *= 3.0
            elif effect in ["破血狂攻", "晶清诀", "罗汉金钟"]:
                adjustment *= 1.5
            elif effect == "愤怒":
                adjustment *= 1.4
            # 高等级装备溢价
            if level >= 150:
                adjustment *= 1.5
            elif level >= 130:
                adjustment *= 1.2

        elif item.category == ItemCategory.ACCESSORY.value:
            attrs_list = [attrs.get("attr1"), attrs.get("attr2"), attrs.get("attr3")]
            same_attrs = len(set(a for a in attrs_list if a and a != "无"))
            # 三同属性灵饰溢价
            if same_attrs == 1 and all(a for a in attrs_list if a != "无"):
                adjustment *= 2.5
            elif same_attrs == 2:
                adjustment *= 1.3
            level = attrs.get("level", 80)
            if level >= 120:
                adjustment *= 1.3

        return adjustment

    def _calculate_confidence(self, history: List[Transaction], market_prices: List[float]) -> float:
        """计算估价置信度 (0-1)"""
        confidence = 0.5  # 基础置信度

        # 历史数据越多，置信度越高
        hist_count = len(history)
        if hist_count >= 50:
            confidence += 0.3
        elif hist_count >= 20:
            confidence += 0.2
        elif hist_count >= 5:
            confidence += 0.1

        # 市场数据越多，置信度越高
        market_count = len(market_prices)
        if market_count >= 30:
            confidence += 0.2
        elif market_count >= 10:
            confidence += 0.1

        return min(confidence, 1.0)

    def _calculate_rarity(self, item: Item) -> float:
        """计算稀有度评分 (0-10)"""
        base_scores = settings.rarity_scores.get(item.category, {"base": 1})
        score = base_scores.get("base", 1)

        attrs = item.detail_attrs or {}

        if item.category == ItemCategory.ROLE.value:
            if attrs.get("title") not in ["无", None]:
                score += base_scores.get("special_title", 0)
            if attrs.get("cultivation", 0) >= 25:
                score += base_scores.get("rare_skill", 0)

        elif item.category == ItemCategory.PET.value:
            if attrs.get("skills", 0) >= 10:
                score += base_scores.get("full_skill", 0)
            if attrs.get("growth", 0) >= 1.3:
                score += base_scores.get("special_skill", 0)
            if attrs.get("is_mutated"):
                score += base_scores.get("mutated", 0)

        elif item.category == ItemCategory.EQUIPMENT.value:
            if attrs.get("special_effect") == "无级别限制":
                score += base_scores.get("wjb", 0)
            if attrs.get("damage", 0) >= 800:
                score += base_scores.get("high_damage", 0)
            if attrs.get("special_effect") not in ["无", None, "无级别限制"]:
                score += base_scores.get("special_effect", 0)

        elif item.category == ItemCategory.ACCESSORY.value:
            attrs_list = [attrs.get("attr1"), attrs.get("attr2"), attrs.get("attr3")]
            same_attrs = len(set(a for a in attrs_list if a and a != "无"))
            if same_attrs == 1 and all(a for a in attrs_list if a != "无"):
                score += base_scores.get("triple_attr", 0)

        return min(score, 10.0)

    def _calculate_demand_score(self, item: Item) -> float:
        """计算需求评分 (0-10)"""
        score = 5.0  # 基础需求

        # 浏览次数反映需求
        if item.view_count > 1000:
            score += 3.0
        elif item.view_count > 500:
            score += 2.0
        elif item.view_count > 100:
            score += 1.0

        # 收藏次数反映需求
        if item.collect_count > 100:
            score += 2.0
        elif item.collect_count > 50:
            score += 1.0

        # 差价越大，买方需求越高
        if item.price_diff_ratio and item.price_diff_ratio > 0.1:
            score += 1.0

        return min(score, 10.0)


class MarketAnalyzer:
    """市场行情分析器"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_category_stats(self, category: str) -> Dict[str, Any]:
        """获取分类市场统计"""
        stmt = select(
            func.count(Item.id).label("count"),
            func.avg(Item.price).label("avg_price"),
            func.min(Item.price).label("min_price"),
            func.max(Item.price).label("max_price"),
            func.avg(Item.price_diff_ratio).label("avg_diff"),
        ).where(
            and_(
                Item.category == category,
                Item.is_active == True,
            )
        )
        result = await self.db.execute(stmt)
        row = result.one()

        return {
            "category": category,
            "total_items": row.count or 0,
            "avg_price": round(row.avg_price or 0, 2),
            "min_price": round(row.min_price or 0, 2),
            "max_price": round(row.max_price or 0, 2),
            "avg_diff_ratio": round(row.avg_diff or 0, 4),
        }

    async def get_price_trend(self, category: str, days: int = 7) -> List[Dict[str, Any]]:
        """获取价格趋势"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        stmt = select(
            func.date(Transaction.deal_time).label("date"),
            func.avg(Transaction.deal_price).label("avg_price"),
            func.count(Transaction.id).label("count"),
        ).where(
            and_(
                Transaction.category == category,
                Transaction.deal_time >= cutoff,
            )
        ).group_by(func.date(Transaction.deal_time)).order_by("date")

        result = await self.db.execute(stmt)
        return [
            {"date": str(row.date), "avg_price": round(row.avg_price, 2), "count": row.count}
            for row in result.all()
        ]