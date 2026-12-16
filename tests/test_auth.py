from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.models import User
from tests.conftest import DEFAULT_PASSWORD, login, register

REGISTER_URL = "/api/v1/auth/register"
REFRESH_URL = "/api/v1/auth/refresh"
CHANGE_URL = "/api/v1/auth/change-password"
ME_URL = "/api/v1/users/me"


def user_payload(**fields):
    data = {
        "first_name": "Иван",
        "last_name": "Иванов",
        "login": "ivan",
        "password": DEFAULT_PASSWORD,
    }
    return {**data, **fields}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


async def test_register(client):
    response = await client.post(REGISTER_URL, json=user_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["login"] == "ivan"
    assert body["first_name"] == "Иван"
    assert "password" not in body
    assert "password_hash" not in body


async def test_register_strips_spaces(client):
    response = await client.post(
        REGISTER_URL, json=user_payload(first_name="  Иван ", login=" ivan ")
    )
    assert response.status_code == 201
    assert response.json()["first_name"] == "Иван"
    assert response.json()["login"] == "ivan"


async def test_register_duplicate_login(client):
    await register(client, "ivan")
    response = await client.post(REGISTER_URL, json=user_payload())
    assert response.status_code == 409


async def test_password_is_hashed(client, session_maker):
    await register(client, "ivan")
    async with session_maker() as session:
        password_hash = await session.scalar(select(User.password_hash))
    assert password_hash != DEFAULT_PASSWORD
    assert password_hash.startswith("$2")


@pytest.mark.parametrize(
    "field, value",
    [
        ("password", "short1"),
        ("password", "12345678"),
        ("password", "onlyletters"),
        ("password", "a1" * 40),
        ("password", None),
        ("login", "ab"),
        ("login", "bad login"),
        ("login", "логин"),
        ("login", "x" * 51),
        ("login", 123),
        ("first_name", ""),
        ("first_name", "   "),
        ("last_name", "x" * 51),
    ],
)
async def test_register_validation(client, field, value):
    response = await client.post(
        REGISTER_URL, json=user_payload(**{field: value})
    )
    assert response.status_code == 422


async def test_register_missing_field(client):
    data = user_payload()
    del data["password"]
    response = await client.post(REGISTER_URL, json=data)
    assert response.status_code == 422


async def test_login(client):
    await register(client)
    response = await login(client)
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]


@pytest.mark.parametrize(
    "user_login, password",
    [
        ("ivan", "wrong123"),
        ("nobody", DEFAULT_PASSWORD),
        ("ivan", "a" * 100),
    ],
)
async def test_login_wrong_credentials(client, user_login, password):
    await register(client)
    response = await login(client, user_login, password)
    assert response.status_code == 401


async def test_login_without_form(client):
    response = await client.post("/api/v1/auth/login")
    assert response.status_code == 422


async def test_refresh(client):
    await register(client)
    tokens = (await login(client)).json()
    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    new_access = response.json()["access_token"]
    assert (await client.get(ME_URL, headers=bearer(new_access))).is_success


@pytest.mark.parametrize(
    "token",
    [
        create_access_token(1),
        create_refresh_token(999),
        "abc",
    ],
)
async def test_refresh_bad_token(client, token):
    await register(client)
    response = await client.post(REFRESH_URL, json={"refresh_token": token})
    assert response.status_code == 401


async def test_refresh_empty_token(client):
    response = await client.post(REFRESH_URL, json={"refresh_token": ""})
    assert response.status_code == 422


async def test_change_password(client, auth_headers):
    response = await client.post(
        CHANGE_URL,
        json={"old_password": DEFAULT_PASSWORD, "new_password": "newpass456"},
        headers=auth_headers,
    )
    assert response.status_code == 204
    assert (await login(client, password=DEFAULT_PASSWORD)).status_code == 401
    assert (await login(client, password="newpass456")).status_code == 200


@pytest.mark.parametrize(
    "old_password, new_password, status_code",
    [
        ("wrong123", "newpass456", 401),
        (DEFAULT_PASSWORD, DEFAULT_PASSWORD, 422),
        (DEFAULT_PASSWORD, "123", 422),
        ("", "newpass456", 422),
    ],
)
async def test_change_password_errors(
    client, auth_headers, old_password, new_password, status_code
):
    response = await client.post(
        CHANGE_URL,
        json={"old_password": old_password, "new_password": new_password},
        headers=auth_headers,
    )
    assert response.status_code == status_code


async def test_change_password_requires_auth(client):
    response = await client.post(
        CHANGE_URL,
        json={"old_password": DEFAULT_PASSWORD, "new_password": "newpass456"},
    )
    assert response.status_code == 401


def expired_token():
    payload = {
        "sub": "1",
        "type": "access",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
    }
    return jwt.encode(payload, settings.secret_key, settings.algorithm)


@pytest.mark.parametrize(
    "headers",
    [
        {},
        bearer("invalid"),
        bearer(expired_token()),
        bearer(create_refresh_token(1)),
    ],
)
async def test_bad_access_token(client, headers):
    await register(client)
    response = await client.get(ME_URL, headers=headers)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


async def test_token_of_deleted_user(client, session_maker):
    user = await register(client)
    token = create_access_token(user["id"])
    async with session_maker() as session:
        await session.execute(delete(User).where(User.id == user["id"]))
        await session.commit()
    response = await client.get(ME_URL, headers=bearer(token))
    assert response.status_code == 401
