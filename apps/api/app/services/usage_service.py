from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import Audit, AuditStatus
from app.models.subscription import Subscription
from app.models.user import User, PlanType

PLAN_AUDIT_LIMITS = {
    PlanType.free: 3,
    PlanType.starter: 30,
    PlanType.pro: -1,
    PlanType.agency: -1,
}


class UsageService:
    def get_audit_limit(self, user: User) -> int:
        return PLAN_AUDIT_LIMITS.get(user.plan, 3)

    async def get_billing_period_start(self, db: AsyncSession, user: User) -> datetime:
        if user.plan == PlanType.free:
            now = datetime.now(timezone.utc)
            return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        result = await db.execute(
            select(Subscription).where(Subscription.user_id == user.id)
        )
        sub = result.scalar_one_or_none()
        if sub and sub.current_period_start:
            return sub.current_period_start

        now = datetime.now(timezone.utc)
        return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    async def get_monthly_audit_count(self, db: AsyncSession, user: User) -> int:
        period_start = await self.get_billing_period_start(db, user)

        result = await db.execute(
            select(func.count())
            .select_from(Audit)
            .where(
                Audit.user_id == user.id,
                Audit.created_at >= period_start,
                Audit.status.in_([AuditStatus.completed, AuditStatus.running, AuditStatus.pending]),
            )
        )
        return result.scalar() or 0

    async def can_run_audit(self, db: AsyncSession, user: User) -> bool:
        limit = self.get_audit_limit(user)
        if limit == -1:
            return True
        count = await self.get_monthly_audit_count(db, user)
        return count < limit

    async def get_usage_summary(self, db: AsyncSession, user: User) -> dict:
        limit = self.get_audit_limit(user)
        count = await self.get_monthly_audit_count(db, user)
        return {
            "plan": user.plan.value,
            "audits_used": count,
            "audits_limit": limit if limit != -1 else None,
            "can_run_audit": limit == -1 or count < limit,
        }
