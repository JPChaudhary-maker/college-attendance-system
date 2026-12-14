"""SQLAlchemy engine, session factory, TLS config, and connection health check."""

from collections.abc import Generator
import logging
import os
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _materialize_ssl_ca_path(settings_obj: Settings, ssl_mode: str = "") -> str:
    """Resolve an explicit CA file/PEM or fall back to system CA only when verifying certs."""
    if settings_obj.DB_SSL_CA.strip():
        return settings_obj.DB_SSL_CA.strip()

    pem_content = settings_obj.DB_SSL_CA_PEM.strip()
    if pem_content:
        normalized = pem_content.replace("\\n", "\n")
        ca_path = Path("/tmp/attenddb-mysql-ca.pem")
        ca_path.write_text(normalized, encoding="utf-8")
        try:
            os.chmod(ca_path, 0o600)
        except OSError:
            pass
        return str(ca_path)

    if ssl_mode in {"VERIFY_CA", "VERIFY_IDENTITY"}:
        system_ca = Path("/etc/ssl/certs/ca-certificates.crt")
        if system_ca.exists():
            return str(system_ca)
    return ""


def _build_connect_args(settings_obj: Settings) -> dict[str, Any]:
    """Build mysql-connector-python TLS connection arguments for hosted MySQL."""
    connect_args: dict[str, Any] = {}
    ssl_mode = settings_obj.effective_ssl_mode
    ca_path = _materialize_ssl_ca_path(settings_obj, ssl_mode=ssl_mode)

    if ssl_mode == "DISABLED":
        connect_args["ssl_disabled"] = True
        return connect_args

    if (
        ssl_mode in {"PREFERRED", "REQUIRED", "VERIFY_CA", "VERIFY_IDENTITY"}
        or settings_obj.DB_SSL_CA_PEM.strip()
        or settings_obj.DB_SSL_CA.strip()
    ):
        connect_args["ssl_disabled"] = False
        connect_args["use_pure"] = True
        if ca_path:
            connect_args["ssl_ca"] = ca_path
        if ssl_mode in {"VERIFY_CA", "VERIFY_IDENTITY"}:
            connect_args["ssl_verify_cert"] = True
        if ssl_mode == "VERIFY_IDENTITY":
            connect_args["ssl_verify_identity"] = True
    return connect_args


engine = create_engine(
    settings.sqlalchemy_database_url,
    connect_args=_build_connect_args(settings),
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=10,
    max_overflow=20,
    echo=False,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


class Base(DeclarativeBase):
    """Base declarative class mapped to existing MySQL tables (never auto-created)."""


def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session per request and always close it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_db_connection() -> dict[str, str]:
    """Verify connectivity to the configured MySQL database without exposing credentials."""
    host, port, _username, _password, db_name = settings.resolved_db_target
    try:
        with engine.connect() as connection:
            result = (
                connection.execute(
                    text("SELECT DATABASE() AS db_name, VERSION() AS db_version")
                )
                .mappings()
                .one()
            )
            return {
                "status": "connected",
                "database": str(result["db_name"]),
                "version": str(result["db_version"]),
            }
    except SQLAlchemyError as exc:
        orig = getattr(exc, "orig", exc)
        err_no = getattr(orig, "errno", None)
        err_msg = getattr(orig, "msg", None) or type(orig).__name__
        logger.error(
            "Database connection check failed (%s, target=%s:%s/%s, errno=%s): %s",
            exc.__class__.__name__,
            host,
            port,
            db_name,
            err_no,
            err_msg,
        )
        raise RuntimeError(
            f"Unable to connect to MySQL database '{db_name}' at {host}:{port} (errno={err_no})."
        ) from exc
