import asyncio
import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_session
from app.main import app
from app import models  # noqa: F401

settings.bcrypt_rounds = 4

TEST_DB = os.getenv("TEST_POSTGRES_DB", "todo_test")
TEST_DATABASE_URL = (
    f"postgresql+asyncpg://{settings.postgres_user}:"
    f"{settings.postgres_password}@{settings.postgres_host}:"
    f"{settings.postgres_port}/{TEST_DB}"
)

DEFAULT_PASSWORD = "secret123"


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    """Создаём таблицы перед тестами и удаляем после."""

    async def recreate(create: bool):
        engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            if create:
                await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(recreate(create=True))
    yield
    asyncio.run(recreate(create=False))


@pytest.fixture
async def session_maker():
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.execute(
            text("TRUNCATE users, categories, tasks RESTART IDENTITY CASCADE")
        )
    await engine.dispose()


@pytest.fixture
async def client(session_maker):
    """Клиент для запросов к приложению."""

    async def override_session():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


async def register(client, login="ivan", password=DEFAULT_PASSWORD):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Иван",
            "last_name": "Иванов",
            "login": login,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def login(client, login="ivan", password=DEFAULT_PASSWORD):
    return await client.post(
        "/api/v1/auth/login",
        data={"username": login, "password": password},
    )


async def make_headers(client, user_login: str) -> dict:
    await register(client, user_login)
    response = await login(client, user_login)
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def auth_headers(client):
    return await make_headers(client, "ivan")


@pytest.fixture
async def other_headers(client):
    """Второй пользователь."""
    return await make_headers(client, "petr")


async def create_category(client, headers, name="Работа"):
    response = await client.post(
        "/api/v1/categories", json={"name": name}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_task(client, headers, **fields):
    response = await client.post(
        "/api/v1/tasks", json={"title": "Задача", **fields}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()
