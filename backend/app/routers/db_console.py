"""Admin-only Database Console API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.db_console import (
    DatabaseConsoleOverview,
    ExecutePredefinedQueryRequest,
    ExecutePredefinedQueryResponse,
    IntegrityChecksResponse,
    PredefinedQueryMeta,
)
from app.services import db_console_service

router = APIRouter(prefix="/api/db-console", tags=["Database Console"])


@router.get("/overview", response_model=DatabaseConsoleOverview)
def get_overview(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db_console_service.get_database_overview(db)


@router.get("/integrity-checks", response_model=IntegrityChecksResponse)
def get_integrity_checks(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db_console_service.run_integrity_checks(db)


@router.get("/queries", response_model=list[PredefinedQueryMeta])
def list_queries(_admin: User = Depends(require_admin)):
    return db_console_service.list_predefined_queries()


@router.post("/queries/execute", response_model=ExecutePredefinedQueryResponse)
def execute_query(
    payload: ExecutePredefinedQueryRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return db_console_service.execute_predefined_query(db, payload.query_key, admin.full_name)
