import os
import uuid

import httpx
import pytest

BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:8000")
API = f"{BASE_URL}/api/v1"


@pytest.fixture(scope="module")
def http():
    with httpx.Client(timeout=10) as client:
        try:
            client.get(f"{BASE_URL}/health")
        except httpx.TransportError:
            pytest.skip(f"Сервис {BASE_URL} недоступен")
        yield client


def register_and_login(http, password="secret123"):
    """Новый пользователь, сразу с токенами."""
    login = f"user_{uuid.uuid4().hex[:8]}"
    response = http.post(f"{API}/auth/register", json={
        "first_name": "Анна",
        "last_name": "Смирнова",
        "login": login,
        "password": password,
    })
    assert response.status_code == 201, response.text

    response = http.post(
        f"{API}/auth/login", data={"username": login, "password": password}
    )
    assert response.status_code == 200
    tokens = response.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return login, headers, tokens


@pytest.mark.e2e
def test_full_user_scenario(http):
    """Регистрация, задачи, фильтры, токены, смена пароля и удаление."""
    assert http.get(f"{BASE_URL}/health").json() == {"status": "ok"}

    login, headers, tokens = register_and_login(http)
    me = http.get(f"{API}/users/me", headers=headers).json()
    assert me["login"] == login

    work = http.post(
        f"{API}/categories", json={"name": "Работа"}, headers=headers
    ).json()
    home = http.post(
        f"{API}/categories", json={"name": "Дом"}, headers=headers
    ).json()

    report = http.post(f"{API}/tasks", headers=headers, json={
        "title": "Сдать отчёт",
        "priority": 3,
        "due_date": "2030-01-10T18:00:00Z",
        "category_id": work["id"],
    }).json()
    meeting = http.post(f"{API}/tasks", headers=headers, json={
        "title": "Подготовить встречу",
        "priority": 1,
        "category_id": work["id"],
    }).json()
    cleaning = http.post(f"{API}/tasks", headers=headers, json={
        "title": "Уборка",
        "category_id": home["id"],
    }).json()

    response = http.get(f"{API}/tasks", headers=headers, params={
        "category_id": work["id"], "sort_by": "priority", "order": "desc",
    })
    titles = [t["title"] for t in response.json()["items"]]
    assert titles == ["Сдать отчёт", "Подготовить встречу"]

    response = http.patch(
        f"{API}/tasks/{report['id']}/status",
        json={"status": "done"},
        headers=headers,
    )
    assert response.json()["completed_at"] is not None
    done = http.get(
        f"{API}/tasks", headers=headers, params={"status": "done"}
    ).json()
    assert [t["id"] for t in done["items"]] == [report["id"]]

    response = http.patch(
        f"{API}/tasks/{cleaning['id']}",
        json={"title": "Генеральная уборка", "priority": 3},
        headers=headers,
    )
    assert response.json()["title"] == "Генеральная уборка"

    page = http.get(
        f"{API}/tasks", headers=headers, params={"size": 2, "page": 2}
    ).json()
    assert page["total"] == 3
    assert page["pages"] == 2
    assert len(page["items"]) == 1

    _, other_headers, _ = register_and_login(http)
    response = http.get(f"{API}/tasks/{report['id']}", headers=other_headers)
    assert response.status_code == 404

    response = http.post(
        f"{API}/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert response.status_code == 200
    headers = {
        "Authorization": f"Bearer {response.json()['access_token']}"
    }
    assert http.get(f"{API}/users/me", headers=headers).status_code == 200

    response = http.post(
        f"{API}/auth/change-password",
        json={"old_password": "secret123", "new_password": "newsecret456"},
        headers=headers,
    )
    assert response.status_code == 204
    response = http.post(
        f"{API}/auth/login",
        data={"username": login, "password": "secret123"},
    )
    assert response.status_code == 401
    response = http.post(
        f"{API}/auth/login",
        data={"username": login, "password": "newsecret456"},
    )
    assert response.status_code == 200

    response = http.delete(f"{API}/categories/{home['id']}", headers=headers)
    assert response.status_code == 204
    task = http.get(f"{API}/tasks/{cleaning['id']}", headers=headers).json()
    assert task["category_id"] is None

    response = http.delete(f"{API}/tasks/{meeting['id']}", headers=headers)
    assert response.status_code == 204
    response = http.get(f"{API}/tasks/{meeting['id']}", headers=headers)
    assert response.status_code == 404
