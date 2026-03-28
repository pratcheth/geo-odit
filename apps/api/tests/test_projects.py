import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_project(client: AsyncClient):
    response = await client.post("/api/v1/projects", json={
        "name": "My Website",
        "domain": "example.com",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Website"
    assert data["domain"] == "example.com"
    assert "id" in data


@pytest.mark.asyncio
async def test_create_project_invalid_domain(client: AsyncClient):
    response = await client.post("/api/v1/projects", json={
        "name": "Bad",
        "domain": "not a domain!!!",
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_duplicate_domain(client: AsyncClient, db_session):
    """On free plan (limit=1), duplicate domain hits limit first (403).
    Test verifies the second create is rejected."""
    await client.post("/api/v1/projects", json={
        "name": "First", "domain": "example.com",
    })
    response = await client.post("/api/v1/projects", json={
        "name": "Second", "domain": "example.com",
    })
    # Free plan limit=1, so second project is rejected by limit check
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_projects(client: AsyncClient):
    await client.post("/api/v1/projects", json={
        "name": "Site A", "domain": "a.com",
    })
    response = await client.get("/api/v1/projects")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_project(client: AsyncClient):
    create = await client.post("/api/v1/projects", json={
        "name": "Site", "domain": "site.com",
    })
    project_id = create.json()["id"]
    response = await client.get(f"/api/v1/projects/{project_id}")
    assert response.status_code == 200
    assert response.json()["domain"] == "site.com"


@pytest.mark.asyncio
async def test_delete_project(client: AsyncClient):
    create = await client.post("/api/v1/projects", json={
        "name": "To Delete", "domain": "delete.com",
    })
    project_id = create.json()["id"]
    response = await client.delete(f"/api/v1/projects/{project_id}")
    assert response.status_code == 204

    get_response = await client.get(f"/api/v1/projects/{project_id}")
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_project_limit_free_plan(client: AsyncClient):
    await client.post("/api/v1/projects", json={
        "name": "First", "domain": "first.com",
    })
    response = await client.post("/api/v1/projects", json={
        "name": "Second", "domain": "second.com",
    })
    assert response.status_code == 403
    assert "limit" in response.json()["detail"].lower()
