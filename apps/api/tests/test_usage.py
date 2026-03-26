import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import Audit, AuditStatus
from app.models.project import Project
from app.models.user import User, PlanType
from app.services.usage_service import UsageService


@pytest_asyncio.fixture
async def project(db_session: AsyncSession, test_user: User) -> Project:
    p = Project(user_id=test_user.id, name="Test", domain="test.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest_asyncio.fixture
async def usage_service():
    return UsageService()


@pytest.mark.asyncio
async def test_free_user_has_3_audit_limit(usage_service: UsageService, db_session, test_user):
    limit = usage_service.get_audit_limit(test_user)
    assert limit == 3


@pytest.mark.asyncio
async def test_count_zero_for_new_user(usage_service: UsageService, db_session, test_user):
    count = await usage_service.get_monthly_audit_count(db_session, test_user)
    assert count == 0


@pytest.mark.asyncio
async def test_can_audit_when_under_limit(usage_service: UsageService, db_session, test_user):
    can = await usage_service.can_run_audit(db_session, test_user)
    assert can is True


@pytest.mark.asyncio
async def test_cannot_audit_when_at_limit(
    usage_service: UsageService, db_session, test_user, project
):
    for _ in range(3):
        audit = Audit(
            user_id=test_user.id,
            project_id=project.id,
            url="https://test.com",
            status=AuditStatus.completed,
        )
        db_session.add(audit)
    await db_session.commit()

    can = await usage_service.can_run_audit(db_session, test_user)
    assert can is False


@pytest.mark.asyncio
async def test_failed_audits_not_counted(
    usage_service: UsageService, db_session, test_user, project
):
    for i in range(3):
        audit = Audit(
            user_id=test_user.id,
            project_id=project.id,
            url="https://test.com",
            status=AuditStatus.failed,
        )
        db_session.add(audit)
    await db_session.commit()

    count = await usage_service.get_monthly_audit_count(db_session, test_user)
    assert count == 0

    can = await usage_service.can_run_audit(db_session, test_user)
    assert can is True
