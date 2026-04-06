import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, PlanType
from app.models.project import Project
from sqlalchemy import select


@pytest_asyncio.fixture
async def agency_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        clerk_id="user_agency_123",
        email="agency@test.com",
        plan=PlanType.agency,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def agency_client(db_session: AsyncSession, agency_user: User):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": agency_user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_get_branding_empty(agency_client: AsyncClient):
    response = await agency_client.get("/api/v1/branding")
    assert response.status_code == 200
    data = response.json()
    assert data["company_name"] is None
    assert data["primary_color"] is None


@pytest.mark.asyncio
async def test_put_branding(agency_client: AsyncClient):
    response = await agency_client.put(
        "/api/v1/branding",
        json={"company_name": "Acme Agency", "primary_color": "#ff5500", "footer_text": "Powered by Acme"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["company_name"] == "Acme Agency"
    assert data["primary_color"] == "#ff5500"


@pytest.mark.asyncio
async def test_put_branding_updates_existing(agency_client: AsyncClient):
    await agency_client.put("/api/v1/branding", json={"company_name": "First"})
    response = await agency_client.put("/api/v1/branding", json={"company_name": "Second"})
    assert response.status_code == 200
    assert response.json()["company_name"] == "Second"


@pytest.mark.asyncio
async def test_branding_forbidden_for_free_plan(client: AsyncClient):
    response = await client.get("/api/v1/branding")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_branding_forbidden_for_starter_plan(db_session: AsyncSession):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token

    user = User(id=uuid.uuid4(), clerk_id="user_starter_branding", email="s@test.com", plan=PlanType.starter)
    db_session.add(user)
    await db_session.commit()

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        response = await ac.get("/api/v1/branding")
    app.dependency_overrides.clear()
    assert response.status_code == 403


@pytest_asyncio.fixture
async def agency_project(db_session: AsyncSession, agency_user: User) -> Project:
    p = Project(user_id=agency_user.id, name="Agency Site", domain="agency.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest.mark.asyncio
async def test_put_project_branding_override(agency_client: AsyncClient, agency_project):
    response = await agency_client.put(
        f"/api/v1/projects/{agency_project.id}/branding",
        json={"company_name": "Client Corp", "primary_color": "#00ff00"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["branding_overrides"]["company_name"] == "Client Corp"


@pytest.mark.asyncio
async def test_project_branding_forbidden_for_free(client: AsyncClient, db_session):
    result = await db_session.execute(
        select(User).where(User.clerk_id == "user_test_123")
    )
    user = result.scalar_one()
    p = Project(user_id=user.id, name="Free Site", domain="free.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)

    response = await client.put(
        f"/api/v1/projects/{p.id}/branding",
        json={"company_name": "Nope"},
    )
    assert response.status_code == 403
