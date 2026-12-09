"""Shared service utilities for pagination, stored procedures, and transaction error handling."""

import math
from typing import Any, Callable, TypeVar

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Query, Session

T = TypeVar("T")


def paginate_query(query: Query, page: int, page_size: int) -> tuple[list, int, int]:
    """Return (items, total_count, total_pages) for a SQLAlchemy query."""
    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()
    return items, total, total_pages


def call_stored_procedure(
    db: Session,
    proc_name: str,
    args: tuple[Any, ...] = (),
) -> list[dict[str, Any]]:
    """
    Execute a MySQL stored procedure on the session's active DBAPI connection
    via cursor.callproc() so all result sets are cleanly consumed.
    """
    raw_conn = db.connection().connection
    cursor = raw_conn.cursor(dictionary=True)
    try:
        cursor.callproc(proc_name, list(args))
        rows: list[dict[str, Any]] = []
        result_sets = (
            cursor.stored_results
            if not callable(getattr(cursor, "stored_results", None))
            else cursor.stored_results()
        )
        for idx, result_set in enumerate(result_sets):
            fetched = result_set.fetchall()
            if idx == 0:
                rows = [dict(row) for row in fetched]
        return rows
    finally:
        cursor.close()


def _raise_for_db_error(db: Session, exc: Exception, conflict_message: str) -> None:
    """Roll back session and translate SQLAlchemy/MySQL exceptions into HTTP responses."""
    db.rollback()
    if isinstance(exc, IntegrityError):
        err_msg = str(getattr(exc, "orig", exc))
        lower_msg = err_msg.lower()
        if "cannot delete or update a parent row" in lower_msg or "foreign key constraint fails" in lower_msg:
            if "delete" in lower_msg:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot delete record because dependent records exist (MySQL ON DELETE RESTRICT). Deactivate it instead.",
                ) from exc
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Referenced foreign key record does not exist.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_message,
        ) from exc

    err_msg = str(getattr(exc, "orig", exc))
    # Surface custom MySQL SIGNAL SQLSTATE '45000' validation messages cleanly
    if "1644" in err_msg or "45000" in err_msg:
        clean_msg = err_msg.split(":")[-1].strip()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=clean_msg,
        ) from exc
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="A database error occurred while saving data.",
    ) from exc


def commit_session(db: Session, conflict_message: str = "Record conflicts with existing data.") -> None:
    """Commit the current transaction, translating DB constraint errors into clean HTTP exceptions."""
    try:
        db.commit()
    except SQLAlchemyError as exc:
        _raise_for_db_error(db, exc, conflict_message)


def run_and_commit(
    db: Session,
    action: Callable[[], None],
    conflict_message: str = "Record conflicts with existing data.",
) -> None:
    """Execute DML statements and commit inside unified IntegrityError/SQLAlchemyError handling."""
    try:
        action()
        db.commit()
    except SQLAlchemyError as exc:
        _raise_for_db_error(db, exc, conflict_message)
