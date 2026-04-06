import json
import logging

import redis.asyncio as aioredis
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.config import settings
from app.database import async_session
from app.middleware.auth import _decode_token, _fetch_jwks
from app.models.audit import Audit
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws/audits/{audit_id}")
async def audit_progress_ws(websocket: WebSocket, audit_id: str):
    # --- Authentication & ownership check before accepting ---
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008)
        return

    try:
        jwks = await _fetch_jwks()
        payload = _decode_token(token, jwks)
    except HTTPException:
        await websocket.close(code=1008)
        return

    clerk_id = payload.get("sub")
    if not clerk_id:
        await websocket.close(code=1008)
        return

    # Verify the user owns this audit
    async with async_session() as db:
        result = await db.execute(
            select(Audit)
            .join(User, Audit.user_id == User.id)
            .where(User.clerk_id == clerk_id, Audit.id == audit_id)
        )
        audit = result.scalar_one_or_none()

    if not audit:
        await websocket.close(code=1008)
        return

    # --- Auth passed, accept the connection ---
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

                # Check if audit is complete
                parsed = json.loads(data)
                if parsed.get("step") == "complete":
                    break

    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.close()
        await redis_client.close()
