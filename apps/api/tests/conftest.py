import asyncio
import json
import uuid
from typing import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from httpx import ASGITransport, AsyncClient
from jose import jwt as jose_jwt
from jose.utils import long_to_base64
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.database import get_db
from app.main import app
from app.models import Base
from app.models.user import User, PlanType

# Use SQLite for tests (no Docker needed)
TEST_DB_URL = "sqlite+aiosqlite:///file::memory:?cache=shared&uri=true"

engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

# Generate a test RSA key pair (used across all tests)
_test_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_test_public_key = _test_private_key.public_key()
_TEST_KID = "test-key-id"


def _build_jwks() -> dict:
    """Build a JWKS dict from the test public key."""
    pub_numbers = _test_public_key.public_numbers()
    return {
        "keys": [
            {
                "kty": "RSA",
                "kid": _TEST_KID,
                "use": "sig",
                "alg": "RS256",
                "n": long_to_base64(pub_numbers.n).decode(),
                "e": long_to_base64(pub_numbers.e).decode(),
            }
        ]
    }


def make_signed_token(claims: dict, kid: str = _TEST_KID) -> str:
    """Create an RS256-signed JWT with the test private key."""
    pem = _test_private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return jose_jwt.encode(claims, pem, algorithm="RS256", headers={"kid": kid})


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(autouse=True)
async def mock_jwks():
    """Patch _fetch_jwks so tests never make real HTTP calls."""
    import app.middleware.auth as auth_module

    jwks = _build_jwks()
    with patch.object(auth_module, "_fetch_jwks", new_callable=AsyncMock, return_value=jwks):
        yield jwks


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with TestSession() as session:
        yield session


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        clerk_id="user_test_123",
        email="test@example.com",
        plan=PlanType.free,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def client(db_session: AsyncSession, test_user: User):
    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    mock_token = make_signed_token({"sub": test_user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {mock_token}"
        yield ac
    app.dependency_overrides.clear()
