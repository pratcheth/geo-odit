import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.billing import CheckoutSessionRequest, CheckoutSessionResponse, UsageResponse
from app.services import billing_service
from app.services.usage_service import UsageService

router = APIRouter(prefix="/api/v1/billing", tags=["billing"])
usage_service = UsageService()


@router.get("/usage", response_model=UsageResponse)
async def get_usage(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    return await usage_service.get_usage_summary(db, user)


@router.post("/checkout-session", response_model=CheckoutSessionResponse)
async def create_checkout(
    data: CheckoutSessionRequest,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    url = await billing_service.create_checkout_session(db, user, data.plan)
    return CheckoutSessionResponse(checkout_url=url)


@router.post("/portal")
async def create_portal(
    user: CurrentUser,
):
    url = await billing_service.create_portal_session(user)
    return {"portal_url": url}


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.stripe_webhook_secret
        )
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payload")
    except stripe.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    await billing_service.handle_webhook_event(db, event)
    return {"status": "ok"}
