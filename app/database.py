"""PostgreSQL async engine, session factory, and FastAPI database dependency."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator

from dotenv import load_dotenv
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.entities import Admin

load_dotenv()

DEFAULT_ADMIN_ID = "default-admin-id"
DEFAULT_ADMIN_EMAIL = "default-admin@quizsystem.local"


def _normalize_database_url(url: str) -> str:
    """Ensure a PostgreSQL URL uses the asyncpg driver."""
    if url.startswith("postgres://"):
        return "postgresql+asyncpg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+asyncpg://" + url.removeprefix("postgresql://")
    return url


DATABASE_URL = _normalize_database_url(
    os.getenv("DATABASE_URL", "postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb")
)

engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def check_connection() -> None:
    """Raise an exception if PostgreSQL cannot be reached."""
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))


async def _ensure_default_admin() -> None:
    """Create the fixed development admin referenced by the admin API routes."""
    async with AsyncSessionLocal() as session:
        admin = await session.get(Admin, DEFAULT_ADMIN_ID)
        if admin is not None:
            return

        existing_email = (
            await session.execute(select(Admin).where(Admin.email == DEFAULT_ADMIN_EMAIL))
        ).scalar_one_or_none()
        if existing_email is not None:
            return

        session.add(
            Admin(
                id=DEFAULT_ADMIN_ID,
                email=DEFAULT_ADMIN_EMAIL,
                password="!disabled-default-admin",
                name="Default Admin",
            )
        )
        await session.commit()


async def init_db() -> None:
    """Verify the PostgreSQL connection and seed the default API admin."""
    await check_connection()
    await _ensure_default_admin()


async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield one async SQLAlchemy session per FastAPI request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def close_db() -> None:
    """Dispose of pooled database connections."""
    await engine.dispose()
