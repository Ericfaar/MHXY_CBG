"""
数据库连接管理
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import settings
import os

# 确保数据目录存在
os.makedirs("data", exist_ok=True)

engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
)

async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    """获取数据库会话"""
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """初始化数据库表"""
    import app.models  # noqa: F401  确保所有模型被导入
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # 创建索引
    from sqlalchemy import text
    async with engine.begin() as conn:
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_items_server ON items(server_name)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_items_category ON items(category)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_items_price ON items(price)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_items_cbg_id ON items(cbg_item_id)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_bargains_status ON bargains(status)"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_lotteries_status ON lotteries(status)"))