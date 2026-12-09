"""Admin-only Database Console service providing live metadata, integrity checks, and predefined read-only SQL diagnostics."""

from collections import deque
from datetime import date, datetime
from decimal import Decimal
import time
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import engine
from app.schemas.db_console import (
    DatabaseConsoleOverview,
    DatabaseForeignKeyInfo,
    DatabaseIndexInfo,
    DatabaseRoutineInfo,
    DatabaseTableInfo,
    DatabaseTriggerInfo,
    DatabaseViewInfo,
    ExecutePredefinedQueryResponse,
    IntegrityCheckItem,
    IntegrityChecksResponse,
    PredefinedQueryMeta,
    RecentOperationItem,
    SqlHistoryItem,
)
from app.services.common import call_stored_procedure

# Bounded in-memory execution history for diagnostic queries run via the Console
_QUERY_HISTORY: deque[SqlHistoryItem] = deque(maxlen=30)

BASE_TABLE_NAMES = (
    "users",
    "professors",
    "academic_years",
    "class_sections",
    "students",
    "student_section_enrollments",
    "subjects",
    "subject_offerings",
    "lectures",
    "attendance",
    "attendance_audit",
)

PREDEFINED_QUERIES: dict[str, dict[str, str]] = {
    "vw_student_attendance_summary": {
        "title": "View: Student Attendance Summary",
        "category": "Views",
        "description": "Overall attendance across closed lectures per enrolled student and section.",
        "sql": (
            "SELECT student_id, enrollment_no, student_name, year_label, semester, division, "
            "total_closed_lectures, present_lectures, absent_lectures, attendance_percentage "
            "FROM vw_student_attendance_summary "
            "ORDER BY semester ASC, division ASC, enrollment_no ASC"
        ),
        "kind": "select",
    },
    "vw_subject_attendance_summary": {
        "title": "View: Subject-wise Attendance Summary",
        "category": "Views",
        "description": "Aggregated closed-lecture attendance statistics per curriculum subject.",
        "sql": (
            "SELECT subject_code, subject_name, semester, total_closed_lectures, "
            "total_records, present_count, absent_count, attendance_percentage "
            "FROM vw_subject_attendance_summary "
            "ORDER BY semester ASC, subject_code ASC"
        ),
        "kind": "select",
    },
    "vw_division_attendance_summary": {
        "title": "View: Division-wise Attendance Summary",
        "category": "Views",
        "description": "Active student strength and closed-lecture attendance % across every class section.",
        "sql": (
            "SELECT year_label, semester, division, active_students, "
            "total_closed_lectures, present_count, absent_count, attendance_percentage "
            "FROM vw_division_attendance_summary "
            "ORDER BY year_label DESC, semester ASC, division ASC"
        ),
        "kind": "select",
    },
    "vw_students_below_75": {
        "title": "View: Students Below 75% Attendance",
        "category": "Views",
        "description": "Identifies active enrolled students falling below the 75% attendance requirement.",
        "sql": (
            "SELECT enrollment_no, student_name, year_label, semester, division, "
            "total_closed_lectures, present_lectures, absent_lectures, attendance_percentage "
            "FROM vw_students_below_75 "
            "ORDER BY attendance_percentage ASC, enrollment_no ASC"
        ),
        "kind": "select",
    },
    "vw_lecture_attendance_summary": {
        "title": "View: Lecture-wise Attendance Summary",
        "category": "Views",
        "description": "Historical-date expected roster vs present and absent counts for every lecture.",
        "sql": (
            "SELECT lecture_id, lecture_date, subject_code, semester, division, "
            "lecture_number, lecture_status, expected_students, present_count, absent_count "
            "FROM vw_lecture_attendance_summary "
            "ORDER BY lecture_date DESC, lecture_id DESC"
        ),
        "kind": "select",
    },
    "sp_student_report": {
        "title": "Stored Procedure: sp_generate_student_attendance_report",
        "category": "Stored Procedures",
        "description": "Executes sp_generate_student_attendance_report(NULL, NULL, NULL, NULL, NULL, NULL).",
        "sql": "CALL sp_generate_student_attendance_report(NULL, NULL, NULL, NULL, NULL, NULL)",
        "kind": "proc",
        "proc_name": "sp_generate_student_attendance_report",
    },
    "sp_subject_report": {
        "title": "Stored Procedure: sp_generate_subject_attendance_report",
        "category": "Stored Procedures",
        "description": "Executes sp_generate_subject_attendance_report(NULL, NULL, NULL, NULL, NULL, NULL, NULL).",
        "sql": "CALL sp_generate_subject_attendance_report(NULL, NULL, NULL, NULL, NULL, NULL, NULL)",
        "kind": "proc",
        "proc_name": "sp_generate_subject_attendance_report",
    },
    "fn_student_pct_all": {
        "title": "Stored Function: fn_calculate_student_attendance_pct",
        "category": "Stored Functions",
        "description": "Computes overall and CS301 attendance percentage per active student using the MySQL stored function.",
        "sql": (
            "SELECT st.student_id, st.enrollment_no, st.full_name, "
            "fn_calculate_student_attendance_pct(st.student_id, NULL, NULL) AS overall_pct, "
            "fn_calculate_student_attendance_pct(st.student_id, 2, 2) AS cs301_pct "
            "FROM students st WHERE st.is_active = 1 ORDER BY overall_pct ASC, st.enrollment_no ASC"
        ),
        "kind": "select",
    },
    "correlated_subquery_absences": {
        "title": "Correlated Subquery: Per-Student Closed Attendance Counts",
        "category": "Advanced SQL",
        "description": "Uses correlated subqueries against attendance and lectures for each active student.",
        "sql": (
            "SELECT st.enrollment_no, st.full_name, "
            "(SELECT COUNT(*) FROM attendance a JOIN lectures l ON l.lecture_id = a.lecture_id "
            " WHERE a.student_id = st.student_id AND l.status = 'CLOSED' AND a.status = 'PRESENT') AS present_marks, "
            "(SELECT COUNT(*) FROM attendance a JOIN lectures l ON l.lecture_id = a.lecture_id "
            " WHERE a.student_id = st.student_id AND l.status = 'CLOSED') AS total_closed_marks "
            "FROM students st WHERE st.is_active = 1 ORDER BY st.enrollment_no ASC"
        ),
        "kind": "select",
    },
    "explain_attendance_index": {
        "title": "Index Plan: EXPLAIN Attendance Lookup",
        "category": "Indexing & Tuning",
        "description": "Inspects MySQL optimizer execution plan using composite index on attendance.",
        "sql": "EXPLAIN SELECT attendance_id, student_id, status FROM attendance WHERE lecture_id = 1 AND status = 'PRESENT'",
        "kind": "select",
    },
    "innodb_acid_status": {
        "title": "ACID & InnoDB Configuration Variables",
        "category": "Transactions & ACID",
        "description": "Inspects isolation level, autocommit mode, and InnoDB redo log durability configuration.",
        "sql": (
            "SELECT @@version AS mysql_version, @@transaction_isolation AS isolation_level, "
            "@@autocommit AS autocommit_mode, @@innodb_flush_log_at_trx_commit AS redo_log_flush"
        ),
        "kind": "select",
    },
}


def _json_safe(val: Any) -> Any:
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, (bytes, bytearray)):
        return val.decode("utf-8", errors="replace")
    return val


def get_database_overview(db: Session) -> DatabaseConsoleOverview:
    """Gather live MySQL metadata, exact record counts, FKs, indexes, views, routines, triggers, and recent activity."""
    sys_vars = db.execute(
        text(
            "SELECT DATABASE() AS db_name, VERSION() AS db_version, "
            "@@transaction_isolation AS iso_level, @@innodb_flush_log_at_trx_commit AS flush_trx, "
            "@@autocommit AS auto_commit"
        )
    ).mappings().one()

    table_meta_rows = db.execute(
        text(
            """
            SELECT
              TABLE_NAME,
              ENGINE,
              AUTO_INCREMENT,
              COALESCE(DATA_LENGTH, 0) AS DATA_LENGTH,
              COALESCE(INDEX_LENGTH, 0) AS INDEX_LENGTH,
              TABLE_COLLATION
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
            ORDER BY TABLE_NAME ASC
            """
        )
    ).mappings().all()

    # Exact COUNT(*) per table rather than InnoDB approximate estimates
    count_union_sql = " UNION ALL ".join(
        f"SELECT '{tbl}' AS tbl_name, COUNT(*) AS exact_cnt FROM {tbl}" for tbl in BASE_TABLE_NAMES
    )
    exact_counts = {
        row["tbl_name"]: int(row["exact_cnt"])
        for row in db.execute(text(count_union_sql)).mappings().all()
    }

    tables: list[DatabaseTableInfo] = []
    total_records = 0
    for row in table_meta_rows:
        tname = row["TABLE_NAME"]
        cnt = exact_counts.get(tname, 0)
        total_records += cnt
        tables.append(
            DatabaseTableInfo(
                table_name=tname,
                engine=row["ENGINE"],
                row_count=cnt,
                auto_increment=int(row["AUTO_INCREMENT"]) if row["AUTO_INCREMENT"] is not None else None,
                data_length_bytes=int(row["DATA_LENGTH"] or 0),
                index_length_bytes=int(row["INDEX_LENGTH"] or 0),
                collation=row["TABLE_COLLATION"],
            )
        )

    fk_rows = db.execute(
        text(
            """
            SELECT
              kcu.CONSTRAINT_NAME,
              kcu.TABLE_NAME,
              kcu.COLUMN_NAME,
              kcu.REFERENCED_TABLE_NAME,
              kcu.REFERENCED_COLUMN_NAME,
              rc.UPDATE_RULE,
              rc.DELETE_RULE
            FROM information_schema.KEY_COLUMN_USAGE kcu
            JOIN information_schema.REFERENTIAL_CONSTRAINTS rc
              ON rc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
              AND rc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
              AND rc.TABLE_NAME = kcu.TABLE_NAME
            WHERE kcu.TABLE_SCHEMA = DATABASE()
            ORDER BY kcu.TABLE_NAME ASC, kcu.CONSTRAINT_NAME ASC, kcu.ORDINAL_POSITION ASC
            """
        )
    ).mappings().all()
    foreign_keys = [
        DatabaseForeignKeyInfo(
            constraint_name=r["CONSTRAINT_NAME"],
            table_name=r["TABLE_NAME"],
            column_name=r["COLUMN_NAME"],
            referenced_table_name=r["REFERENCED_TABLE_NAME"],
            referenced_column_name=r["REFERENCED_COLUMN_NAME"],
            update_rule=r["UPDATE_RULE"],
            delete_rule=r["DELETE_RULE"],
        )
        for r in fk_rows
    ]

    idx_rows = db.execute(
        text(
            """
            SELECT
              TABLE_NAME,
              INDEX_NAME,
              MAX(CASE WHEN NON_UNIQUE = 0 THEN 1 ELSE 0 END) AS is_unique,
              GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX SEPARATOR ', ') AS columns,
              MAX(CARDINALITY) AS cardinality,
              MAX(INDEX_TYPE) AS index_type
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
            GROUP BY TABLE_NAME, INDEX_NAME
            ORDER BY TABLE_NAME ASC, INDEX_NAME ASC
            """
        )
    ).mappings().all()
    indexes = [
        DatabaseIndexInfo(
            table_name=r["TABLE_NAME"],
            index_name=r["INDEX_NAME"],
            is_unique=bool(r["is_unique"]),
            columns=r["columns"] or "",
            cardinality=int(r["cardinality"]) if r["cardinality"] is not None else None,
            index_type=r["index_type"] or "BTREE",
        )
        for r in idx_rows
    ]

    view_rows = db.execute(
        text(
            """
            SELECT TABLE_NAME AS view_name, IS_UPDATABLE
            FROM information_schema.VIEWS
            WHERE TABLE_SCHEMA = DATABASE()
            ORDER BY TABLE_NAME ASC
            """
        )
    ).mappings().all()
    views = [
        DatabaseViewInfo(view_name=r["view_name"], is_updatable=r["IS_UPDATABLE"])
        for r in view_rows
    ]

    routine_rows = db.execute(
        text(
            """
            SELECT ROUTINE_NAME, ROUTINE_TYPE, DATA_TYPE, CREATED
            FROM information_schema.ROUTINES
            WHERE ROUTINE_SCHEMA = DATABASE()
            ORDER BY ROUTINE_TYPE ASC, ROUTINE_NAME ASC
            """
        )
    ).mappings().all()
    routines = [
        DatabaseRoutineInfo(
            routine_name=r["ROUTINE_NAME"],
            routine_type=r["ROUTINE_TYPE"],
            data_type=r["DATA_TYPE"] or None,
            created=r["CREATED"],
        )
        for r in routine_rows
    ]

    trig_rows = call_stored_procedure(db, "sp_get_database_triggers")
    triggers = [
        DatabaseTriggerInfo(
            trigger_name=r["trigger_name"],
            table_name=r["table_name"],
            action_timing=r["action_timing"],
            event_manipulation=r["event_manipulation"],
            action_statement=r["action_statement"],
        )
        for r in trig_rows
    ]

    # Recent database transactions/activity from live tables
    recent_rows = db.execute(
        text(
            """
            SELECT * FROM (
              SELECT
                CONCAT('AUDIT_', aa.action_type) AS event_type,
                aa.audit_id AS reference_id,
                CONCAT(sub.subject_code, ' Lec #', l.lecture_number, ': ', st.enrollment_no,
                       ' -> ', aa.new_status) AS summary,
                usr.full_name AS actor,
                aa.changed_at AS event_ts
              FROM attendance_audit aa
              JOIN lectures l ON l.lecture_id = aa.lecture_id
              JOIN subject_offerings so ON so.offering_id = l.offering_id
              JOIN subjects sub ON sub.subject_id = so.subject_id
              JOIN students st ON st.student_id = aa.student_id
              JOIN users usr ON usr.user_id = aa.changed_by_user_id

              UNION ALL

              SELECT
                CONCAT('LECTURE_', l.status) AS event_type,
                l.lecture_id AS reference_id,
                CONCAT(sub.subject_code, ' (Sem ', cs.semester, ' Div ', cs.division, ') Lec #',
                       l.lecture_number, ' — ', l.topic) AS summary,
                usr.full_name AS actor,
                l.updated_at AS event_ts
              FROM lectures l
              JOIN subject_offerings so ON so.offering_id = l.offering_id
              JOIN subjects sub ON sub.subject_id = so.subject_id
              JOIN class_sections cs ON cs.section_id = so.section_id
              JOIN users usr ON usr.user_id = l.created_by_user_id

              UNION ALL

              SELECT
                CONCAT('ENROLLMENT_', sse.enrollment_status) AS event_type,
                sse.enrollment_id AS reference_id,
                CONCAT(st.enrollment_no, ' -> Sem ', cs.semester, ' Div ', cs.division) AS summary,
                'System / Admin' AS actor,
                sse.updated_at AS event_ts
              FROM student_section_enrollments sse
              JOIN students st ON st.student_id = sse.student_id
              JOIN class_sections cs ON cs.section_id = sse.section_id
            ) AS recent_events
            ORDER BY event_ts DESC, reference_id DESC
            LIMIT 18
            """
        )
    ).mappings().all()

    recent_operations = [
        RecentOperationItem(
            event_type=r["event_type"],
            reference_id=int(r["reference_id"]),
            summary=r["summary"],
            actor=r["actor"],
            timestamp=r["event_ts"],
        )
        for r in recent_rows
    ]

    return DatabaseConsoleOverview(
        database_name=str(sys_vars["db_name"]),
        mysql_version=str(sys_vars["db_version"]),
        isolation_level=str(sys_vars["iso_level"]),
        innodb_flush_log_at_trx_commit=int(sys_vars["flush_trx"]),
        autocommit=bool(sys_vars["auto_commit"]),
        total_tables=len(tables),
        total_records=total_records,
        tables=tables,
        foreign_keys=foreign_keys,
        indexes=indexes,
        views=views,
        routines=routines,
        triggers=triggers,
        recent_operations=recent_operations,
        query_history=list(_QUERY_HISTORY),
    )


def run_integrity_checks(db: Session) -> IntegrityChecksResponse:
    """Execute CHECK TABLE (on isolated connection to avoid implicit commit) and relational consistency checks."""
    with engine.connect() as check_conn:
        table_check_rows = check_conn.execute(
            text(f"CHECK TABLE {', '.join(BASE_TABLE_NAMES)}")
        ).mappings().all()
    table_checks = [
        {
            "table": str(r["Table"]),
            "op": str(r["Op"]),
            "msg_type": str(r["Msg_type"]),
            "msg_text": str(r["Msg_text"]),
        }
        for r in table_check_rows
    ]

    check_definitions = [
        (
            "semester_mismatch_offerings",
            "Subject Offerings Semester Alignment",
            "Verify every subject_offering matches subject.semester = class_section.semester.",
            """
            SELECT COUNT(*) FROM subject_offerings so
            JOIN subjects s ON s.subject_id = so.subject_id
            JOIN class_sections cs ON cs.section_id = so.section_id
            WHERE s.semester <> cs.semester
            """,
        ),
        (
            "professor_user_email_mismatch",
            "Users ↔ Professors Profile Sync",
            "Check whether duplicated full_name, email, or is_active values drifted between users and professors.",
            """
            SELECT COUNT(*) FROM professors p
            JOIN users u ON u.user_id = p.user_id
            WHERE p.email <> u.email OR p.full_name <> u.full_name OR p.is_active <> u.is_active
            """,
        ),
        (
            "attendance_missing_audit",
            "Attendance Audit Trail Coverage",
            "Verify every attendance row has a corresponding INSERT audit log entry created by trigger.",
            """
            SELECT COUNT(*) FROM attendance a
            LEFT JOIN attendance_audit aa ON aa.attendance_id = a.attendance_id AND aa.action_type = 'INSERT'
            WHERE aa.audit_id IS NULL
            """,
        ),
        (
            "closed_lectures_missing_attendance",
            "Closed Lecture Completeness",
            "Verify no CLOSED lecture is missing an attendance mark for any actively enrolled student.",
            """
            SELECT COUNT(*) FROM lectures l
            JOIN subject_offerings so ON so.offering_id = l.offering_id
            JOIN student_section_enrollments sse ON sse.section_id = so.section_id
            JOIN students st ON st.student_id = sse.student_id
            LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st.student_id
            WHERE l.status = 'CLOSED'
              AND sse.enrolled_from <= l.lecture_date
              AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
              AND sse.enrollment_status <> 'DROPPED'
              AND st.is_active = 1
              AND a.attendance_id IS NULL
            """,
        ),
        (
            "multiple_active_enrollments_same_year",
            "Single Active Enrollment Per Academic Year",
            "Ensure no student holds multiple concurrent ACTIVE enrollments in the same academic year.",
            """
            SELECT COUNT(*) FROM (
              SELECT sse.student_id, cs.academic_year_id
              FROM student_section_enrollments sse
              JOIN class_sections cs ON cs.section_id = sse.section_id
              WHERE sse.enrollment_status = 'ACTIVE'
              GROUP BY sse.student_id, cs.academic_year_id
              HAVING COUNT(*) > 1
            ) dup
            """,
        ),
        (
            "inverted_date_ranges",
            "CHECK Constraint Date Range Sanity",
            "Verify academic_years (end_date > start_date) and enrollments (enrolled_to >= enrolled_from).",
            """
            SELECT (
              (SELECT COUNT(*) FROM academic_years WHERE end_date <= start_date) +
              (SELECT COUNT(*) FROM student_section_enrollments WHERE enrolled_to IS NOT NULL AND enrolled_to < enrolled_from)
            )
            """,
        ),
    ]

    relational_checks: list[IntegrityCheckItem] = []
    all_ok = all(tc["msg_text"].upper() == "OK" for tc in table_checks)
    for key, title, desc, sql_text in check_definitions:
        cnt = int(db.execute(text(sql_text)).scalar() or 0)
        passed = cnt == 0
        if not passed:
            all_ok = False
        relational_checks.append(
            IntegrityCheckItem(
                check_name=title,
                description=desc,
                status="PASS" if passed else "FAIL",
                issue_count=cnt,
                details="0 anomalies detected." if passed else f"{cnt} consistency issue(s) found.",
            )
        )

    return IntegrityChecksResponse(
        overall_status="PASS" if all_ok else "WARN",
        checked_at=datetime.now(),
        table_checks=table_checks,
        relational_checks=relational_checks,
    )


def list_predefined_queries() -> list[PredefinedQueryMeta]:
    return [
        PredefinedQueryMeta(
            query_key=key,
            title=meta["title"],
            category=meta["category"],
            description=meta["description"],
            sql_preview=meta["sql"],
        )
        for key, meta in PREDEFINED_QUERIES.items()
    ]


def execute_predefined_query(
    db: Session,
    query_key: str,
    executed_by: str,
) -> ExecutePredefinedQueryResponse:
    """Execute a strictly allow-listed read-only diagnostic query and log execution metrics."""
    spec = PREDEFINED_QUERIES.get(query_key)
    if spec is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Diagnostic query '{query_key}' is not in the allow-listed predefined catalog.",
        )

    started = time.perf_counter()
    try:
        if spec["kind"] == "proc":
            proc_name = spec["proc_name"]
            if proc_name == "sp_generate_student_attendance_report":
                raw_rows = call_stored_procedure(db, proc_name, (None, None, None, None, None, None))
            else:
                raw_rows = call_stored_procedure(db, proc_name, (None, None, None, None, None, None, None))
        else:
            res = db.execute(text(spec["sql"]))
            raw_rows = [dict(r) for r in res.mappings().all()]
            res.close()

        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        columns = list(raw_rows[0].keys()) if raw_rows else []
        safe_rows = [{k: _json_safe(v) for k, v in row.items()} for row in raw_rows]
        now = datetime.now()

        _QUERY_HISTORY.appendleft(
            SqlHistoryItem(
                query_key=query_key,
                title=spec["title"],
                status="SUCCESS",
                row_count=len(safe_rows),
                duration_ms=duration_ms,
                executed_by=executed_by,
                executed_at=now,
            )
        )

        return ExecutePredefinedQueryResponse(
            query_key=query_key,
            title=spec["title"],
            sql_executed=spec["sql"],
            status="SUCCESS",
            row_count=len(safe_rows),
            duration_ms=duration_ms,
            columns=columns,
            rows=safe_rows,
            executed_at=now,
        )
    except Exception as exc:
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        _QUERY_HISTORY.appendleft(
            SqlHistoryItem(
                query_key=query_key,
                title=spec["title"],
                status="ERROR",
                row_count=0,
                duration_ms=duration_ms,
                executed_by=executed_by,
                executed_at=datetime.now(),
            )
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Diagnostic query execution failed: {exc}",
        ) from exc
