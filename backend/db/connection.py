"""Database connection management."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from backend.config import get_settings

_engine: AsyncEngine | None = None
_readonly_engine: AsyncEngine | None = None


def get_engine() -> AsyncEngine:
    """Return (or create) the main async engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=False,
            pool_size=5,
            max_overflow=10,
        )
    return _engine


def get_readonly_engine() -> AsyncEngine:
    """Return (or create) the read-only async engine used by the agent."""
    global _readonly_engine
    if _readonly_engine is None:
        settings = get_settings()
        _readonly_engine = create_async_engine(
            settings.readonly_database_url,
            echo=False,
            pool_size=3,
            max_overflow=5,
        )
    return _readonly_engine


async def get_session() -> AsyncSession:
    """Yield an async session (main user)."""
    engine = get_engine()
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        return session


async def get_readonly_session() -> AsyncSession:
    """Yield an async session (read-only agent user)."""
    engine = get_readonly_engine()
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        return session


async def dispose_engines() -> None:
    """Cleanly close all engines (call on shutdown)."""
    global _engine, _readonly_engine
    if _engine:
        await _engine.dispose()
        _engine = None
    if _readonly_engine:
        await _readonly_engine.dispose()
        _readonly_engine = None
