import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch

from app.models.project import Project
from app.models.audit import Audit, AuditStatus
from app.models.user import User, PlanType


@pytest_asyncio.fixture
async def project(db_session: AsyncSession, test_user: User) -> Project:
    p = Project(user_id=test_user.id, name="Test Site", domain="test.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest_asyncio.fixture
async def completed_audit(db_session: AsyncSession, project: Project) -> Audit:
    audit = Audit(
        user_id=project.user_id,
        project_id=project.id,
        url="https://test.com",
        status=AuditStatus.completed,
        geo_score=72.0,
        citability_score=80.0,
        brand_score=60.0,
        eeat_score=70.0,
        technical_score=75.0,
        schema_score=50.0,
        platform_score=65.0,
        business_type="SaaS",
        platform_breakdown={"chatgpt": 72, "perplexity": 65},
        score_breakdown={"citability": {}},
        benchmark_context={"citability": "80 vs 70 avg"},
        results={
            "issues": [{"severity": "HIGH", "category": "schema", "title": "No JSON-LD", "description": "Missing.", "fix": "Add it."}],
            "action_plan": [{"priority": "high", "title": "Add Schema", "impact": "Big", "steps": ["Do it"]}],
        },
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)
    return audit


@pytest.mark.asyncio
async def test_download_report_free_plan_forbidden(client: AsyncClient, completed_audit: Audit, project: Project):
    response = await client.get(f"/api/v1/projects/{project.id}/audits/{completed_audit.id}/report")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_regenerate_report_free_plan_forbidden(client: AsyncClient, completed_audit: Audit, project: Project):
    response = await client.post(f"/api/v1/projects/{project.id}/audits/{completed_audit.id}/report/regenerate")
    assert response.status_code == 403


# --- Starter plan fixtures ---

@pytest_asyncio.fixture
async def starter_user(db_session: AsyncSession) -> User:
    user = User(id=uuid.uuid4(), clerk_id="user_starter_pdf", email="starter@test.com", plan=PlanType.starter)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def starter_client(db_session: AsyncSession, starter_user: User):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": starter_user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def starter_project(db_session: AsyncSession, starter_user: User) -> Project:
    p = Project(user_id=starter_user.id, name="Starter Site", domain="starter.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest_asyncio.fixture
async def starter_audit(db_session: AsyncSession, starter_project: Project, starter_user: User) -> Audit:
    audit = Audit(
        user_id=starter_user.id,
        project_id=starter_project.id,
        url="https://starter.com",
        status=AuditStatus.completed,
        geo_score=72.0,
        citability_score=80.0,
        brand_score=60.0,
        eeat_score=70.0,
        technical_score=75.0,
        schema_score=50.0,
        platform_score=65.0,
        results={"issues": [], "action_plan": []},
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)
    return audit


@pytest.mark.asyncio
async def test_regenerate_report_starter_plan(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project, tmp_path):
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)
        response = await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "pdf_path" in data


@pytest.mark.asyncio
async def test_download_report_after_regenerate(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project, tmp_path):
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)
        await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
        response = await starter_client.get(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
        )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:5] == b"%PDF-"


@pytest.mark.asyncio
async def test_download_report_404_when_not_generated(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project):
    response = await starter_client.get(
        f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_full_pdf_flow_regenerate_then_download(starter_client, starter_audit, starter_project, tmp_path):
    """Integration: regenerate → download → verify PDF content."""
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)

        # Regenerate
        regen_resp = await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
        assert regen_resp.status_code == 200
        pdf_path = regen_resp.json()["pdf_path"]
        assert pdf_path.endswith(".pdf")

        # Download
        dl_resp = await starter_client.get(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
        )
        assert dl_resp.status_code == 200
        assert dl_resp.headers["content-type"] == "application/pdf"
        assert len(dl_resp.content) > 1000

        # Verify PDF on disk
        import os
        abs_path = os.path.join(str(tmp_path), pdf_path)
        assert os.path.exists(abs_path)
        with open(abs_path, "rb") as f:
            assert f.read(5) == b"%PDF-"


@pytest.mark.asyncio
async def test_regenerate_pending_audit_fails(starter_client, starter_project, db_session, starter_user):
    pending_audit = Audit(
        user_id=starter_user.id,
        project_id=starter_project.id,
        url="https://starter.com/pending",
        status=AuditStatus.pending,
    )
    db_session.add(pending_audit)
    await db_session.commit()
    await db_session.refresh(pending_audit)

    response = await starter_client.post(
        f"/api/v1/projects/{starter_project.id}/audits/{pending_audit.id}/report/regenerate"
    )
    assert response.status_code == 400
    assert "completed" in response.json()["detail"].lower()
