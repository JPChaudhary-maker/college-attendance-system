"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, unquote, urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration for database, JWT auth, and CORS."""

    APP_NAME: str = "College Student Attendance Management System API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"  # "development" | "production"
    ENABLE_DOCS: bool = True

    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "college_attendance_db"
    DATABASE_URL: str = ""

    # Managed MySQL TLS settings (e.g., REQUIRED / VERIFY_CA / VERIFY_IDENTITY)
    DB_SSL_MODE: str = ""
    DB_SSL_CA: str = ""
    DB_SSL_CA_PEM: str = ""

    JWT_SECRET_KEY: str = "CHANGE_ME_IN_BACKEND_ENV"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Set CORS_ORIGINS (comma-separated) and/or FRONTEND_URL in production (e.g. https://attenddb.vercel.app)
    FRONTEND_URL: str = ""
    CORS_ORIGINS: str = ""
    CORS_ORIGIN_REGEX: str = ""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def cors_origins_list(self) -> list[str]:
        """Return configured CORS origins without leaking localhost defaults into production."""
        origins: list[str] = []
        raw_sources = [self.CORS_ORIGINS, self.FRONTEND_URL]
        for source in raw_sources:
            for item in source.split(","):
                cleaned = item.strip().rstrip("/")
                if cleaned and cleaned not in origins:
                    origins.append(cleaned)

        if not origins and not self.is_production:
            origins = [
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:4173",
                "http://127.0.0.1:4173",
            ]
        return origins

    @property
    def effective_ssl_mode(self) -> str:
        """Resolve SSL mode from explicit DB_SSL_MODE or DATABASE_URL query string."""
        if self.DB_SSL_MODE.strip():
            return self.DB_SSL_MODE.strip().upper()
        if self.DATABASE_URL.strip():
            parsed = urlparse(self.DATABASE_URL.strip())
            qs = parse_qs(parsed.query)
            raw_mode = (qs.get("ssl-mode") or qs.get("ssl_mode") or [""])[0]
            if raw_mode:
                return raw_mode.strip().upper()
        return ""

    @property
    def resolved_db_target(self) -> tuple[str, int, str, str, str]:
        """Return (host, port, username, password, database) supporting DATABASE_URL or DB_* fields."""
        if self.DATABASE_URL.strip():
            parsed = urlparse(self.DATABASE_URL.strip())
            return (
                (parsed.hostname or self.DB_HOST).strip(),
                int(parsed.port or 3306),
                unquote(parsed.username or self.DB_USER).strip(),
                unquote(parsed.password or self.DB_PASSWORD).strip(),
                (parsed.path.lstrip("/") or self.DB_NAME).strip(),
            )
        return (
            self.DB_HOST.strip(),
            int(self.DB_PORT),
            self.DB_USER.strip(),
            self.DB_PASSWORD.strip(),
            self.DB_NAME.strip(),
        )

    @property
    def sqlalchemy_database_url(self) -> URL:
        """Build a safe SQLAlchemy URL for MySQL 8+ via mysql-connector-python."""
        host, port, username, password, database = self.resolved_db_target
        return URL.create(
            drivername="mysql+mysqlconnector",
            username=username,
            password=password,
            host=host,
            port=port,
            database=database,
            query={"charset": "utf8mb4"},
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
