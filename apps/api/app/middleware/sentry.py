"""Sentry SDK initialization for the FastAPI app.

Call `init_sentry()` once at process startup before creating the FastAPI
instance. When `SENTRY_DSN` is empty the function is a no-op, so local and
test environments don't accidentally send events.
"""
import logging

from app.config import settings

logger = logging.getLogger(__name__)


def init_sentry() -> bool:
    """Initialize Sentry if a DSN is configured. Returns True if enabled.

    Safe to call multiple times — the sentry_sdk guards re-init internally.
    """
    if not settings.sentry_dsn:
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
        from sentry_sdk.integrations.starlette import StarletteIntegration
    except ImportError:
        logger.warning(
            "SENTRY_DSN is set but sentry-sdk is not installed. "
            "Run: pip install 'sentry-sdk[fastapi]'"
        )
        return False

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        # Don't send PII — we handle user IDs via Clerk and log them ourselves
        # when useful. Stripe webhook bodies contain card metadata we don't
        # want forwarded to a third party.
        send_default_pii=False,
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
            SqlalchemyIntegration(),
        ],
    )
    logger.info("Sentry initialized (env=%s)", settings.sentry_environment)
    return True
