import pytest

from tests.conftest import create_category, create_task

URL = "/api/v1/categories"


async def test_create_category(client, auth_headers):
    category = await create_category(client, auth_headers, "  Работа  ")
    assert category["name"] == "Работа"
    assert category["id"] > 0


async def test_list_categories_sorted(client, auth_headers):
    await create_category(client, auth_headers, "Учёба")
    await create_category(client, auth_headers, "Дом")
    response = await client.get(URL, headers=auth_headers)
    assert response.status_code == 200
    assert [c["name"] for c in response.json()] == ["Дом", "Учёба"]


async def test_get_category(client, auth_headers):
    category = await create_category(client, auth_headers)
    url = f"{URL}/{category['id']}"
    response = await client.get(url, headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == category


async def test_update_category(client, auth_headers):
    category = await create_category(client, auth_headers)
    response = await client.put(
        f"{URL}/{category['id']}", json={"name": "Хобби"}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Хобби"


async def test_delete_category(client, auth_headers):
    category = await create_category(client, auth_headers)
    url = f"{URL}/{category['id']}"
    response = await client.delete(url, headers=auth_headers)
    assert response.status_code == 204
    response = await client.get(url, headers=auth_headers)
    assert response.status_code == 404


async def test_delete_category_keeps_tasks(client, auth_headers):
    category = await create_category(client, auth_headers)
    task = await create_task(client, auth_headers, category_id=category["id"])
    await client.delete(f"{URL}/{category['id']}", headers=auth_headers)

    response = await client.get(
        f"/api/v1/tasks/{task['id']}", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["category_id"] is None


async def test_duplicate_name(client, auth_headers):
    await create_category(client, auth_headers, "Работа")
    response = await client.post(
        URL, json={"name": "Работа"}, headers=auth_headers
    )
    assert response.status_code == 409


async def test_duplicate_name_on_update(client, auth_headers):
    await create_category(client, auth_headers, "Работа")
    second = await create_category(client, auth_headers, "Дом")
    response = await client.put(
        f"{URL}/{second['id']}", json={"name": "Работа"}, headers=auth_headers
    )
    assert response.status_code == 409


async def test_same_name_for_different_users(
    client, auth_headers, other_headers
):
    await create_category(client, auth_headers, "Работа")
    await create_category(client, other_headers, "Работа")


async def test_other_user_category_hidden(client, auth_headers, other_headers):
    category = await create_category(client, auth_headers)
    url = f"{URL}/{category['id']}"

    assert (await client.get(url, headers=other_headers)).status_code == 404
    response = await client.put(url, json={"name": "X"}, headers=other_headers)
    assert response.status_code == 404
    assert (await client.delete(url, headers=other_headers)).status_code == 404
    assert (await client.get(URL, headers=other_headers)).json() == []


async def test_category_not_found(client, auth_headers):
    response = await client.get(f"{URL}/12345", headers=auth_headers)
    assert response.status_code == 404


@pytest.mark.parametrize("category_id", ["0", "-1", "abc"])
async def test_invalid_category_id(client, auth_headers, category_id):
    response = await client.get(f"{URL}/{category_id}", headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.parametrize("name", ["", "   ", "x" * 51])
async def test_invalid_name(client, auth_headers, name):
    response = await client.post(
        URL, json={"name": name}, headers=auth_headers
    )
    assert response.status_code == 422


async def test_categories_require_auth(client):
    assert (await client.get(URL)).status_code == 401
    assert (await client.post(URL, json={"name": "A"})).status_code == 401
