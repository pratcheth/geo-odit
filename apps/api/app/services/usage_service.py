from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import Audit, AuditStatus
from app.models.brand_tracker import BrandTracker, TrackingFrequency
from app.models.site_audit import SiteAudit, SiteAuditStatus, SiteAuditType
from app.models.subscription import Subscription
from app.models.user import User, PlanType

PLAN_AUDIT_LIMITS = {
    PlanType.free: 3,
    PlanType.starter: 30,
    PlanType.pro: -1,
    PlanType.agency: -1,
}

# Multi-page and competitor comparison are high-COGS features — tightly
# quota'd to protect margin. Starter does NOT get multi-page at all — it's
# the differentiator that drives upgrades to Pro.
#
# `max_pages` is the ceiling per individual site audit run.
# `monthly_runs` is the total site audits (multi-page + competitor combined)
# allowed per billing period.
# `max_competitors` is the ceiling for competitor_comparison child count.
PLAN_SITE_AUDIT_LIMITS = {
    PlanType.free:    {"max_pages": 0,  "monthly_runs": 0, "max_competitors": 0},
    PlanType.starter: {"max_pages": 0,  "monthly_runs": 0, "max_competitors": 0},
    PlanType.pro:     {"max_pages": 20, "monthly_runs": 2, "max_competitors": 2},
    PlanType.agency:  {"max_pages": 50, "monthly_runs": 4, "max_competitors": 4},
}

# Brand tracking — the recurring-revenue moat. Caps tuned to keep COGS
# under control:
#   Starter: 5 prompts × 2 platforms × weekly = 40 queries/month ≈ $1
#   Pro:     15 prompts × 3 platforms × daily = 1,350 queries/month ≈ $35
#   Agency:  30 prompts × 3 platforms × daily = 2,700 queries/month ≈ $70
# Platforms cap is 3 (perplexity, claude, openai) — matches current
# platform integrations. Starter does NOT get daily frequency.
PLAN_TRACKING_QUOTAS = {
    PlanType.free:    {"max_prompts": 0,  "max_platforms": 0, "max_trackers": 0, "allowed_frequencies": []},
    PlanType.starter: {"max_prompts": 5,  "max_platforms": 2, "max_trackers": 1, "allowed_frequencies": ["weekly"]},
    PlanType.pro:     {"max_prompts": 15, "max_platforms": 3, "max_trackers": 5, "allowed_frequencies": ["weekly", "daily"]},
    PlanType.agency:  {"max_prompts": 30, "max_platforms": 3, "max_trackers": 20, "allowed_frequencies": ["weekly", "daily"]},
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
        site_limits = self.get_site_audit_limits(user)
        site_count = await self.get_monthly_site_audit_count(db, user)
        tracking = self.get_tracking_quotas(user)
        tracker_count = await self.get_tracker_count(db, user)
        return {
            "plan": user.plan.value,
            "audits_used": count,
            "audits_limit": limit if limit != -1 else None,
            "can_run_audit": limit == -1 or count < limit,
            "site_audits_used": site_count,
            "site_audits_limit": site_limits["monthly_runs"],
            "site_audit_max_pages": site_limits["max_pages"],
            "site_audit_max_competitors": site_limits["max_competitors"],
            "trackers_used": tracker_count,
            "trackers_limit": tracking["max_trackers"],
            "tracker_max_prompts": tracking["max_prompts"],
            "tracker_max_platforms": tracking["max_platforms"],
            "tracker_allowed_frequencies": tracking["allowed_frequencies"],
        }

    # ── Site audit quotas (multi-page + competitor comparison) ─────────────

    def get_site_audit_limits(self, user: User) -> dict:
        return PLAN_SITE_AUDIT_LIMITS.get(
            user.plan, PLAN_SITE_AUDIT_LIMITS[PlanType.free]
        )

    async def get_monthly_site_audit_count(
        self, db: AsyncSession, user: User
    ) -> int:
        period_start = await self.get_billing_period_start(db, user)
        result = await db.execute(
            select(func.count())
            .select_from(SiteAudit)
            .where(
                SiteAudit.user_id == user.id,
                SiteAudit.created_at >= period_start,
                SiteAudit.status.in_(
                    [SiteAuditStatus.completed, SiteAuditStatus.running, SiteAuditStatus.pending]
                ),
            )
        )
        return result.scalar() or 0

    async def can_run_site_audit(
        self, db: AsyncSession, user: User, audit_type: SiteAuditType
    ) -> tuple[bool, str]:
        """Returns (allowed, reason_if_denied)."""
        limits = self.get_site_audit_limits(user)
        if limits["monthly_runs"] == 0:
            return False, (
                f"Site audits (multi-page + competitor comparison) require Pro or Agency plan. "
                f"Your current plan: {user.plan.value}."
            )
        count = await self.get_monthly_site_audit_count(db, user)
        if count >= limits["monthly_runs"]:
            return False, (
                f"Monthly site audit limit reached ({limits['monthly_runs']} for {user.plan.value}). "
                f"Resets at the start of your next billing period."
            )
        return True, ""

    # ── Brand tracking quotas ──────────────────────────────────────────────

    def get_tracking_quotas(self, user: User) -> dict:
        return PLAN_TRACKING_QUOTAS.get(
            user.plan, PLAN_TRACKING_QUOTAS[PlanType.free]
        )

    async def get_tracker_count(self, db: AsyncSession, user: User) -> int:
        """Count trackers owned by the user (regardless of project)."""
        result = await db.execute(
            select(func.count())
            .select_from(BrandTracker)
            .where(BrandTracker.user_id == user.id)
        )
        return result.scalar() or 0

    async def can_create_tracker(
        self,
        db: AsyncSession,
        user: User,
        *,
        prompt_count: int,
        platform_count: int,
        frequency: TrackingFrequency,
    ) -> tuple[bool, str]:
        """Validate tracker config against plan quotas. Returns (allowed, reason)."""
        q = self.get_tracking_quotas(user)

        if q["max_trackers"] == 0:
            return False, (
                f"Brand tracking is not available on the {user.plan.value} plan. "
                f"Upgrade to Starter or higher to unlock brand monitoring."
            )

        current = await self.get_tracker_count(db, user)
        if current >= q["max_trackers"]:
            return False, (
                f"Tracker limit reached ({q['max_trackers']} for {user.plan.value}). "
                f"Delete an existing tracker or upgrade."
            )

        if prompt_count > q["max_prompts"]:
            return False, (
                f"Your plan allows up to {q['max_prompts']} prompts per tracker. "
                f"You provided {prompt_count}."
            )

        if platform_count > q["max_platforms"]:
            return False, (
                f"Your plan allows up to {q['max_platforms']} platforms per tracker. "
                f"You provided {platform_count}."
            )

        if frequency.value not in q["allowed_frequencies"]:
            allowed = ", ".join(q["allowed_frequencies"]) or "none"
            return False, (
                f"Frequency '{frequency.value}' not allowed on {user.plan.value}. "
                f"Allowed: {allowed}."
            )

        return True, ""
