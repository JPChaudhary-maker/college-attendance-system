"""Pydantic schemas for the Admin Database Console & integrity diagnostics."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DatabaseTableInfo(BaseModel):
    table_name: str
    engine: Optional[str] = None
    row_count: int
    auto_increment: Optional[int] = None
    data_length_bytes: int = 0
    index_length_bytes: int = 0
    collation: Optional[str] = None


class DatabaseForeignKeyInfo(BaseModel):
    constraint_name: str
    table_name: str
    column_name: str
    referenced_table_name: str
    referenced_column_name: str
    update_rule: str
    delete_rule: str


class DatabaseIndexInfo(BaseModel):
    table_name: str
    index_name: str
    is_unique: bool
    columns: str
    cardinality: Optional[int] = None
    index_type: str


class DatabaseRoutineInfo(BaseModel):
    routine_name: str
    routine_type: str
    data_type: Optional[str] = None
    created: Optional[datetime] = None


class DatabaseTriggerInfo(BaseModel):
    trigger_name: str
    table_name: str
    action_timing: str
    event_manipulation: str
    action_statement: str


class DatabaseViewInfo(BaseModel):
    view_name: str
    is_updatable: Optional[str] = None


class RecentOperationItem(BaseModel):
    event_type: str
    reference_id: int
    summary: str
    actor: str
    timestamp: datetime


class SqlHistoryItem(BaseModel):
    query_key: str
    title: str
    status: str
    row_count: int
    duration_ms: float
    executed_by: str
    executed_at: datetime


class DatabaseConsoleOverview(BaseModel):
    database_name: str
    mysql_version: str
    isolation_level: str
    innodb_flush_log_at_trx_commit: int
    autocommit: bool
    total_tables: int
    total_records: int
    tables: list[DatabaseTableInfo]
    foreign_keys: list[DatabaseForeignKeyInfo]
    indexes: list[DatabaseIndexInfo]
    views: list[DatabaseViewInfo]
    routines: list[DatabaseRoutineInfo]
    triggers: list[DatabaseTriggerInfo]
    recent_operations: list[RecentOperationItem]
    query_history: list[SqlHistoryItem]


class IntegrityCheckItem(BaseModel):
    check_name: str
    description: str
    status: str
    issue_count: int
    details: str


class IntegrityChecksResponse(BaseModel):
    overall_status: str
    checked_at: datetime
    table_checks: list[dict[str, str]]
    relational_checks: list[IntegrityCheckItem]


class PredefinedQueryMeta(BaseModel):
    query_key: str
    title: str
    category: str
    description: str
    sql_preview: str


class ExecutePredefinedQueryRequest(BaseModel):
    query_key: str = Field(..., min_length=2, max_length=80)


class ExecutePredefinedQueryResponse(BaseModel):
    query_key: str
    title: str
    sql_executed: str
    status: str
    row_count: int
    duration_ms: float
    columns: list[str]
    rows: list[dict[str, Any]]
    executed_at: datetime
