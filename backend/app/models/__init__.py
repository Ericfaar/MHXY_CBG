"""
数据模型定义
"""
from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, Text, Enum as SAEnum, JSON, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class ItemCategory(str, enum.Enum):
    ROLE = "角色"
    PET = "召唤兽"
    EQUIPMENT = "装备"
    ACCESSORY = "灵饰"
    CURRENCY = "梦幻币"


class BargainStatus(str, enum.Enum):
    PENDING = "待还价"
    BARGAINING = "还价中"
    ACCEPTED = "已成交"
    REJECTED = "已拒绝"
    EXPIRED = "已过期"
    CANCELLED = "已取消"


class LotteryStatus(str, enum.Enum):
    PENDING = "待抽签"
    ENTERED = "已参与"
    WON = "已中签"
    LOST = "未中签"
    PURCHASED = "已购买"


class Item(Base):
    """物品表"""
    __tablename__ = "items"

    id = Column(Integer, primary_key=True)
    cbg_item_id = Column(String(64), unique=True, nullable=False, index=True, comment="藏宝阁物品ID")
    category = Column(String(16), nullable=False, comment="物品分类")
    name = Column(String(128), nullable=False, comment="物品名称")
    server_name = Column(String(64), nullable=False, comment="所在服务器")
    price = Column(Float, nullable=False, comment="当前标价")
    original_price = Column(Float, nullable=True, comment="原始标价")
    seller_name = Column(String(64), nullable=True, comment="卖家名称")
    seller_level = Column(Integer, nullable=True, comment="卖家等级")
    description = Column(Text, nullable=True, comment="物品描述")
    detail_attrs = Column(JSON, nullable=True, comment="详细属性")
    image_url = Column(String(512), nullable=True, comment="图片URL")
    listing_time = Column(DateTime, nullable=True, comment="上架时间")
    expire_time = Column(DateTime, nullable=True, comment="下架时间")
    view_count = Column(Integer, default=0, comment="浏览次数")
    collect_count = Column(Integer, default=0, comment="收藏次数")
    # AI估价相关
    estimated_price = Column(Float, nullable=True, comment="AI估价")
    price_diff_ratio = Column(Float, nullable=True, comment="差价比例")
    valuation_confidence = Column(Float, nullable=True, comment="估价置信度")
    # 稀有度评分
    rarity_score = Column(Float, default=0, comment="稀有度评分")
    # 市场供需
    supply_count = Column(Integer, default=0, comment="同类物品供给量")
    demand_score = Column(Float, default=0, comment="需求评分")
    # 状态
    is_active = Column(Boolean, default=True, comment="是否在售")
    collected_at = Column(DateTime, default=datetime.utcnow, comment="采集时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")
    # 关联
    transactions = relationship("Transaction", back_populates="item", cascade="all, delete-orphan")
    bargains = relationship("Bargain", back_populates="item", cascade="all, delete-orphan")
    lotteries = relationship("Lottery", back_populates="item", cascade="all, delete-orphan")


class Transaction(Base):
    """历史成交记录"""
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    cbg_item_id = Column(String(64), nullable=False, comment="藏宝阁物品ID")
    category = Column(String(16), nullable=False, comment="物品分类")
    name = Column(String(128), nullable=False, comment="物品名称")
    server_name = Column(String(64), nullable=False, comment="服务器")
    deal_price = Column(Float, nullable=False, comment="成交价格")
    listing_price = Column(Float, nullable=True, comment="挂牌价")
    deal_time = Column(DateTime, nullable=False, comment="成交时间")
    detail_attrs = Column(JSON, nullable=True, comment="成交时属性")
    # 关联
    item = relationship("Item", back_populates="transactions")


class Bargain(Base):
    """还价记录"""
    __tablename__ = "bargains"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    cbg_item_id = Column(String(64), nullable=False, comment="藏宝阁物品ID")
    status = Column(String(16), default=BargainStatus.PENDING.value, comment="还价状态")
    original_price = Column(Float, nullable=False, comment="原始标价")
    estimated_price = Column(Float, nullable=False, comment="AI估价")
    current_round = Column(Integer, default=0, comment="当前轮次")
    max_rounds = Column(Integer, default=3, comment="最大轮次")
    bargain_log = Column(JSON, default=list, comment="还价日志")
    final_price = Column(Float, nullable=True, comment="最终成交价")
    saved_amount = Column(Float, nullable=True, comment="节省金额")
    started_at = Column(DateTime, default=datetime.utcnow, comment="开始时间")
    completed_at = Column(DateTime, nullable=True, comment="完成时间")
    # 关联
    item = relationship("Item", back_populates="bargains")


class Lottery(Base):
    """抽签记录"""
    __tablename__ = "lotteries"

    id = Column(Integer, primary_key=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    cbg_item_id = Column(String(64), nullable=False, comment="藏宝阁物品ID")
    status = Column(String(16), default=LotteryStatus.PENDING.value, comment="抽签状态")
    priority_score = Column(Float, default=0, comment="优先级评分")
    enter_price = Column(Float, nullable=False, comment="参与时价格")
    estimated_price = Column(Float, nullable=False, comment="AI估价")
    diff_ratio = Column(Float, nullable=False, comment="差价比例")
    lottery_round = Column(Integer, nullable=True, comment="抽签轮次")
    result_time = Column(DateTime, nullable=True, comment="结果时间")
    purchase_price = Column(Float, nullable=True, comment="购买价格")
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    # 关联
    item = relationship("Item", back_populates="lotteries")


class SystemLog(Base):
    """系统运行日志"""
    __tablename__ = "system_logs"

    id = Column(Integer, primary_key=True)
    level = Column(String(16), nullable=False, comment="日志级别")
    module = Column(String(64), nullable=False, comment="模块名称")
    message = Column(Text, nullable=False, comment="日志消息")
    detail = Column(JSON, nullable=True, comment="详细信息")
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")


class CBGAccount(Base):
    """藏宝阁账号管理"""
    __tablename__ = "cbg_accounts"

    id = Column(Integer, primary_key=True)
    name = Column(String(64), nullable=False, comment="账号名称/标签")
    cookie = Column(Text, nullable=False, comment="CBG Cookie")
    is_active = Column(Boolean, default=True, comment="是否启用")
    status = Column(String(16), default="unknown", comment="状态: active/expired/disabled")
    last_checked_at = Column(DateTime, nullable=True, comment="最后验证时间")
    last_error = Column(Text, nullable=True, comment="最后错误信息")
    usage_count = Column(Integer, default=0, comment="使用次数")
    created_at = Column(DateTime, default=datetime.utcnow, comment="创建时间")
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, comment="更新时间")


class CollectionTask(Base):
    """采集任务记录"""
    __tablename__ = "collection_tasks"

    id = Column(Integer, primary_key=True)
    server_name = Column(String(64), nullable=False, comment="服务器名称")
    category = Column(String(16), nullable=True, comment="采集分类")
    status = Column(String(16), default="running", comment="任务状态")
    items_collected = Column(Integer, default=0, comment="采集数量")
    items_new = Column(Integer, default=0, comment="新增数量")
    error_message = Column(Text, nullable=True, comment="错误信息")
    started_at = Column(DateTime, default=datetime.utcnow, comment="开始时间")
    completed_at = Column(DateTime, nullable=True, comment="完成时间")