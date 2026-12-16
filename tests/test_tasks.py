import pytest
from sqlalchemy import text

from tests.conftest import create_category, create_task

URL = "/api/v1/tasks"


async def get_list(client, headers, **params):
    response = await client.get(URL, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def test_create_task_defaults(client, auth_headers):
    task = await create_task(client, auth_headers, title="  Купить хлеб ")
    assert task["title"] == "Купить хлеб"
    assert task["status"] == "new"
    assert task["priority"] == 2
    assert task["description"] is None
    assert task["category_id"] is None
    assert task["completed_at"] is None
    assert task["created_at"]


async def test_create_task_full(client, auth_headers):
    category_id = (await create_category(client, auth_headers))["id"]
    task = await create_task(
        client,
        auth_headers,
        title="Отчёт",
        description="Квартальный отчёт",
        priority=3,
        due_date="2030-01-15T12:00:00Z",
        category_id=category_id,
    )
    assert task["priority"] == 3
    assert task["category_id"] == category_id
    assert task["due_date"].startswith("2030-01-15T12:00:00")


async def test_create_task_naive_date_is_utc(client, auth_headers):
    task = await create_task(
        client, auth_headers, due_date="2030-01-15T12:00:00"
    )
    assert task["due_date"] in (
        "2030-01-15T12:00:00Z",
        "2030-01-15T12:00:00+00:00",
    )


async def test_create_task_unknown_category(client, auth_headers):
    response = await client.post(
        URL, json={"title": "Задача", "category_id": 999}, headers=auth_headers
    )
    assert response.status_code == 404


async def test_create_task_other_user_category(
    client, auth_headers, other_headers
):
    category_id = (await create_category(client, other_headers))["id"]
    response = await client.post(
        URL,
        json={"title": "Задача", "category_id": category_id},
        headers=auth_headers,
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "Задача", "priority": 0},
        {"title": "Задача", "priority": 4},
        {"title": "Задача", "priority": "high"},
        {"title": "Задача", "description": "x" * 2001},
        {"title": "Задача", "due_date": "завтра"},
        {"title": "Задача", "category_id": 0},
        {"title": None},
    ],
)
async def test_create_task_validation(client, auth_headers, data):
    response = await client.post(URL, json=data, headers=auth_headers)
    assert response.status_code == 422


async def test_tasks_require_auth(client):
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json={"title": "A"})).status_code == 401


async def test_get_task(client, auth_headers):
    task = await create_task(client, auth_headers)
    response = await client.get(f"{URL}/{task['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == task


@pytest.mark.parametrize(
    "method, path, status_code",
    [
        ("GET", "/999", 404),
        ("PATCH", "/999", 404),
        ("PATCH", "/999/status", 404),
        ("DELETE", "/999", 404),
        ("GET", "/0", 422),
        ("GET", "/abc", 422),
    ],
)
async def test_task_not_found(
    client, auth_headers, method, path, status_code
):
    response = await client.request(
        method, URL + path, json={"status": "done"}, headers=auth_headers
    )
    assert response.status_code == status_code


async def test_other_user_task_hidden(client, auth_headers, other_headers):
    task = await create_task(client, auth_headers)
    url = f"{URL}/{task['id']}"

    assert (await client.get(url, headers=other_headers)).status_code == 404
    response = await client.patch(
        url, json={"title": "Взлом"}, headers=other_headers
    )
    assert response.status_code == 404
    response = await client.patch(
        f"{url}/status", json={"status": "done"}, headers=other_headers
    )
    assert response.status_code == 404
    assert (await client.delete(url, headers=other_headers)).status_code == 404
    assert (await get_list(client, other_headers))["total"] == 0

    response = await client.get(url, headers=auth_headers)
    assert response.json()["title"] == "Задача"


async def test_update_task_partial(client, auth_headers):
    task = await create_task(
        client, auth_headers, description="Описание", priority=1
    )
    response = await client.patch(
        f"{URL}/{task['id']}", json={"title": "Новое"}, headers=auth_headers
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Новое"
    assert body["description"] == "Описание"
    assert body["priority"] == 1


async def test_update_task_category(client, auth_headers):
    category_id = (await create_category(client, auth_headers))["id"]
    task = await create_task(client, auth_headers)
    url = f"{URL}/{task['id']}"

    response = await client.patch(
        url, json={"category_id": category_id}, headers=auth_headers
    )
    assert response.json()["category_id"] == category_id

    response = await client.patch(
        url, json={"category_id": None}, headers=auth_headers
    )
    assert response.json()["category_id"] is None


async def test_update_task_unknown_category(client, auth_headers):
    task = await create_task(client, auth_headers)
    response = await client.patch(
        f"{URL}/{task['id']}", json={"category_id": 999}, headers=auth_headers
    )
    assert response.status_code == 404


@pytest.mark.parametrize(
    "data",
    [
        {"title": None},
        {"title": ""},
        {"priority": None},
        {"priority": 5},
        {"status": None},
        {"status": "unknown"},
    ],
)
async def test_update_task_validation(client, auth_headers, data):
    task = await create_task(client, auth_headers)
    response = await client.patch(
        f"{URL}/{task['id']}", json=data, headers=auth_headers
    )
    assert response.status_code == 422


async def test_update_status_through_patch(client, auth_headers):
    task = await create_task(client, auth_headers)
    response = await client.patch(
        f"{URL}/{task['id']}", json={"status": "done"}, headers=auth_headers
    )
    assert response.json()["status"] == "done"
    assert response.json()["completed_at"] is not None


async def test_delete_task(client, auth_headers):
    task = await create_task(client, auth_headers)
    url = f"{URL}/{task['id']}"
    assert (await client.delete(url, headers=auth_headers)).status_code == 204
    assert (await client.get(url, headers=auth_headers)).status_code == 404
    assert (await client.delete(url, headers=auth_headers)).status_code == 404


async def test_mark_done_and_back(client, auth_headers):
    task = await create_task(client, auth_headers)
    url = f"{URL}/{task['id']}/status"

    response = await client.patch(
        url, json={"status": "in_progress"}, headers=auth_headers
    )
    assert response.json()["status"] == "in_progress"
    assert response.json()["completed_at"] is None

    response = await client.patch(
        url, json={"status": "done"}, headers=auth_headers
    )
    assert response.status_code == 200
    completed_at = response.json()["completed_at"]
    assert completed_at is not None

    response = await client.patch(
        url, json={"status": "done"}, headers=auth_headers
    )
    assert response.json()["completed_at"] == completed_at

    response = await client.patch(
        url, json={"status": "new"}, headers=auth_headers
    )
    assert response.json()["status"] == "new"
    assert response.json()["completed_at"] is None


@pytest.mark.parametrize("data", [{}, {"status": "finished"}, {"status": 1}])
async def test_change_status_validation(client, auth_headers, data):
    task = await create_task(client, auth_headers)
    response = await client.patch(
        f"{URL}/{task['id']}/status", json=data, headers=auth_headers
    )
    assert response.status_code == 422


async def test_pagination(client, auth_headers):
    for i in range(25):
        await create_task(client, auth_headers, title=f"Задача {i}")

    page1 = await get_list(client, auth_headers, size=10, page=1)
    page3 = await get_list(client, auth_headers, size=10, page=3)
    assert page1["total"] == 25
    assert page1["pages"] == 3
    assert len(page1["items"]) == 10
    assert len(page3["items"]) == 5

    ids1 = {t["id"] for t in page1["items"]}
    ids3 = {t["id"] for t in page3["items"]}
    assert not ids1 & ids3


async def test_page_out_of_range(client, auth_headers):
    await create_task(client, auth_headers)
    data = await get_list(client, auth_headers, page=5)
    assert data["items"] == []
    assert data["total"] == 1


async def test_empty_list(client, auth_headers):
    data = await get_list(client, auth_headers)
    assert data == {"items": [], "total": 0, "page": 1, "size": 20, "pages": 0}


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"size": 0},
        {"size": 101},
        {"sort_by": "password"},
        {"order": "up"},
        {"status": "closed"},
        {"priority": 7},
        {"due_from": "2030-02-01", "due_to": "2030-01-01"},
        {"due_from": "не дата"},
    ],
)
async def test_list_invalid_params(client, auth_headers, params):
    response = await client.get(URL, params=params, headers=auth_headers)
    assert response.status_code == 422


async def test_filter_by_status(client, auth_headers):
    task = await create_task(client, auth_headers, title="Готовая")
    await create_task(client, auth_headers, title="Новая")
    await client.patch(
        f"{URL}/{task['id']}/status",
        json={"status": "done"},
        headers=auth_headers,
    )

    done = await get_list(client, auth_headers, status="done")
    new = await get_list(client, auth_headers, status="new")
    assert [t["title"] for t in done["items"]] == ["Готовая"]
    assert [t["title"] for t in new["items"]] == ["Новая"]


async def test_filter_by_category(client, auth_headers):
    work = (await create_category(client, auth_headers, "Работа"))["id"]
    home = (await create_category(client, auth_headers, "Дом"))["id"]
    await create_task(client, auth_headers, title="Отчёт", category_id=work)
    await create_task(client, auth_headers, title="Уборка", category_id=home)
    await create_task(client, auth_headers, title="Без категории")

    data = await get_list(client, auth_headers, category_id=work)
    assert [t["title"] for t in data["items"]] == ["Отчёт"]


async def test_filter_by_priority(client, auth_headers):
    await create_task(client, auth_headers, title="Срочно", priority=3)
    await create_task(client, auth_headers, title="Потом", priority=1)
    data = await get_list(client, auth_headers, priority=3)
    assert [t["title"] for t in data["items"]] == ["Срочно"]


async def test_filter_combined(client, auth_headers):
    work = (await create_category(client, auth_headers))["id"]
    await create_task(client, auth_headers, title="A", category_id=work)
    await create_task(
        client, auth_headers, title="B", category_id=work, priority=3
    )
    await create_task(client, auth_headers, title="C", priority=3)
    data = await get_list(
        client, auth_headers, category_id=work, priority=3, status="new"
    )
    assert [t["title"] for t in data["items"]] == ["B"]


async def test_search_by_title(client, auth_headers):
    await create_task(client, auth_headers, title="Купить молоко")
    await create_task(client, auth_headers, title="Позвонить маме")
    data = await get_list(client, auth_headers, search="МОЛОК")
    assert [t["title"] for t in data["items"]] == ["Купить молоко"]


async def test_search_special_symbols(client, auth_headers):
    await create_task(client, auth_headers, title="Скидка 50%")
    await create_task(client, auth_headers, title="Скидка 500")
    data = await get_list(client, auth_headers, search="50%")
    assert [t["title"] for t in data["items"]] == ["Скидка 50%"]

    data = await get_list(client, auth_headers, search="_")
    assert data["total"] == 0


async def test_filter_by_due_date(client, auth_headers):
    await create_task(client, auth_headers, title="Январь",
                      due_date="2030-01-10T18:00:00Z")
    await create_task(client, auth_headers, title="Март",
                      due_date="2030-03-10T09:00:00Z")
    await create_task(client, auth_headers, title="Без срока")

    data = await get_list(
        client, auth_headers, due_from="2030-01-01", due_to="2030-01-10"
    )
    assert [t["title"] for t in data["items"]] == ["Январь"]

    data = await get_list(client, auth_headers, due_from="2030-02-01")
    assert [t["title"] for t in data["items"]] == ["Март"]


async def test_sql_injection_in_search(client, auth_headers):
    await create_task(client, auth_headers, title="Обычная задача")
    payload = "'; DROP TABLE tasks; --"
    data = await get_list(client, auth_headers, search=payload)
    assert data["total"] == 0
    assert (await get_list(client, auth_headers))["total"] == 1


async def test_sql_injection_in_login(client, session_maker):
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": "' OR '1'='1", "password": "' OR '1'='1"},
    )
    assert response.status_code == 401
    async with session_maker() as session:
        count = await session.scalar(text("SELECT count(*) FROM users"))
    assert count == 0


async def test_sort_by_priority(client, auth_headers):
    await create_task(client, auth_headers, title="Средний", priority=2)
    await create_task(client, auth_headers, title="Высокий", priority=3)
    await create_task(client, auth_headers, title="Низкий", priority=1)

    desc = await get_list(client, auth_headers, sort_by="priority")
    asc = await get_list(client, auth_headers, sort_by="priority", order="asc")
    assert [t["priority"] for t in desc["items"]] == [3, 2, 1]
    assert [t["priority"] for t in asc["items"]] == [1, 2, 3]


async def test_sort_by_due_date_nulls_last(client, auth_headers):
    await create_task(client, auth_headers, title="Без срока")
    await create_task(client, auth_headers, title="Поздно",
                      due_date="2030-05-01T00:00:00Z")
    await create_task(client, auth_headers, title="Рано",
                      due_date="2030-01-01T00:00:00Z")

    asc = await get_list(client, auth_headers, sort_by="due_date", order="asc")
    desc = await get_list(client, auth_headers, sort_by="due_date")
    assert [t["title"] for t in asc["items"]] == [
        "Рано", "Поздно", "Без срока"
    ]
    assert [t["title"] for t in desc["items"]] == [
        "Поздно", "Рано", "Без срока"
    ]


async def test_sort_by_title(client, auth_headers):
    for title in ["Бета", "Альфа", "Гамма"]:
        await create_task(client, auth_headers, title=title)
    data = await get_list(client, auth_headers, sort_by="title", order="asc")
    assert [t["title"] for t in data["items"]] == ["Альфа", "Бета", "Гамма"]


async def test_default_sort_newest_first(client, auth_headers):
    first = await create_task(client, auth_headers, title="Первая")
    second = await create_task(client, auth_headers, title="Вторая")
    data = await get_list(client, auth_headers)
    ids = [t["id"] for t in data["items"]]
    assert ids.index(second["id"]) < ids.index(first["id"])
