import os
from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["API_KEY"] = "test-api-key"

from app.db.base import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.api.dependencies import get_payment_service  # noqa: E402
from app.services.payments import PaymentService  # noqa: E402


@pytest.fixture()
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        await engine.dispose()


@pytest.fixture()
async def client(session_factory) -> AsyncGenerator[AsyncClient, None]:
    async def override_payment_service() -> PaymentService:
        async with session_factory() as session:
            yield PaymentService(session)

    app.dependency_overrides[get_payment_service] = override_payment_service
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
