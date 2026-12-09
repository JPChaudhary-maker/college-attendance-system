"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.database import test_db_connection
from app.routers import admin, auth, db_console, professor, reports

logger = logging.getLogger(__name__)
settings = get_settings()

DEV_CORS_REGEX = (
    r"^https?://("
    r"localhost|127\.0\.0\.1|\[::1\]|"
    r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3}|"
    r"172\.(?:1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
    r"):(4173|5173)$"
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Validate startup environment and existing database connectivity without altering schema."""
    if settings.is_production and (
        not settings.JWT_SECRET_KEY
        or settings.JWT_SECRET_KEY == "CHANGE_ME_IN_BACKEND_ENV"
        or len(settings.JWT_SECRET_KEY) < 24
    ):
        raise RuntimeError(
            "Production startup blocked: JWT_SECRET_KEY must be a strong random secret (>= 24 chars)."
        )

    try:
        info = test_db_connection()
        logger.info(
            "Startup OK (%s): connected to MySQL database '%s' (%s), %d CORS origin(s).",
            settings.ENVIRONMENT,
            info["database"],
            info["version"],
            len(settings.cors_origins_list),
        )
    except RuntimeError as exc:
        logger.warning("Database connectivity warning at startup: %s", exc)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "REST API for the College Student Attendance Management System "
        "(manual lecture-wise attendance, RBAC, audit tracking, and reporting)."
    ),
    docs_url="/docs" if settings.ENABLE_DOCS else None,
    redoc_url="/redoc" if settings.ENABLE_DOCS else None,
    lifespan=lifespan,
)

cors_regex = (
    settings.CORS_ORIGIN_REGEX.strip()
    if settings.CORS_ORIGIN_REGEX.strip()
    else (None if settings.is_production else DEV_CORS_REGEX)
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=cors_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    """Return consistent validation JSON without exposing internal server paths."""
    errors = [
        {
            "field": ".".join(str(loc) for loc in err.get("loc", []) if loc != "body"),
            "msg": err.get("msg", "Invalid input"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": errors or "Invalid request payload."},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Log full exception server-side and return safe JSON to public clients."""
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected internal server error occurred."},
    )


app.include_router(auth.router)
app.include_router(professor.router)
app.include_router(admin.router)
app.include_router(reports.router)
app.include_router(db_console.router)


@app.get("/api/health", tags=["Health"], summary="Check API and MySQL connectivity")
def health_check() -> dict[str, str]:
    """Verify live MySQL connection."""
    try:
        return test_db_connection()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
