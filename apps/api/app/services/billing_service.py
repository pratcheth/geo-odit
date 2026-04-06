import stripe
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User, PlanType
from app.models.subscription import Subscription, SubscriptionStatus

stripe.api_key = settings.stripe_secret_key

def _get_stripe_price_ids() -> dict[str, str]:
    return {
        "starter": settings.stripe_price_starter,
        "pro": settings.stripe_price_pro,
        "agency": settings.stripe_price_agency,
    }


async def create_checkout_session(db: AsyncSession, user: User, plan: str) -> str:
    price_ids = _get_stripe_price_ids()
    price_id = price_ids.get(plan, "")
    if not price_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Stripe price ID not configured for plan: {plan}",
        )

    # Create or retrieve Stripe customer
    if not user.stripe_customer_id:
        customer = stripe.Customer.create(
            email=user.email,
            metadata={"clerk_id": user.clerk_id, "user_id": str(user.id)},
        )
        user.stripe_customer_id = customer.id
        await db.commit()

    session = stripe.checkout.Session.create(
        customer=user.stripe_customer_id,
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url=f"{settings.app_url}/settings/billing?success=true",
        cancel_url=f"{settings.app_url}/settings/billing?canceled=true",
    )

    return session.url


async def create_portal_session(user: User) -> str:
    if not user.stripe_customer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No billing account found. Subscribe to a plan first.",
        )

    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url=f"{settings.app_url}/settings/billing",
    )
    return session.url


async def handle_webhook_event(db: AsyncSession, event: dict) -> None:
    event_type = event["type"]

    if event_type == "checkout.session.completed":
        session = event["data"]["object"]
        customer_id = session["customer"]
        subscription_id = session["subscription"]

        # Find user
        result = await db.execute(
            select(User).where(User.stripe_customer_id == customer_id)
        )
        user = result.scalar_one_or_none()
        if not user:
            return

        # Get subscription details from Stripe
        sub = stripe.Subscription.retrieve(subscription_id)
        plan = _price_id_to_plan(sub["items"]["data"][0]["price"]["id"])

        # Update user plan
        user.plan = PlanType(plan)

        # Create/update subscription record
        existing = await db.execute(
            select(Subscription).where(Subscription.user_id == user.id)
        )
        existing_sub = existing.scalar_one_or_none()

        if existing_sub:
            existing_sub.stripe_subscription_id = subscription_id
            existing_sub.status = SubscriptionStatus.active
            existing_sub.plan = plan
            existing_sub.current_period_start = _ts(sub["current_period_start"])
            existing_sub.current_period_end = _ts(sub["current_period_end"])
        else:
            new_sub = Subscription(
                user_id=user.id,
                stripe_subscription_id=subscription_id,
                status=SubscriptionStatus.active,
                plan=plan,
                current_period_start=_ts(sub["current_period_start"]),
                current_period_end=_ts(sub["current_period_end"]),
            )
            db.add(new_sub)

        await db.commit()

    elif event_type == "customer.subscription.updated":
        sub = event["data"]["object"]
        result = await db.execute(
            select(Subscription).where(
                Subscription.stripe_subscription_id == sub["id"]
            )
        )
        subscription = result.scalar_one_or_none()
        if subscription:
            subscription.status = SubscriptionStatus(sub["status"].replace("_", "_"))
            subscription.current_period_start = _ts(sub["current_period_start"])
            subscription.current_period_end = _ts(sub["current_period_end"])

            plan = _price_id_to_plan(sub["items"]["data"][0]["price"]["id"])
            subscription.plan = plan

            # Update user plan too
            user_result = await db.execute(
                select(User).where(User.id == subscription.user_id)
            )
            user = user_result.scalar_one_or_none()
            if user:
                user.plan = PlanType(plan)

            await db.commit()

    elif event_type == "customer.subscription.deleted":
        sub = event["data"]["object"]
        result = await db.execute(
            select(Subscription).where(
                Subscription.stripe_subscription_id == sub["id"]
            )
        )
        subscription = result.scalar_one_or_none()
        if subscription:
            subscription.status = SubscriptionStatus.canceled

            user_result = await db.execute(
                select(User).where(User.id == subscription.user_id)
            )
            user = user_result.scalar_one_or_none()
            if user:
                user.plan = PlanType.free

            await db.commit()


def _price_id_to_plan(price_id: str) -> str:
    for plan, pid in _get_stripe_price_ids().items():
        if pid == price_id:
            return plan
    return "free"


def _ts(timestamp: int):
    from datetime import datetime, timezone
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)
