import pytest

from tests.conftest import create_task


async def test_validation_error_format(client):
    response = await client.post("/api/v1/auth/register", json={
        "first_name": "Иван",
        "last_name": "Иванов",
        "login": "ivan",
        "password": "12345678",
    })
    assert response.status_code == 422
    assert response.json() == {"detail": [{
        "field": "password",
        "message": "Пароль должен содержать и буквы, и цифры",
    }]}
    assert "12345678" not in response.text


async def test_validation_error_query(client, auth_headers):
    response = await client.get(
        "/api/v1/tasks", params={"page": 0}, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["field"] == "page"


@pytest.mark.parametrize("body", ["not a json", '{"title":', ""])
async def test_broken_json(client, auth_headers, body):
    response = await client.post(
        "/api/v1/tasks",
        content=body,
        headers={**auth_headers, "Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["field"] == "body"


async def test_validation_error_model_level(client, auth_headers):
    response = await client.post(
        "/api/v1/auth/change-password",
        json={"old_password": "secret123", "new_password": "secret123"},
        headers=auth_headers,
    )
    assert response.status_code == 422
    assert response.json()["detail"] == [{
        "field": "body",
        "message": "Новый пароль должен отличаться от старого",
    }]


@pytest.mark.parametrize(
    "data",
    [
        {"title": "a\x00b"},
        {"title": "Задача", "description": "\x00"},
        {"title": "Задача", "category_id": 2**31},
        {"title": "Задача", "category_id": 10**30},
    ],
)
async def test_values_rejected_by_database(client, auth_headers, data):
    response = await client.post(
        "/api/v1/tasks", json=data, headers=auth_headers
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["message"] == "Некорректные данные"


@pytest.mark.parametrize(
    "url",
    [
        f"/api/v1/tasks/{2**31}",
        f"/api/v1/categories/{10**30}",
        "/api/v1/tasks?page=1000000000000000000000",
        "/api/v1/tasks?search=a%00b",
    ],
)
async def test_too_big_or_broken_query(client, auth_headers, url):
    await create_task(client, auth_headers)
    response = await client.get(url, headers=auth_headers)
    assert response.status_code == 422


async def test_nul_in_login_form(client):
    response = await client.post(
        "/api/v1/auth/login", data={"username": "a\x00b", "password": "x"}
    )
    assert response.status_code == 422
