import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch, MagicMock

from app.models.project import Project
from app.models.audit import Audit, AuditStatus
from app.models.user import User


@pytest_asyncio.fixture
async def project(db_session: AsyncSession, test_user: User) -> Project:
    p = Project(user_id=test_user.id, name="Test Site", domain="test.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_create_audit(mock_celery, client: AsyncClient, project: Project):
    mock_celery.send_task.return_value = MagicMock(id="task-123")
    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "https://test.com/page"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["url"] == "https://test.com/page"


@pytest.mark.asyncio
async def test_list_project_audits(client: AsyncClient, project: Project, db_session):
    audit = Audit(
        user_id=project.user_id, project_id=project.id,
        url="https://test.com", status=AuditStatus.completed, geo_score=75.0,
    )
    db_session.add(audit)
    await db_session.commit()

    response = await client.get(f"/api/v1/projects/{project.id}/audits")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_get_audit_result(client: AsyncClient, project: Project, db_session):
    audit = Audit(
        user_id=project.user_id, project_id=project.id,
        url="https://test.com", status=AuditStatus.completed,
        geo_score=75.0, citability_score=80.0, crawler_score=90.0,
        brand_score=50.0, content_quality_score=70.0,
        results={"test": True},
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)

    response = await client.get(f"/api/v1/projects/{project.id}/audits/{audit.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["geo_score"] == 75.0


@pytest.mark.asyncio
async def test_recent_audits(client: AsyncClient, project: Project, db_session):
    audit = Audit(
        user_id=project.user_id, project_id=project.id,
        url="https://test.com", status=AuditStatus.completed, geo_score=75.0,
    )
    db_session.add(audit)
    await db_session.commit()

    response = await client.get("/api/v1/audits/recent")
    assert response.status_code == 200
    assert len(response.json()) >= 1


@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_audit_limit_enforced(mock_celery, client: AsyncClient, project: Project, db_session):
    mock_celery.send_task.return_value = MagicMock(id="task-123")
    # Free plan: 3 audits
    for _ in range(3):
        audit = Audit(
            user_id=project.user_id, project_id=project.id,
            url="https://test.com", status=AuditStatus.completed, geo_score=50.0,
        )
        db_session.add(audit)
    await db_session.commit()

    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "https://test.com/new"},
    )
    assert response.status_code == 403
    assert "limit" in response.json()["detail"].lower()
