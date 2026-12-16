ME_URL = "/api/v1/users/me"


async def test_get_me(client, auth_headers):
    response = await client.get(ME_URL, headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["login"] == "ivan"


async def test_update_me(client, auth_headers):
    response = await client.patch(
        ME_URL, json={"first_name": "Пётр"}, headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["first_name"] == "Пётр"
    assert response.json()["last_name"] == "Иванов"


async def test_update_me_empty_name(client, auth_headers):
    response = await client.patch(
        ME_URL, json={"first_name": ""}, headers=auth_headers
    )
    assert response.status_code == 422


async def test_update_me_requires_auth(client):
    response = await client.patch(ME_URL, json={"first_name": "Пётр"})
    assert response.status_code == 401
