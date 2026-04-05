from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.models import Base, User, UserRole
from app.security import hash_password


@pytest.fixture
async def session():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as db_session:
        yield db_session

    await engine.dispose()


@pytest.fixture
async def user(session):
    instance = User(
        email="user@example.com",
        full_name="Test User",
        password_hash=hash_password("userpass123"),
        role=UserRole.USER,
    )
    session.add(instance)
    await session.commit()
    await session.refresh(instance)
    await session.commit()
    return instance
