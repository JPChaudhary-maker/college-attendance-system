"""Comprehensive DBMS constraints, views, procedures, functions, triggers, ACID, and console API tests."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.services.common import call_stored_procedure


@pytest.fixture()
def db_session():
    """Run each test inside a rollback-isolated MySQL transaction."""
    connection = engine.connect()
    outer_tx = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer_tx.rollback()
        connection.close()


@pytest.fixture()
def client(db_session: Session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/api/auth/login",
        json={"username_or_email": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_primary_unique_notnull_check_and_fk_constraints(db_session: Session):
    # 1. Primary Key duplicate rejection
    with db_session.begin_nested():
        with pytest.raises(IntegrityError):
            db_session.execute(
                text(
                    "INSERT INTO students (student_id, enrollment_no, full_name, email, admission_year) "
                    "VALUES (1, 'CS9999001', 'PK Dup', 'pkdup@student.college.edu', 2025)"
                )
            )

    # 2. Unique constraint rejection (uq_students_enrollment_no)
    with db_session.begin_nested():
        with pytest.raises(IntegrityError):
            db_session.execute(
                text(
                    "INSERT INTO students (enrollment_no, full_name, email, admission_year) "
                    "VALUES ('CS2024001', 'Unique Dup', 'uniqdup@student.college.edu', 2025)"
                )
            )

    # 3. NOT NULL constraint rejection
    with db_session.begin_nested():
        with pytest.raises((IntegrityError, OperationalError, SQLAlchemyError)):
            db_session.execute(
                text(
                    "INSERT INTO students (enrollment_no, full_name, email, admission_year) "
                    "VALUES ('CS9999002', NULL, 'notnull@student.college.edu', 2025)"
                )
            )

    # 4. CHECK constraint rejection (semester=9)
    with db_session.begin_nested():
        with pytest.raises(SQLAlchemyError):
            db_session.execute(
                text(
                    "INSERT INTO subjects (subject_code, subject_name, semester, credits) "
                    "VALUES ('CS999', 'Bad Sem', 9, 4)"
                )
            )

    # 5. Invalid Foreign Key rejection
    with db_session.begin_nested():
        with pytest.raises(IntegrityError):
            db_session.execute(
                text(
                    "INSERT INTO student_section_enrollments (student_id, section_id, roll_number, enrolled_from) "
                    "VALUES (999999, 3, '3A-99', '2025-07-01')"
                )
            )

    # 6. Trigger enforcing subject.semester == class_section.semester on subject_offerings
    # Subject 1 is Sem 2 (CS201); Section 3 is Sem 3 Div A -> rejected by trigger
    with db_session.begin_nested():
        with pytest.raises(SQLAlchemyError, match="Subject semester must match class section semester"):
            db_session.execute(
                text(
                    "INSERT INTO subject_offerings (subject_id, professor_id, section_id) "
                    "VALUES (1, 1, 3)"
                )
            )


def test_delete_restrictions_and_audit_immutability(client: TestClient, db_session: Session):
    admin_headers = _login(client, "admin", "Admin@1234")

    # Referenced records cannot be deleted (ON DELETE RESTRICT -> 409 Conflict)
    assert client.delete("/api/students/1", headers=admin_headers).status_code == 409
    assert client.delete("/api/professors/1", headers=admin_headers).status_code == 409
    assert client.delete("/api/subjects/2", headers=admin_headers).status_code == 409
    assert client.delete("/api/sections/3", headers=admin_headers).status_code == 409
    assert client.delete("/api/subject-offerings/1", headers=admin_headers).status_code == 409

    # Unreferenced newly created student CAN be deleted cleanly
    created = client.post(
        "/api/students",
        json={
            "enrollment_no": "CS2026888",
            "full_name": "Temp Student",
            "email": "temp888@student.college.edu",
            "admission_year": 2026,
            "is_active": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 201
    new_id = created.json()["student_id"]
    assert client.delete(f"/api/students/{new_id}", headers=admin_headers).status_code == 200

    # Attendance delete prevention trigger & audit immutability triggers
    with db_session.begin_nested():
        with pytest.raises(SQLAlchemyError, match="cannot be deleted"):
            db_session.execute(text("DELETE FROM attendance WHERE attendance_id = 1"))

    with db_session.begin_nested():
        with pytest.raises(SQLAlchemyError, match="immutable"):
            db_session.execute(
                text("UPDATE attendance_audit SET change_reason = 'tamper' WHERE audit_id = 1")
            )

    with db_session.begin_nested():
        with pytest.raises(SQLAlchemyError, match="immutable"):
            db_session.execute(text("DELETE FROM attendance_audit WHERE audit_id = 1"))


def test_duplicate_attendance_prevention_and_no_silent_overwrite(client: TestClient):
    prof_headers = _login(client, "prof.sharma", "Prof@1234")

    roster_resp = client.get("/api/lectures/12/roster", headers=prof_headers)
    assert roster_resp.status_code == 200
    roster = roster_resp.json()["students"]
    first_student_id = roster[0]["student_id"]

    # First mark for student succeeds
    first_save = client.post(
        "/api/lectures/12/attendance",
        json={"records": [{"student_id": first_student_id, "status": "PRESENT"}], "close_lecture": False},
        headers=prof_headers,
    )
    assert first_save.status_code == 200
    assert first_save.json()["present_count"] == 1

    # Second bulk POST trying to overwrite the same student MUST be rejected (409)
    dup_attempt = client.post(
        "/api/lectures/12/attendance",
        json={"records": [{"student_id": first_student_id, "status": "ABSENT"}], "close_lecture": False},
        headers=prof_headers,
    )
    assert dup_attempt.status_code == 409
    assert "Duplicate attendance prevented" in dup_attempt.json()["detail"]

    # Verify the existing mark remained PRESENT (never silently overwritten)
    after_roster = client.get("/api/lectures/12/roster", headers=prof_headers).json()["students"]
    matched = [s for s in after_roster if s["student_id"] == first_student_id][0]
    assert matched["status"] == "PRESENT"


def test_views_function_procedures_and_percentage_calculations(db_session: Session):
    # Test all 6 views return expected data
    views = [
        "vw_lecture_attendance_summary",
        "vw_student_subject_attendance",
        "vw_student_attendance_summary",
        "vw_subject_attendance_summary",
        "vw_division_attendance_summary",
        "vw_students_below_75",
    ]
    for view_name in views:
        rows = db_session.execute(text(f"SELECT * FROM {view_name}")).mappings().all()
        assert len(rows) > 0, f"Expected rows in {view_name}"

    # Verify stored function fn_calculate_student_attendance_pct exact calculations
    # Student 1 (Aarav): 6/6 = 100.00%, Student 3 (Rohan): 2/6 = 33.33%, Student 5 (Kabir): 1/6 = 16.67%
    pct_1 = db_session.execute(
        text("SELECT fn_calculate_student_attendance_pct(1, NULL, NULL)")
    ).scalar()
    pct_3 = db_session.execute(
        text("SELECT fn_calculate_student_attendance_pct(3, NULL, NULL)")
    ).scalar()
    pct_5 = db_session.execute(
        text("SELECT fn_calculate_student_attendance_pct(5, NULL, NULL)")
    ).scalar()
    assert Decimal(str(pct_1)) == Decimal("100.00")
    assert Decimal(str(pct_3)) == Decimal("33.33")
    assert Decimal(str(pct_5)) == Decimal("16.67")

    # Verify stored procedures
    roster = call_stored_procedure(db_session, "sp_get_lecture_roster", (1,))
    assert len(roster) == 8

    stu_report = call_stored_procedure(
        db_session, "sp_generate_student_attendance_report", (2, 3, None, None, None, None)
    )
    assert len(stu_report) > 0

    sub_report = call_stored_procedure(
        db_session, "sp_generate_subject_attendance_report", (2, None, None, None, None, None, None)
    )
    assert len(sub_report) == 4  # CS301, CS302, CS303, CS501

    below_75 = call_stored_procedure(
        db_session, "sp_get_students_below_threshold", (75.00, 2, None, None, None)
    )
    assert len(below_75) == 7

    triggers = call_stored_procedure(db_session, "sp_get_database_triggers")
    assert len(triggers) == 10


def test_global_audit_logs_and_database_console_apis(client: TestClient):
    admin_headers = _login(client, "admin", "Admin@1234")
    prof_headers = _login(client, "prof.patel", "Prof@1234")

    # Professor must be blocked from Admin Database Console (403)
    assert client.get("/api/db-console/overview", headers=prof_headers).status_code == 403
    assert client.get("/api/db-console/integrity-checks", headers=prof_headers).status_code == 403
    assert (
        client.post(
            "/api/db-console/queries/execute",
            json={"query_key": "vw_students_below_75"},
            headers=prof_headers,
        ).status_code
        == 403
    )

    # Global Audit Logs: Admin sees all 70; Prof. Patel sees only his subjects (CS302 Lec 7 & 8 = 15 rows)
    admin_audit = client.get("/api/attendance/audit?page=1&page_size=25", headers=admin_headers)
    assert admin_audit.status_code == 200
    assert admin_audit.json()["total"] == 70

    prof_audit = client.get("/api/attendance/audit?page=1&page_size=25", headers=prof_headers)
    assert prof_audit.status_code == 200
    assert prof_audit.json()["total"] == 15

    # Database Console Overview
    overview = client.get("/api/db-console/overview", headers=admin_headers)
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["database_name"] == "college_attendance_db"
    assert ov["total_tables"] == 11
    assert len(ov["foreign_keys"]) == 17
    assert len(ov["views"]) == 6
    assert len(ov["triggers"]) == 10
    assert ov["isolation_level"] == "REPEATABLE-READ"

    # Integrity Checks
    checks = client.get("/api/db-console/integrity-checks", headers=admin_headers)
    assert checks.status_code == 200
    assert checks.json()["overall_status"] == "PASS"

    # Predefined Queries Execution
    q_list = client.get("/api/db-console/queries", headers=admin_headers)
    assert q_list.status_code == 200
    keys = [q["query_key"] for q in q_list.json()]
    assert "vw_students_below_75" in keys
    assert "sp_subject_report" in keys

    for qk in ["vw_students_below_75", "sp_subject_report", "fn_student_pct_all", "explain_attendance_index"]:
        res = client.post(
            "/api/db-console/queries/execute",
            json={"query_key": qk},
            headers=admin_headers,
        )
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "SUCCESS"
        assert res.json()["row_count"] > 0

    # Unknown query key rejected cleanly (404)
    bad_q = client.post(
        "/api/db-console/queries/execute",
        json={"query_key": "DROP TABLE students"},
        headers=admin_headers,
    )
    assert bad_q.status_code == 404
