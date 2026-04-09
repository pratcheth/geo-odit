# Security & Code Quality Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix critical security vulnerabilities (auth bypass, SSRF, missing rate limiting) and resolve code quality issues (TypeScript types, error handling, broken hooks) to make the platform production-ready.

**Architecture:** Backend-first approach — fix auth and validation at the API boundary, then harden the worker and core engine, then fix frontend type safety and error handling. Each task is independent and can be worked in order.

**Tech Stack:** Python 3.12 / FastAPI / SQLAlchemy / Celery / Next.js 16 / TypeScript / Clerk / Stripe

---

### Task 1: Fix JWT Token Verification (Critical Auth Bypass)

**Files:**
- Modify: `apps/api/app/middleware/auth.py:1-57`
- Modify: `apps/api/app/config.py:1-21`
- Modify: `apps/api/requirements.txt` (add `httpx` already present, add `jwcrypto`)
- Test: `apps/api/tests/test_auth.py` (create)
- Modify: `apps/api/tests/conftest.py:58-70`

**Context:** Currently `auth.py:29` uses `jwt.get_unverified_claims(token)` which extracts claims without verifying the signature. Any attacker can forge a JWT with any `sub` claim and impersonate any user. We need to fetch Clerk's JWKS public keys and verify the token signature properly.

- [ ] **Step 1: Write the failing test**

Create `apps/api/tests/test_auth.py`:

```python
import pytest
import pytest_asyncio
from httpx import AsyncClient
from jose import jwt as jose_jwt


@pytest.mark.asyncio
async def test_missing_auth_header(client: AsyncClient):
    """Request without Authorization header should return 401."""
    from app.main import app
    from httpx import ASGITransport, AsyncClient as HC

    transport = ASGITransport(app=app)
    async with HC(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/api/v1/billing/usage")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_malformed_token_rejected(client: AsyncClient):
    """A self-signed token with no matching JWKS key should be rejected."""
    from app.main import app
    from httpx import ASGITransport, AsyncClient as HC

    fake_token = jose_jwt.encode({"sub": "user_evil"}, "not-the-real-key", algorithm="HS256")
    transport = ASGITransport(app=app)
    async with HC(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {fake_token}"
        response = await ac.get("/api/v1/billing/usage")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_valid_token_accepted(client: AsyncClient):
    """The test client fixture uses a properly mocked token — should work."""
    response = await client.get("/api/v1/billing/usage")
    assert response.status_code == 200
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_auth.py -v`
Expected: `test_malformed_token_rejected` FAILS because current code accepts any token without verification.

- [ ] **Step 3: Add `clerk_jwks_url` to config**

In `apps/api/app/config.py`, add to the `Settings` class:

```python
class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://geoseo:geoseo_dev@localhost:5432/geoseo"
    redis_url: str = "redis://localhost:6379/0"
    clerk_secret_key: str = ""
    clerk_webhook_secret: str = ""
    clerk_jwks_url: str = ""  # e.g. https://your-app.clerk.accounts.dev/.well-known/jwks.json
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    cors_origins: str = "http://localhost:3000"
```

- [ ] **Step 4: Rewrite auth middleware with proper JWT verification**

Replace the entire contents of `apps/api/app/middleware/auth.py`:

```python
import logging
from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Request, status
from jose import JWTError, jwt, jwk
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import User, PlanType

logger = logging.getLogger(__name__)

_jwks_cache: dict | None = None


async def _get_jwks() -> dict:
    """Fetch and cache Clerk JWKS public keys."""
    global _jwks_cache
    if _jwks_cache:
        return _jwks_cache

    if not settings.clerk_jwks_url:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="CLERK_JWKS_URL not configured",
        )

    async with httpx.AsyncClient() as client:
        resp = await client.get(settings.clerk_jwks_url, timeout=10)
        resp.raise_for_status()
        _jwks_cache = resp.json()
        return _jwks_cache


def _find_signing_key(jwks: dict, kid: str) -> dict:
    """Find the key matching the token's kid header."""
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No matching signing key found",
    )


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid authorization header",
        )

    token = auth_header.split(" ", 1)[1]

    try:
        # Get the key ID from the token header
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing kid header",
            )

        # Fetch JWKS and find matching key
        jwks = await _get_jwks()
        signing_key = _find_signing_key(jwks, kid)

        # Verify token signature and decode claims
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )
        clerk_id = payload.get("sub")
        if not clerk_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing sub claim",
            )
    except JWTError as e:
        logger.warning(f"JWT verification failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    result = await db.execute(select(User).where(User.clerk_id == clerk_id))
    user = result.scalar_one_or_none()

    if not user:
        email = payload.get("email") or f"{clerk_id}@unknown.local"
        user = User(clerk_id=clerk_id, email=email, plan=PlanType.free)
        db.add(user)
        try:
            await db.commit()
            await db.refresh(user)
        except Exception:
            await db.rollback()
            result = await db.execute(select(User).where(User.clerk_id == clerk_id))
            user = result.scalar_one_or_none()
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to create user",
                )

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
```

- [ ] **Step 5: Update test conftest to mock JWKS properly**

Replace the `client` fixture in `apps/api/tests/conftest.py`:

```python
@pytest_asyncio.fixture
async def client(db_session: AsyncSession, test_user: User):
    from jose import jwt as jose_jwt
    from unittest.mock import patch, AsyncMock
    import json

    # Generate a test RSA key pair for proper JWT verification in tests
    from jose import jwk as jose_jwk
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_key = private_key.public_key()
    public_numbers = public_key.public_numbers()

    import base64
    def _int_to_base64(n, length):
        data = n.to_bytes(length, byteorder="big")
        return base64.urlsafe_b64encode(data).rstrip(b"=").decode()

    jwks_response = {
        "keys": [{
            "kty": "RSA",
            "kid": "test-key-1",
            "use": "sig",
            "alg": "RS256",
            "n": _int_to_base64(public_numbers.n, 256),
            "e": _int_to_base64(public_numbers.e, 3),
        }]
    }

    mock_token = jose_jwt.encode(
        {"sub": test_user.clerk_id, "email": test_user.email},
        private_pem.decode(),
        algorithm="RS256",
        headers={"kid": "test-key-1"},
    )

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db

    # Mock the JWKS fetch to return our test keys
    import app.middleware.auth as auth_module
    auth_module._jwks_cache = jwks_response
    auth_module.settings.clerk_jwks_url = "https://test.clerk.accounts.dev/.well-known/jwks.json"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {mock_token}"
        yield ac

    app.dependency_overrides.clear()
    auth_module._jwks_cache = None
```

- [ ] **Step 6: Add `cryptography` to test dependencies**

Add to `apps/api/requirements.txt` (already present via python-jose[cryptography], so no change needed — verify).

- [ ] **Step 7: Run all tests to verify**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All tests PASS, including `test_malformed_token_rejected`.

- [ ] **Step 8: Commit**

```bash
git add apps/api/app/middleware/auth.py apps/api/app/config.py apps/api/tests/test_auth.py apps/api/tests/conftest.py
git commit -m "fix(auth): verify JWT signature via Clerk JWKS instead of using unverified claims"
```

---

### Task 2: Add URL Validation & SSRF Protection to Audit Creation

**Files:**
- Modify: `apps/api/app/schemas/audit.py:1-37`
- Test: `apps/api/tests/test_audits.py` (add tests)

**Context:** `AuditCreate.url` is a bare `str` with zero validation. An attacker can submit `http://169.254.169.254/latest/meta-data/` (AWS metadata) or `http://localhost:6379/` to scan internal services. We need URL format validation + private IP blacklist.

- [ ] **Step 1: Write the failing tests**

Add to `apps/api/tests/test_audits.py`:

```python
@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_audit_rejects_private_ip(mock_celery, client: AsyncClient, project: Project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "http://127.0.0.1/admin"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_audit_rejects_non_http_scheme(mock_celery, client: AsyncClient, project: Project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "ftp://evil.com/file"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_audit_rejects_internal_metadata(mock_celery, client: AsyncClient, project: Project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
@patch("app.services.audit_service.celery_app")
async def test_audit_accepts_valid_url(mock_celery, client: AsyncClient, project: Project):
    mock_celery.send_task.return_value = MagicMock(id="task-123")
    response = await client.post(
        f"/api/v1/projects/{project.id}/audits",
        json={"url": "https://example.com/page"},
    )
    assert response.status_code == 201
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd apps/api && python -m pytest tests/test_audits.py::test_audit_rejects_private_ip -v`
Expected: FAIL — currently accepts any URL string.

- [ ] **Step 3: Implement URL validation in the schema**

Replace `apps/api/app/schemas/audit.py`:

```python
import ipaddress
import uuid
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, field_validator

BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "[::1]"}


def _is_private_ip(hostname: str) -> bool:
    """Check if hostname resolves to a private/reserved IP range."""
    try:
        ip = ipaddress.ip_address(hostname)
        return ip.is_private or ip.is_reserved or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


class AuditCreate(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        v = v.strip()
        if len(v) > 2048:
            raise ValueError("URL too long (max 2048 characters)")

        parsed = urlparse(v)

        if parsed.scheme not in ("http", "https"):
            raise ValueError("URL must use http or https scheme")

        if not parsed.netloc:
            raise ValueError("URL must have a valid domain")

        hostname = parsed.hostname or ""
        if hostname in BLOCKED_HOSTS or _is_private_ip(hostname):
            raise ValueError("URLs pointing to private/internal addresses are not allowed")

        # Block AWS/GCP/Azure metadata endpoints
        if hostname in ("169.254.169.254", "metadata.google.internal"):
            raise ValueError("URLs pointing to cloud metadata endpoints are not allowed")

        return v


class AuditResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    url: str
    status: str
    geo_score: Optional[float] = None
    citability_score: Optional[float] = None
    brand_score: Optional[float] = None
    eeat_score: Optional[float] = None
    technical_score: Optional[float] = None
    schema_score: Optional[float] = None
    platform_score: Optional[float] = None
    business_type: Optional[str] = None
    platform_breakdown: Optional[dict] = None
    score_breakdown: Optional[dict] = None
    benchmark_context: Optional[dict] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditDetailResponse(AuditResponse):
    results: Optional[dict] = None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd apps/api && python -m pytest tests/test_audits.py -v`
Expected: All PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/schemas/audit.py apps/api/tests/test_audits.py
git commit -m "fix(security): add URL validation and SSRF protection to audit creation"
```

---

### Task 3: Enable SSL Verification in Page Fetching

**Files:**
- Modify: `packages/geo-core/geo_core/scripts/fetch_page.py:15`
- Test: `packages/geo-core/tests/test_scripts.py` (add test)

**Context:** `fetch_page.py:15` has `ssl=False` which disables TLS certificate verification, allowing MITM attacks.

- [ ] **Step 1: Write the failing test**

Add to `packages/geo-core/tests/test_scripts.py`:

```python
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
import aiohttp

from geo_core.scripts.fetch_page import fetch_page


@pytest.mark.asyncio
async def test_fetch_page_uses_ssl_verification():
    """Ensure fetch_page does NOT disable SSL verification."""
    with patch("geo_core.scripts.fetch_page.aiohttp.ClientSession") as mock_session_cls:
        mock_resp = AsyncMock()
        mock_resp.status = 200
        mock_resp.text = AsyncMock(return_value="<html><head><title>Test</title></head><body>Hello</body></html>")
        mock_resp.headers = {"Content-Type": "text/html"}
        mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
        mock_resp.__aexit__ = AsyncMock(return_value=False)

        mock_session = AsyncMock()
        mock_session.get = MagicMock(return_value=mock_resp)
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session_cls.return_value = mock_session

        await fetch_page("https://example.com")

        # Verify ssl=False was NOT passed
        call_kwargs = mock_session.get.call_args
        assert call_kwargs.kwargs.get("ssl") is not False, "SSL verification must not be disabled"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd packages/geo-core && python -m pytest tests/test_scripts.py::test_fetch_page_uses_ssl_verification -v`
Expected: FAIL — current code passes `ssl=False`.

- [ ] **Step 3: Remove `ssl=False` from fetch_page**

In `packages/geo-core/geo_core/scripts/fetch_page.py`, change line 15 from:

```python
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout), ssl=False) as resp:
```

to:

```python
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd packages/geo-core && python -m pytest tests/test_scripts.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/scripts/fetch_page.py packages/geo-core/tests/test_scripts.py
git commit -m "fix(security): enable SSL verification in page fetching"
```

---

### Task 4: Add WebSocket Authentication

**Files:**
- Modify: `apps/api/app/websockets/audit_progress.py:1-42`
- Test: `apps/api/tests/test_websocket.py` (create)

**Context:** The WebSocket endpoint at `/ws/audits/{audit_id}` accepts connections from anyone without checking authentication or audit ownership. Any user can subscribe to another user's audit progress.

- [ ] **Step 1: Write the failing test**

Create `apps/api/tests/test_websocket.py`:

```python
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from starlette.testclient import TestClient

from app.main import app


@pytest.mark.asyncio
async def test_websocket_rejects_no_token():
    """WebSocket without token query param should be closed."""
    client = TestClient(app)
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/audits/fake-id") as ws:
            ws.receive_text()


@pytest.mark.asyncio
async def test_websocket_rejects_invalid_token():
    """WebSocket with invalid token should be closed."""
    client = TestClient(app)
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/audits/fake-id?token=invalid-jwt") as ws:
            ws.receive_text()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_websocket.py -v`
Expected: FAIL — current code accepts any connection.

- [ ] **Step 3: Add token verification to WebSocket endpoint**

Replace `apps/api/app/websockets/audit_progress.py`:

```python
import json
import logging

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import async_session_factory
from app.middleware.auth import _get_jwks, _find_signing_key
from app.models.audit import Audit

logger = logging.getLogger(__name__)

router = APIRouter()


async def _verify_ws_token(token: str) -> str | None:
    """Verify JWT and return clerk_id, or None on failure."""
    try:
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        if not kid:
            return None
        jwks = await _get_jwks()
        signing_key = _find_signing_key(jwks, kid)
        payload = jwt.decode(token, signing_key, algorithms=["RS256"], options={"verify_aud": False})
        return payload.get("sub")
    except (JWTError, Exception) as e:
        logger.warning(f"WebSocket auth failed: {e}")
        return None


@router.websocket("/ws/audits/{audit_id}")
async def audit_progress_ws(websocket: WebSocket, audit_id: str):
    # Authenticate via query param token
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008, reason="Missing token")
        return

    clerk_id = await _verify_ws_token(token)
    if not clerk_id:
        await websocket.close(code=1008, reason="Invalid token")
        return

    # Verify audit ownership
    async with async_session_factory() as db:
        result = await db.execute(
            select(Audit).where(Audit.id == audit_id)
        )
        audit = result.scalar_one_or_none()
        if not audit:
            await websocket.close(code=1008, reason="Audit not found")
            return

        # Check ownership via user's clerk_id
        from app.models.user import User
        user_result = await db.execute(
            select(User).where(User.id == audit.user_id, User.clerk_id == clerk_id)
        )
        if not user_result.scalar_one_or_none():
            await websocket.close(code=1008, reason="Unauthorized")
            return

    await websocket.accept()

    redis_client = aioredis.from_url(settings.redis_url)
    pubsub = redis_client.pubsub()
    channel = f"audit:{audit_id}"

    try:
        await pubsub.subscribe(channel)

        while True:
            message = await pubsub.get_message(
                ignore_subscribe_messages=True, timeout=1.0
            )
            if message and message["type"] == "message":
                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode("utf-8")
                await websocket.send_text(data)

                parsed = json.loads(data)
                if parsed.get("step") == "complete":
                    break

    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.close()
        await redis_client.close()
```

- [ ] **Step 4: Export `async_session_factory` from database module**

Check `apps/api/app/database.py` and ensure `async_session_factory` is exported. If it only has a `get_db` generator, add:

```python
async_session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
```

- [ ] **Step 5: Update frontend WebSocket hook to pass token**

In `apps/web/hooks/use-audit-progress.ts`, update to pass the Clerk token:

```typescript
"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";

interface ProgressEvent {
  step: string;
  status: string;
}

export function useAuditProgress(auditId: string | null) {
  const { getToken } = useAuth();
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const [isComplete, setIsComplete] = useState(false);

  useEffect(() => {
    if (!auditId) return;

    let ws: WebSocket | null = null;

    async function connect() {
      const token = await getToken();
      if (!token) {
        setIsComplete(true);
        return;
      }

      const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
      const wsUrl = `${apiUrl.replace("http", "ws")}/ws/audits/${auditId}?token=${token}`;
      ws = new WebSocket(wsUrl);

      ws.onmessage = (event) => {
        const data: ProgressEvent = JSON.parse(event.data);
        setEvents((prev) => [...prev, data]);

        if (data.step === "complete") {
          setIsComplete(true);
          ws?.close();
        }
      };

      ws.onerror = () => {
        setIsComplete(true);
      };
    }

    connect();

    return () => {
      if (ws) ws.close();
    };
  }, [auditId, getToken]);

  return { events, isComplete };
}
```

- [ ] **Step 6: Run tests**

Run: `cd apps/api && python -m pytest tests/test_websocket.py -v`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add apps/api/app/websockets/audit_progress.py apps/web/hooks/use-audit-progress.ts apps/api/tests/test_websocket.py apps/api/app/database.py
git commit -m "fix(security): add JWT authentication and ownership check to WebSocket endpoint"
```

---

### Task 5: Add Rate Limiting

**Files:**
- Modify: `apps/api/requirements.txt` (add `slowapi`)
- Modify: `apps/api/app/main.py:1-44`
- Modify: `apps/api/app/routers/audits.py:1-29`
- Modify: `apps/api/app/routers/projects.py:62-74` (create audit endpoint)
- Modify: `apps/api/app/routers/billing.py:24-31`
- Test: `apps/api/tests/test_rate_limit.py` (create)

**Context:** No rate limiting anywhere. The API is fully open to abuse — flooding, brute force, and free-tier abuse beyond the application-level audit limits.

- [ ] **Step 1: Add slowapi dependency**

Add to `apps/api/requirements.txt`:

```
slowapi==0.1.9
```

Run: `cd apps/api && pip install slowapi==0.1.9`

- [ ] **Step 2: Write the failing test**

Create `apps/api/tests/test_rate_limit.py`:

```python
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_rate_limit_on_usage_endpoint(client: AsyncClient):
    """Hammering the usage endpoint should eventually return 429."""
    responses = []
    for _ in range(65):
        resp = await client.get("/api/v1/billing/usage")
        responses.append(resp.status_code)

    assert 429 in responses, "Rate limiting should kick in after 60 requests/minute"
```

- [ ] **Step 3: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_rate_limit.py -v`
Expected: FAIL — no 429 responses.

- [ ] **Step 4: Configure rate limiter in main.py**

Replace `apps/api/app/main.py`:

```python
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("GEO-SEO Platform API starting")
    yield
    logger.info("GEO-SEO Platform API shutting down")


app = FastAPI(
    title="GEO-SEO Platform API",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Please slow down."},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/v1/health")
async def health():
    return {"status": "ok"}


from app.routers import projects, audits, auth, billing
from app.websockets import audit_progress

app.include_router(projects.router)
app.include_router(audits.router)
app.include_router(auth.router)
app.include_router(billing.router)
app.include_router(audit_progress.router)
```

- [ ] **Step 5: Add stricter rate limits to audit creation**

In `apps/api/app/routers/projects.py`, add rate limiting to the create audit endpoint (line 62-74):

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@router.post(
    "/{project_id}/audits",
    response_model=AuditResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
async def create_audit(
    request: Request,
    project_id: uuid.UUID,
    data: AuditCreate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    return await audit_service.create_audit(db, user, project, data)
```

Add `from fastapi import Request` to the imports if not present.

- [ ] **Step 6: Run tests**

Run: `cd apps/api && python -m pytest tests/test_rate_limit.py -v`
Expected: PASS.

- [ ] **Step 7: Run all tests to verify no regressions**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All PASS.

- [ ] **Step 8: Commit**

```bash
git add apps/api/requirements.txt apps/api/app/main.py apps/api/app/routers/projects.py apps/api/tests/test_rate_limit.py
git commit -m "feat(security): add rate limiting with slowapi and global exception handler"
```

---

### Task 6: Add Structured Logging

**Files:**
- Modify: `packages/geo-core/geo_core/scripts/brand_checker.py:1-62`
- Modify: `packages/geo-core/geo_core/engine.py:28-29`
- Modify: `workers/audit-worker/tasks/audit_task.py:1-112`

**Context:** The entire backend has zero logging. `brand_checker.py` has 4 silent `except Exception: pass` blocks. The worker has no logging. This makes production debugging impossible.

- [ ] **Step 1: Add logging to brand_checker.py**

Replace `packages/geo-core/geo_core/scripts/brand_checker.py`:

```python
import logging

import aiohttp

logger = logging.getLogger(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}


def _extract_brand(url: str) -> str:
    """Extract brand name from domain (e.g. acme.com -> acme)."""
    domain = url.replace("https://", "").replace("http://", "").split("/")[0]
    brand = domain.split(".")[0]
    return brand.lower()


async def check_brand(url: str, timeout: int = 10) -> dict:
    """Check brand presence across Wikipedia, Reddit, YouTube, and llms.txt."""
    brand = _extract_brand(url)
    base_url = f"https://{url.replace('https://', '').replace('http://', '').split('/')[0]}"

    results = {
        "wikipedia_found": False,
        "reddit_mentions": 0,
        "youtube_channel": False,
        "llms_txt": {"found": False, "content": None},
    }

    async with aiohttp.ClientSession(headers=HEADERS) as session:
        try:
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={brand}&format=json&srlimit=1"
            async with session.get(wiki_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["wikipedia_found"] = len(data.get("query", {}).get("search", [])) > 0
        except aiohttp.ClientError as e:
            logger.warning(f"Wikipedia check failed for '{brand}': {e}")
        except Exception as e:
            logger.error(f"Unexpected error in Wikipedia check for '{brand}': {e}")

        try:
            reddit_url = f"https://www.reddit.com/search.json?q={brand}&limit=10"
            async with session.get(reddit_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["reddit_mentions"] = len(data.get("data", {}).get("children", []))
        except aiohttp.ClientError as e:
            logger.warning(f"Reddit check failed for '{brand}': {e}")
        except Exception as e:
            logger.error(f"Unexpected error in Reddit check for '{brand}': {e}")

        try:
            yt_url = f"https://www.youtube.com/@{brand}"
            async with session.get(yt_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                results["youtube_channel"] = resp.status == 200
        except aiohttp.ClientError as e:
            logger.warning(f"YouTube check failed for '{brand}': {e}")
        except Exception as e:
            logger.error(f"Unexpected error in YouTube check for '{brand}': {e}")

        try:
            llms_url = f"{base_url}/llms.txt"
            async with session.get(llms_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    content = await resp.text()
                    results["llms_txt"] = {"found": True, "content": content[:2000]}
        except aiohttp.ClientError as e:
            logger.warning(f"llms.txt check failed for '{base_url}': {e}")
        except Exception as e:
            logger.error(f"Unexpected error in llms.txt check for '{base_url}': {e}")

    return results
```

- [ ] **Step 2: Add logging to engine.py**

In `packages/geo-core/geo_core/engine.py`, add at the top after existing imports:

```python
import logging

logger = logging.getLogger(__name__)
```

Replace the `fetch_robots_txt` function's except block (line 28-29) from:

```python
    except Exception:
        pass
```

to:

```python
    except aiohttp.ClientError as e:
        logger.warning(f"Failed to fetch robots.txt for {url}: {e}")
    except Exception as e:
        logger.error(f"Unexpected error fetching robots.txt for {url}: {e}")
```

- [ ] **Step 3: Add logging to audit_task.py**

In `workers/audit-worker/tasks/audit_task.py`, add after imports:

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)
```

Add log statements at key points in the `run_audit` function:

After line 28 (`def run_audit(...)`), add:
```python
    logger.info(f"Starting audit {audit_id} for URL: {url}")
```

After line 37 (`conn.commit()`), add:
```python
    logger.info(f"Audit {audit_id} marked as running")
```

After line 99 (`publish_progress(audit_id, "complete", "completed")`), add:
```python
    logger.info(f"Audit {audit_id} completed with score: {result.geo_score}")
```

In the except block (line 102), change to:
```python
    except Exception as exc:
        logger.error(f"Audit {audit_id} failed: {exc}", exc_info=True)
```

- [ ] **Step 4: Commit**

```bash
git add packages/geo-core/geo_core/scripts/brand_checker.py packages/geo-core/geo_core/engine.py workers/audit-worker/tasks/audit_task.py
git commit -m "feat(observability): add structured logging to brand checker, engine, and audit worker"
```

---

### Task 7: Add TypeScript Interfaces for API Responses

**Files:**
- Create: `apps/web/lib/types.ts`
- Modify: `apps/web/lib/api-client.ts:1-97`

**Context:** All API client methods return `any`. There are zero shared TypeScript interfaces. This eliminates type safety across the entire frontend.

- [ ] **Step 1: Create shared types file**

Create `apps/web/lib/types.ts`:

```typescript
export interface Project {
  id: string;
  name: string;
  domain: string;
  created_at: string;
  updated_at: string;
}

export interface Audit {
  id: string;
  project_id: string;
  url: string;
  status: "pending" | "running" | "completed" | "failed";
  geo_score: number | null;
  citability_score: number | null;
  brand_score: number | null;
  eeat_score: number | null;
  technical_score: number | null;
  schema_score: number | null;
  platform_score: number | null;
  business_type: string | null;
  platform_breakdown: Record<string, number> | null;
  score_breakdown: Record<string, Record<string, unknown>> | null;
  benchmark_context: Record<string, unknown> | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface AuditDetail extends Audit {
  results: Record<string, unknown> | null;
}

export interface Usage {
  plan: string;
  audits_used: number;
  audits_limit: number | null;
  can_run_audit: boolean;
}

export interface CheckoutResponse {
  checkout_url: string;
}
```

- [ ] **Step 2: Update api-client.ts to use typed returns**

Replace `apps/web/lib/api-client.ts`:

```typescript
import type { Project, Audit, AuditDetail, Usage, CheckoutResponse } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface FetchOptions extends RequestInit {
  token?: string;
}

class ApiClient {
  private baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl;
  }

  async fetch<T>(path: string, options: FetchOptions = {}): Promise<T> {
    const { token, ...fetchOptions } = options;

    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(options.headers as Record<string, string>),
    };

    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      ...fetchOptions,
      headers,
    });

    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Request failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }

    if (response.status === 204) return undefined as T;
    return response.json();
  }

  // Projects
  async getProjects(token: string) {
    return this.fetch<Project[]>("/api/v1/projects", { token });
  }

  async createProject(token: string, data: { name: string; domain: string }) {
    return this.fetch<Project>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(data),
      token,
    });
  }

  async getProject(token: string, id: string) {
    return this.fetch<Project>(`/api/v1/projects/${id}`, { token });
  }

  async deleteProject(token: string, id: string) {
    return this.fetch<void>(`/api/v1/projects/${id}`, { method: "DELETE", token });
  }

  // Audits
  async createAudit(token: string, projectId: string, url: string) {
    return this.fetch<Audit>(`/api/v1/projects/${projectId}/audits`, {
      method: "POST",
      body: JSON.stringify({ url }),
      token,
    });
  }

  async getProjectAudits(token: string, projectId: string) {
    return this.fetch<Audit[]>(`/api/v1/projects/${projectId}/audits`, { token });
  }

  async getAudit(token: string, projectId: string, auditId: string) {
    return this.fetch<AuditDetail>(`/api/v1/projects/${projectId}/audits/${auditId}`, { token });
  }

  async getRecentAudits(token: string) {
    return this.fetch<Audit[]>("/api/v1/audits/recent", { token });
  }

  // Billing
  async getUsage(token: string) {
    return this.fetch<Usage>("/api/v1/billing/usage", { token });
  }

  async createCheckout(token: string, plan: string) {
    return this.fetch<CheckoutResponse>("/api/v1/billing/checkout-session", {
      method: "POST",
      body: JSON.stringify({ plan }),
      token,
    });
  }
}

export const api = new ApiClient(API_URL);
```

- [ ] **Step 3: Update use-usage.ts to use shared type**

Replace `apps/web/hooks/use-usage.ts`:

```typescript
"use client";

import { useAuth } from "@clerk/nextjs";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import type { Usage } from "@/lib/types";

export function useUsage() {
  const { getToken } = useAuth();
  const [usage, setUsage] = useState<Usage | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const fetchUsage = useCallback(async () => {
    setIsLoading(true);
    try {
      const token = await getToken();
      if (token) {
        const data = await api.getUsage(token);
        setUsage(data);
      }
    } catch (e) {
      console.error("Failed to fetch usage:", e);
    } finally {
      setIsLoading(false);
    }
  }, [getToken]);

  useEffect(() => {
    fetchUsage();
  }, [fetchUsage]);

  return { usage, isLoading, refetch: fetchUsage };
}
```

- [ ] **Step 4: Verify TypeScript compiles**

Run: `cd apps/web && npx tsc --noEmit`
Expected: No type errors (or only pre-existing ones unrelated to our changes).

- [ ] **Step 5: Commit**

```bash
git add apps/web/lib/types.ts apps/web/lib/api-client.ts apps/web/hooks/use-usage.ts
git commit -m "feat(frontend): add TypeScript interfaces for API responses, fix use-usage refetch"
```

---

### Task 8: Move Stripe Price IDs to Environment Variables

**Files:**
- Modify: `apps/api/app/config.py:4-18`
- Modify: `apps/api/app/services/billing_service.py:12-17`
- Modify: `apps/api/app/schemas/billing.py:12-13`

**Context:** Stripe price IDs are hardcoded as placeholder strings (`"price_starter_monthly"`) in `billing_service.py:13-17`. These won't work in production. The `CheckoutSessionRequest.plan` field is an unvalidated `str`.

- [ ] **Step 1: Add Stripe price ID settings to config**

In `apps/api/app/config.py`, add to the `Settings` class:

```python
    stripe_price_starter: str = ""
    stripe_price_pro: str = ""
    stripe_price_agency: str = ""
    app_url: str = "http://localhost:3000"  # For Stripe redirect URLs
```

- [ ] **Step 2: Add plan enum validation to billing schema**

Replace `apps/api/app/schemas/billing.py`:

```python
from typing import Literal, Optional

from pydantic import BaseModel


class UsageResponse(BaseModel):
    plan: str
    audits_used: int
    audits_limit: Optional[int]
    can_run_audit: bool


class CheckoutSessionRequest(BaseModel):
    plan: Literal["starter", "pro", "agency"]


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
```

- [ ] **Step 3: Update billing_service.py to use config**

In `apps/api/app/services/billing_service.py`, replace lines 12-17:

```python
STRIPE_PRICE_IDS = {
    "starter": "price_starter_monthly",  # Replace with real Stripe price IDs
    "pro": "price_pro_monthly",
    "agency": "price_agency_monthly",
}
```

with:

```python
def _get_stripe_price_ids() -> dict[str, str]:
    return {
        "starter": settings.stripe_price_starter,
        "pro": settings.stripe_price_pro,
        "agency": settings.stripe_price_agency,
    }
```

Then update `create_checkout_session` to use `_get_stripe_price_ids()` instead of `STRIPE_PRICE_IDS`:

```python
async def create_checkout_session(db: AsyncSession, user: User, plan: str) -> str:
    price_ids = _get_stripe_price_ids()
    if plan not in price_ids or not price_ids[plan]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid plan: {plan}. Choose from: starter, pro, agency",
        )
    ...
    session = stripe.checkout.Session.create(
        customer=user.stripe_customer_id,
        line_items=[{"price": price_ids[plan], "quantity": 1}],
        mode="subscription",
        success_url=f"{settings.app_url}/settings/billing?success=true",
        cancel_url=f"{settings.app_url}/settings/billing?canceled=true",
    )
```

Also update `_price_id_to_plan` to use the dynamic map:

```python
def _price_id_to_plan(price_id: str) -> str:
    for plan, pid in _get_stripe_price_ids().items():
        if pid == price_id:
            return plan
    return "free"
```

And update `create_portal_session` to use `settings.app_url`:

```python
async def create_portal_session(user: User) -> str:
    ...
    session = stripe.billing_portal.Session.create(
        customer=user.stripe_customer_id,
        return_url=f"{settings.app_url}/settings/billing",
    )
```

- [ ] **Step 4: Run billing tests**

Run: `cd apps/api && python -m pytest tests/test_billing.py -v`
Expected: All PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/config.py apps/api/app/services/billing_service.py apps/api/app/schemas/billing.py
git commit -m "fix(billing): move Stripe price IDs to env vars, validate plan as Literal enum"
```

---

### Task 9: Add Pagination to List Endpoints

**Files:**
- Modify: `apps/api/app/routers/projects.py:25-30` (list projects)
- Modify: `apps/api/app/routers/projects.py:51-59` (list audits)
- Modify: `apps/api/app/services/audit_service.py:49-57`
- Modify: `apps/api/app/services/project_service.py` (list_projects function)
- Test: `apps/api/tests/test_projects.py` (add pagination tests)

**Context:** `list_projects` and `list_project_audits` return all records without pagination. A user with hundreds of audits gets everything dumped at once.

- [ ] **Step 1: Write the failing test**

Add to `apps/api/tests/test_projects.py`:

```python
@pytest.mark.asyncio
async def test_list_projects_pagination(client: AsyncClient, db_session, test_user):
    from app.models.project import Project
    for i in range(5):
        p = Project(user_id=test_user.id, name=f"Site {i}", domain=f"site{i}.com")
        db_session.add(p)
    await db_session.commit()

    # Get first page
    response = await client.get("/api/v1/projects?limit=2")
    assert response.status_code == 200
    assert len(response.json()) == 2

    # Get second page
    response = await client.get("/api/v1/projects?limit=2&offset=2")
    assert response.status_code == 200
    assert len(response.json()) == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_projects.py::test_list_projects_pagination -v`
Expected: FAIL — endpoint doesn't accept limit/offset params.

- [ ] **Step 3: Add pagination to list_projects endpoint**

In `apps/api/app/routers/projects.py`, update the list endpoint:

```python
from fastapi import APIRouter, Depends, Query, status

@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    return await project_service.list_projects(db, user, limit=limit, offset=offset)
```

Update the corresponding service function in `apps/api/app/services/project_service.py` to accept and use `limit` and `offset`:

```python
async def list_projects(db: AsyncSession, user: User, limit: int = 50, offset: int = 0) -> list[Project]:
    result = await db.execute(
        select(Project)
        .where(Project.user_id == user.id)
        .order_by(Project.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())
```

- [ ] **Step 4: Add pagination to list_project_audits**

In `apps/api/app/routers/projects.py`:

```python
@router.get("/{project_id}/audits", response_model=list[AuditResponse])
async def list_project_audits(
    project_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    await project_service.get_project(db, user, str(project_id))
    return await audit_service.list_project_audits(db, user, str(project_id), limit=limit, offset=offset)
```

Update `apps/api/app/services/audit_service.py`:

```python
async def list_project_audits(
    db: AsyncSession, user: User, project_id: str, limit: int = 50, offset: int = 0
) -> list[Audit]:
    result = await db.execute(
        select(Audit)
        .where(Audit.project_id == project_id, Audit.user_id == user.id)
        .order_by(Audit.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())
```

- [ ] **Step 5: Run tests**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All PASS.

- [ ] **Step 6: Commit**

```bash
git add apps/api/app/routers/projects.py apps/api/app/services/audit_service.py apps/api/app/services/project_service.py apps/api/tests/test_projects.py
git commit -m "feat(api): add pagination (limit/offset) to project and audit list endpoints"
```

---

### Task 10: Fix Middleware — Protect Settings Route

**Files:**
- Modify: `apps/web/middleware.ts`

**Context:** The middleware marks `/dashboard/settings(.*)` as a public route, which means unauthenticated users can access settings pages including billing. This is likely a bug.

- [ ] **Step 1: Read current middleware**

Read `apps/web/middleware.ts` and identify the public routes array.

- [ ] **Step 2: Remove settings from public routes**

Remove `"/dashboard/settings(.*)"` from the public routes list. The line should be deleted entirely.

The public routes should only include:
```typescript
const isPublicRoute = createRouteMatcher([
  "/",
  "/pricing",
  "/(auth)/(.*)",
  "/api/(.*)",
]);
```

- [ ] **Step 3: Verify the app builds**

Run: `cd apps/web && npx next build`
Expected: Build succeeds without errors.

- [ ] **Step 4: Commit**

```bash
git add apps/web/middleware.ts
git commit -m "fix(auth): remove settings from public routes — require authentication"
```

---

### Task 11: Deduplicate Frontend Constants

**Files:**
- Modify: `apps/web/lib/constants.ts` (add shared constants)
- Modify: `apps/web/components/dashboard/recent-audits.tsx` (use shared constants)
- Modify: `apps/web/app/dashboard/projects/[id]/page.tsx` (use shared constants)
- Modify: `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx` (use shared constants)

**Context:** Status badge variants and platform labels are duplicated across 2-3 files. Changes to one require manual updates to others.

- [ ] **Step 1: Add shared constants to constants.ts**

Add to `apps/web/lib/constants.ts`:

```typescript
export const AUDIT_STATUS_VARIANTS: Record<string, { label: string; className: string }> = {
  completed: { label: "Completed", className: "bg-teal-500/10 text-teal-400 border-teal-500/20" },
  running: { label: "Running", className: "bg-blue-500/10 text-blue-400 border-blue-500/20" },
  pending: { label: "Pending", className: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20" },
  failed: { label: "Failed", className: "bg-red-500/10 text-red-400 border-red-500/20" },
};

export const SEVERITY_ORDER: Record<string, number> = {
  CRITICAL: 0,
  HIGH: 1,
  MEDIUM: 2,
  LOW: 3,
};

export const PLATFORM_LABELS: Record<string, string> = {
  chatgpt: "ChatGPT",
  perplexity: "Perplexity",
  google_aio: "Google AIO",
  gemini: "Gemini",
  bing_copilot: "Bing Copilot",
};
```

- [ ] **Step 2: Update recent-audits.tsx to import from constants**

Replace the inline status variants in `apps/web/components/dashboard/recent-audits.tsx` with:

```typescript
import { AUDIT_STATUS_VARIANTS } from "@/lib/constants";
```

Remove the local `statusVariants` object and use `AUDIT_STATUS_VARIANTS` instead.

- [ ] **Step 3: Update project detail page similarly**

In `apps/web/app/dashboard/projects/[id]/page.tsx`, replace inline status variants with the import.

- [ ] **Step 4: Update audit results page similarly**

In `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx`, replace inline `severityOrder` and `platformLabels` with imports.

- [ ] **Step 5: Verify TypeScript compiles**

Run: `cd apps/web && npx tsc --noEmit`
Expected: No new errors.

- [ ] **Step 6: Commit**

```bash
git add apps/web/lib/constants.ts apps/web/components/dashboard/recent-audits.tsx apps/web/app/dashboard/projects/
git commit -m "refactor(frontend): deduplicate status variants, severity order, and platform labels into constants"
```
