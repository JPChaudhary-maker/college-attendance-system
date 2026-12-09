"""Generate a cloud-portable MySQL migration script (DDL + live data + routines) without SUPER/DEFINER requirements."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import re
import sys

from sqlalchemy import text

BASE_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BASE_DIR.parent
DATABASE_DIR = PROJECT_ROOT / "database"
sys.path.insert(0, str(BASE_DIR))

from app.database import engine

TABLES_IN_ORDER = [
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
]


def _sql_literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float, Decimal)):
        return str(value)
    if isinstance(value, datetime):
        return "'" + value.strftime("%Y-%m-%d %H:%M:%S") + "'"
    if isinstance(value, date):
        return "'" + value.strftime("%Y-%m-%d") + "'"
    text_val = (
        str(value)
        .replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )
    return f"'{text_val}'"


def sanitize_ddl_or_routines(raw_sql: str, source_db: str = "college_attendance_db") -> str:
    """Remove local DB selection and DEFINER clauses for Managed MySQL compatibility."""
    lines = []
    skip_create_db = False
    for line in raw_sql.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("CREATE DATABASE "):
            skip_create_db = True
            continue
        if skip_create_db:
            if ";" in stripped:
                skip_create_db = False
            continue
        if re.match(rf"^USE\s+`?{re.escape(source_db)}`?\s*;?$", stripped, re.IGNORECASE):
            continue
        lines.append(line)

    cleaned = "\n".join(lines)
    cleaned = re.sub(r"DEFINER=`[^`]+`@`[^`]+`\s*", "", cleaned)
    cleaned = cleaned.replace("SQL SECURITY DEFINER", "SQL SECURITY INVOKER")
    cleaned = cleaned.replace(f"TRIGGER_SCHEMA = '{source_db}'", "TRIGGER_SCHEMA = DATABASE()")
    cleaned = cleaned.replace(f"`{source_db}`.", "")
    return cleaned.strip() + "\n"


def export_data_sql() -> str:
    """Export live rows from all 11 InnoDB tables cleanly in dependency order."""
    chunks: list[str] = [
        "-- Live Data Export",
        "SET FOREIGN_KEY_CHECKS = 0;",
        "DROP TRIGGER IF EXISTS trg_attendance_before_delete_prevent;",
        "DROP TRIGGER IF EXISTS trg_attendance_audit_before_delete_immutable;",
        "DROP TRIGGER IF EXISTS trg_attendance_after_insert_audit;",
        "DROP TRIGGER IF EXISTS trg_attendance_after_update_audit;",
        "DROP TRIGGER IF EXISTS trg_attendance_before_insert_validate;",
        "DROP TRIGGER IF EXISTS trg_attendance_before_update_validate;",
        "DROP TRIGGER IF EXISTS trg_lectures_before_update_close_check;",
        "",
    ]
    with engine.connect() as conn:
        for table in TABLES_IN_ORDER:
            rows = conn.execute(text(f"SELECT * FROM `{table}`")).mappings().all()
            if not rows:
                continue
            cols = list(rows[0].keys())
            col_list = ", ".join(f"`{c}`" for c in cols)
            chunks.append(f"-- Data for `{table}` ({len(rows)} rows)")
            chunks.append(f"DELETE FROM `{table}`;")
            value_rows: list[str] = []
            for row in rows:
                vals = ", ".join(_sql_literal(row[c]) for c in cols)
                value_rows.append(f"({vals})")
            chunks.append(
                f"INSERT INTO `{table}` ({col_list}) VALUES\n  "
                + ",\n  ".join(value_rows)
                + ";"
            )
            chunks.append("")
    chunks.append("SET FOREIGN_KEY_CHECKS = 1;")
    return "\n".join(chunks) + "\n"


def main() -> int:
    schema_sql = sanitize_ddl_or_routines(
        (DATABASE_DIR / "schema.sql").read_text(encoding="utf-8")
    )
    data_sql = export_data_sql()
    routines_sql = sanitize_ddl_or_routines(
        (DATABASE_DIR / "views_procedures_triggers.sql").read_text(encoding="utf-8")
    )

    out_path = DATABASE_DIR / "cloud_migration_dump.sql"
    full_sql = (
        "-- Portable Cloud MySQL Migration Dump (Schema + Live Data + Views/Functions/Triggers/Procedures)\n"
        "-- Safe for Managed MySQL (Aiven, TiDB Cloud, AWS RDS, Railway) without SUPER privileges.\n\n"
        + schema_sql
        + "\n"
        + data_sql
        + "\n"
        + routines_sql
    )
    out_path.write_text(full_sql, encoding="utf-8")
    print(f"Generated portable cloud MySQL migration at {out_path} ({len(full_sql)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
