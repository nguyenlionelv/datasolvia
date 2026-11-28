"""Kết nối SQLite và transaction
"""

from sqlalchemy import event, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from ai_service.config import Settings


class Base(DeclarativeBase):
    pass


def create_database_engine(settings: Settings) -> AsyncEngine:
    settings.db_dir.mkdir(parents=True, exist_ok=True)

    database_url = URL.create(
        "sqlite+aiosqlite",
        database=str(settings.database_path),
    )

    engine = create_async_engine(
        database_url,
        connect_args={"timeout": 10},
    )

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_session_factory(
    engine: AsyncEngine,
) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
    )

# API và worker cùng gọi hàm này khi khởi động; các bảng đã có được giữ nguyên.
async def initialize_database(engine: AsyncEngine):
    async with engine.begin() as connection:
        # Lấy quyền ghi trước để hai tiến trình không cùng tạo một bảng khi khởi động.
        await connection.execute(text("BEGIN IMMEDIATE"))
        await connection.run_sync(Base.metadata.create_all)