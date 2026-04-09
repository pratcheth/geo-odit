import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.middleware.sentry import init_sentry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# Sentry must init before FastAPI is constructed so the integrations can hook
# into Starlette's middleware stack at app creation time.
init_sentry()

limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("GEO-SEO Platform API starting up")
    yield
    logger.info("GEO-SEO Platform API shutting down")


app = FastAPI(
    title="GEO-SEO Platform API",
    version="0.1.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    body = await request.body()
    logger.warning(
        "422 validation failed: %s %s | errors=%s | body=%s",
        request.method, request.url.path, exc.errors(), body.decode("utf-8", errors="replace")[:500],
    )
    return JSONResponse(status_code=422, content={"detail": exc.errors()})


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception: %s", exc, exc_info=True)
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


from app.routers import (
    projects,
    audits,
    auth,
    billing,
    branding,
    reports,
    site_audits,
    brand_tracking,
)
from app.websockets import audit_progress

app.include_router(projects.router)
app.include_router(audits.router)
app.include_router(auth.router)
app.include_router(billing.router)
app.include_router(audit_progress.router)
app.include_router(branding.router)
app.include_router(reports.router)
app.include_router(site_audits.projects_router)
app.include_router(site_audits.site_audits_router)
app.include_router(brand_tracking.projects_router)
app.include_router(brand_tracking.trackers_router)
