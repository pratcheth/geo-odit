import pytest
from httpx import AsyncClient
from unittest.mock import patch, MagicMock

from app.models.user import User


@pytest.mark.asyncio
async def test_get_usage_free_plan(client: AsyncClient):
    response = await client.get("/api/v1/billing/usage")
    assert response.status_code == 200
    data = response.json()
    assert data["plan"] == "free"
    assert data["audits_used"] == 0
    assert data["audits_limit"] == 3
    assert data["can_run_audit"] is True


@pytest.mark.asyncio
@patch("app.services.billing_service.stripe")
@patch("app.services.billing_service._get_stripe_price_ids")
async def test_create_checkout_session(mock_price_ids, mock_stripe, client: AsyncClient):
    mock_price_ids.return_value = {
        "starter": "price_starter_test",
        "pro": "price_pro_test",
        "agency": "price_agency_test",
    }
    mock_stripe.Customer.create.return_value = MagicMock(id="cus_123")
    mock_stripe.checkout.Session.create.return_value = MagicMock(
        url="https://checkout.stripe.com/test"
    )

    response = await client.post(
        "/api/v1/billing/checkout-session",
        json={"plan": "starter"},
    )
    assert response.status_code == 200
    assert "checkout_url" in response.json()


@pytest.mark.asyncio
async def test_create_checkout_invalid_plan(client: AsyncClient):
    response = await client.post(
        "/api/v1/billing/checkout-session",
        json={"plan": "nonexistent"},
    )
    assert response.status_code == 422
