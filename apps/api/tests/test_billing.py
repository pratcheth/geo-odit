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
async def test_create_checkout_session(mock_stripe, client: AsyncClient):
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
    assert response.status_code == 400
