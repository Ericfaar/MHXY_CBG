"""
自动化决策引擎：还价策略、抽签策略、全流程调度
"""
import asyncio
import math
from datetime import datetime
from typing import List, Dict, Any, Optional
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Item, Bargain, BargainStatus, Lottery, LotteryStatus, SystemLog


class BargainStrategy:
    """自动还价策略"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute_bargain_cycle(self) -> Dict[str, Any]:
        """执行一轮还价操作"""
        # 1. 获取需要还价的物品（差价超过阈值且未在还价中）
        eligible_items = await self._get_eligible_items()
        results = {"total_eligible": len(eligible_items), "new_bargains": 0, "continued": 0, "completed": 0, "failed": 0}

        for item in eligible_items:
            try:
                # 检查是否已有进行中的还价
                existing = await self._get_active_bargain(item.id)
                if existing:
                    result = await self._continue_bargain(existing, item)
                    results["continued" if result else "failed"] += 1
                else:
                    result = await self._start_bargain(item)
                    results["new_bargains" if result else "failed"] += 1
            except Exception as e:
                results["failed"] += 1
                continue

        # 记录日志
        log = SystemLog(
            level="INFO",
            module="BargainStrategy",
            message=f"还价周期完成: 新建{results['new_bargains']}条, 继续{results['continued']}条",
            detail=results,
        )
        self.db.add(log)
        await self.db.commit()

        return results

    async def _get_eligible_items(self) -> List[Item]:
        """获取符合条件的还价物品"""
        stmt = select(Item).where(
            and_(
                Item.is_active == True,
                Item.estimated_price.isnot(None),
                Item.price_diff_ratio >= settings.bargain_min_diff_ratio,
                Item.price >= settings.bargain_min_amount,
            )
        ).order_by(Item.price_diff_ratio.desc()).limit(50)

        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def _get_active_bargain(self, item_id: int) -> Optional[Bargain]:
        """获取进行中的还价"""
        stmt = select(Bargain).where(
            and_(
                Bargain.item_id == item_id,
                Bargain.status == BargainStatus.BARGAINING.value,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _start_bargain(self, item: Item) -> bool:
        """发起新的还价"""
        # 第一轮还价：在估价基础上使用第一步还价比例
        target_price = item.estimated_price * settings.bargain_rate_steps[0]
        target_price = max(target_price, settings.bargain_min_amount)
        target_price = round(target_price, 2)

        bargain = Bargain(
            item_id=item.id,
            cbg_item_id=item.cbg_item_id,
            status=BargainStatus.BARGAINING.value,
            original_price=item.price,
            estimated_price=item.estimated_price,
            current_round=1,
            max_rounds=settings.bargain_max_rounds,
            bargain_log=[{
                "round": 1,
                "offer_price": target_price,
                "original_price": item.price,
                "time": datetime.utcnow().isoformat(),
                "note": f"发起首轮还价: {target_price}元 (估价{item.estimated_price}元 × {settings.bargain_rate_steps[0]})",
            }],
        )
        self.db.add(bargain)
        await self.db.commit()

        # 模拟还价结果（实际应调用藏宝阁还价API）
        result = await self._simulate_bargain_response(bargain, item)
        return result

    async def _continue_bargain(self, bargain: Bargain, item: Item) -> bool:
        """继续下一轮还价"""
        if bargain.current_round >= bargain.max_rounds:
            bargain.status = BargainStatus.EXPIRED.value
            bargain.completed_at = datetime.utcnow()
            await self.db.commit()
            return False

        step_idx = bargain.current_round  # 下一轮使用的比例
        rate = settings.bargain_rate_steps[min(step_idx, len(settings.bargain_rate_steps) - 1)]

        target_price = item.estimated_price * rate
        target_price = max(target_price, settings.bargain_min_amount)
        target_price = round(target_price, 2)

        bargain.current_round += 1
        log_entry = {
            "round": bargain.current_round,
            "offer_price": target_price,
            "original_price": item.price,
            "time": datetime.utcnow().isoformat(),
            "note": f"第{bargain.current_round}轮还价: {target_price}元 (估价{item.estimated_price}元 × {rate})",
        }
        bargain.bargain_log = (bargain.bargain_log or []) + [log_entry]

        await self.db.commit()

        # 模拟还价结果
        result = await self._simulate_bargain_response(bargain, item)
        return result

    async def _simulate_bargain_response(self, bargain: Bargain, item: Item) -> bool:
        """
        模拟藏宝阁还价响应
        实际项目中应调用藏宝阁还价API
        """
        # 根据差价比例模拟接受概率
        diff_ratio = item.price_diff_ratio or 0

        # 差价越大，卖家接受概率越高
        if diff_ratio > 0.20:
            accept_prob = 0.3
        elif diff_ratio > 0.10:
            accept_prob = 0.15
        elif diff_ratio > 0.05:
            accept_prob = 0.05
        else:
            accept_prob = 0.02

        import random
        if random.random() < accept_prob:
            # 卖家接受还价
            bargain.status = BargainStatus.ACCEPTED.value
            bargain.final_price = bargain.bargain_log[-1]["offer_price"]
            bargain.saved_amount = bargain.original_price - bargain.final_price
            bargain.completed_at = datetime.utcnow()
            await self.db.commit()
            return True

        return False


class LotteryStrategy:
    """抽签策略"""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def execute_lottery_cycle(self) -> Dict[str, Any]:
        """执行一轮抽签"""
        # 1. 获取符合条件的抽签物品
        eligible_items = await self._get_eligible_items()

        # 2. 计算优先级评分并排序
        scored_items = []
        for item in eligible_items:
            score = self._calculate_priority_score(item)
            scored_items.append((item, score))

        # 按优先级降序排列
        scored_items.sort(key=lambda x: x[1], reverse=True)

        # 3. 取前N个参与抽签
        participants = scored_items[:settings.lottery_max_participants]

        results = {"total_eligible": len(eligible_items), "participants": len(participants), "won": 0, "entered": 0}

        for item, score in participants:
            try:
                # 检查是否已参与本轮
                existing = await self._get_current_lottery(item.id)
                if existing:
                    continue

                # 创建抽签记录
                lottery = Lottery(
                    item_id=item.id,
                    cbg_item_id=item.cbg_item_id,
                    status=LotteryStatus.ENTERED.value,
                    priority_score=score,
                    enter_price=item.price,
                    estimated_price=item.estimated_price,
                    diff_ratio=item.price_diff_ratio or 0,
                )
                self.db.add(lottery)
                results["entered"] += 1
            except Exception:
                continue

        await self.db.commit()

        # 4. 模拟抽签结果
        won_items = await self._simulate_lottery_draw()
        results["won"] = len(won_items)

        # 记录日志
        log = SystemLog(
            level="INFO",
            module="LotteryStrategy",
            message=f"抽签周期完成: 参与{results['participants']}件, 中签{results['won']}件",
            detail=results,
        )
        self.db.add(log)
        await self.db.commit()

        return results

    async def _get_eligible_items(self) -> List[Item]:
        """获取符合抽签条件的物品"""
        stmt = select(Item).where(
            and_(
                Item.is_active == True,
                Item.estimated_price.isnot(None),
                Item.price_diff_ratio >= settings.bargain_min_diff_ratio,
                Item.price >= settings.lottery_min_price,
                Item.price <= settings.lottery_max_price,
            )
        ).order_by(Item.price_diff_ratio.desc()).limit(200)

        result = await self.db.execute(stmt)
        return result.scalars().all()

    def _calculate_priority_score(self, item: Item) -> float:
        """计算物品优先级评分"""
        diff_weight = settings.lottery_diff_priority_weight
        rarity_weight = settings.lottery_rarity_priority_weight
        supply_weight = settings.lottery_supply_priority_weight

        # 差价评分（差价越大越好）
        diff_score = (item.price_diff_ratio or 0) * 100  # 转为百分制

        # 稀有度评分
        rarity_score = (item.rarity_score or 0) * 10  # 转为百分制

        # 供需评分（需求高/供给少 = 值得抢）
        supply_count = max(item.supply_count or 0, 1)
        demand = item.demand_score or 0
        supply_score = (demand / math.log(supply_count + 1)) * 10 if supply_count > 0 else demand * 10

        return diff_score * diff_weight + rarity_score * rarity_weight + supply_score * supply_weight

    async def _get_current_lottery(self, item_id: int) -> Optional[Lottery]:
        """获取当前抽签记录"""
        stmt = select(Lottery).where(
            and_(
                Lottery.item_id == item_id,
                Lottery.status.in_([LotteryStatus.ENTERED.value, LotteryStatus.PENDING.value]),
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _simulate_lottery_draw(self) -> List[Lottery]:
        """
        模拟抽签结果
        实际项目中应调用藏宝阁抽签API
        """
        stmt = select(Lottery).where(Lottery.status == LotteryStatus.ENTERED.value)
        result = await self.db.execute(stmt)
        lotteries = result.scalars().all()

        won = []
        for lottery in lotteries:
            # 优先级越高，中签概率越大
            priority_score = lottery.priority_score or 0
            win_prob = min(0.3, priority_score / 300)  # 最高30%中签率

            import random
            if random.random() < win_prob:
                lottery.status = LotteryStatus.WON.value
                lottery.result_time = datetime.utcnow()
                lottery.purchase_price = lottery.enter_price
                won.append(lottery)
            else:
                lottery.status = LotteryStatus.LOST.value
                lottery.result_time = datetime.utcnow()

        await self.db.commit()
        return won


class TaskScheduler:
    """任务调度器：管理定时采集、估价、还价、抽签任务"""

    def __init__(self, db_session_factory):
        self.db_session_factory = db_session_factory

    async def run_collection(self) -> Dict[str, Any]:
        """执行数据采集任务（真实API优先，失败降级为模拟数据）"""
        from app.collector.real_fetcher import RealCBGFetcher
        from app.models import SystemLog
        from datetime import datetime

        try:
            fetcher = RealCBGFetcher(self.db_session_factory)
            result = await fetcher.fetch_all_servers()
            return result
        except Exception as e:
            # 真实API/模拟数据都失败，记录错误
            async with self.db_session_factory() as db:
                log = SystemLog(
                    level="ERROR",
                    module="DataCollector",
                    message=f"数据采集完全失败: {str(e)[:200]}",
                )
                db.add(log)
                await db.commit()
            return {"error": str(e), "total_servers": 0, "total_collected": 0, "total_new": 0}

    async def run_valuation(self) -> Dict[str, Any]:
        """执行AI估价任务"""
        from app.ai_valuation import AIValuationEngine
        async with self.db_session_factory() as db:
            engine = AIValuationEngine(db)
            return await engine.estimate_all_items()

    async def run_bargain(self) -> Dict[str, Any]:
        """执行还价任务"""
        async with self.db_session_factory() as db:
            strategy = BargainStrategy(db)
            return await strategy.execute_bargain_cycle()

    async def run_lottery(self) -> Dict[str, Any]:
        """执行抽签任务"""
        async with self.db_session_factory() as db:
            strategy = LotteryStrategy(db)
            return await strategy.execute_lottery_cycle()

    async def run_full_cycle(self) -> Dict[str, Any]:
        """执行完整流程：采集 -> 估价 -> 还价 -> 抽签"""
        results = {}

        results["collection"] = await self.run_collection()
        results["valuation"] = await self.run_valuation()
        results["bargain"] = await self.run_bargain()
        results["lottery"] = await self.run_lottery()

        return results