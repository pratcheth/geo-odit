import pytest
from httpx import ASGITransport, AsyncClient
from jose import jwt as jose_jwt

from app.database import get_db
from app.main import app
from tests.conftest import TestSession, make_signed_token


@pytest.mark.asyncio
async def test_missing_auth_header(db_session):
    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Missing or invalid authorization header" in response.json()["detail"]


@pytest.mark.asyncio
async def test_malformed_token(db_session):
    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = "Bearer not-a-jwt"
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_forged_token_wrong_signature(db_session):
    """A token signed with a different key must be rejected."""
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization

    # Generate a DIFFERENT private key (attacker's key)
    attacker_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    attacker_pem = attacker_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    forged_token = jose_jwt.encode(
        {"sub": "user_attacker"},
        attacker_pem,
        algorithm="RS256",
        headers={"kid": "test-key-id"},  # uses correct kid but wrong key
    )

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {forged_token}"
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "Invalid token" in response.json()["detail"]


@pytest.mark.asyncio
async def test_token_with_unknown_kid(db_session):
    """A token with a kid not in JWKS must be rejected."""
    token = make_signed_token({"sub": "user_test_123"}, kid="unknown-kid")

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    assert response.status_code == 401
    assert "signing key not found" in response.json()["detail"]


@pytest.mark.asyncio
async def test_valid_token_existing_user(client):
    """A valid signed token for an existing user should succeed."""
    response = await client.get("/api/v1/projects")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_valid_token_auto_creates_user(db_session):
    """A valid token for a new clerk_id should auto-create the user."""
    new_clerk_id = "user_brand_new"
    token = make_signed_token({"sub": new_clerk_id, "email": "new@example.com"})

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    # Should succeed (200) because the user is auto-created
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_hs256_token_rejected(db_session):
    """An HS256-signed token (not RS256) must be rejected even with valid claims."""
    forged_token = jose_jwt.encode(
        {"sub": "user_test_123"},
        "some-secret",
        algorithm="HS256",
    )

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {forged_token}"
        response = await ac.get("/api/v1/projects")
    app.dependency_overrides.clear()

    assert response.status_code == 401
