from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import ensure_storage_directories, get_settings

settings = get_settings()
ensure_storage_directories(settings)

engine = create_async_engine(
    settings.resolved_database_url,
    echo=False,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    from app.models import db as _models  # noqa: F401

    ensure_storage_directories(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
