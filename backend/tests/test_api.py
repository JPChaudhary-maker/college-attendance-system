"""Integration tests for FastAPI endpoints, RBAC, historical rosters, transactions, and triggers."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models.attendance import AttendanceAudit


@pytest.fixture()
def db_session():
    """Run each test inside an outer MySQL transaction that rolls back cleanly on teardown."""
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


def _login(client: TestClient, username: str, password: str) -> str:
    resp = client.post(
        "/api/auth/login",
        json={"username_or_email": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_swagger_docs(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["database"] == "college_attendance_db"

    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "Swagger UI" in docs.text

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/auth/login" in openapi.json()["paths"]


def test_auth_login_me_logout_and_invalid_password(client: TestClient):
    bad = client.post(
        "/api/auth/login",
        json={"username_or_email": "admin", "password": "wrong-password"},
    )
    assert bad.status_code == 401

    token = _login(client, "admin@college.edu", "Admin@1234")
    me = client.get("/api/auth/me", headers=_auth_header(token))
    assert me.status_code == 200
    assert me.json()["role"] == "ADMIN"

    out = client.post("/api/auth/logout", headers=_auth_header(token))
    assert out.status_code == 200


def test_rbac_enforcement(client: TestClient):
    # Unauthenticated access rejected
    assert client.get("/api/students").status_code == 401
    assert client.get("/api/professors/my-subjects").status_code == 401

    # Professor cannot access Admin routes or another professor's lecture
    prof_token = _login(client, "prof.patel", "Prof@1234")
    assert client.get("/api/students", headers=_auth_header(prof_token)).status_code == 403
    assert client.get("/api/dashboard/admin", headers=_auth_header(prof_token)).status_code == 403
    # Lecture 1 belongs to Dr. Sharma (offering_id=1), so Prof. Patel must get 403
    assert client.get("/api/lectures/1/roster", headers=_auth_header(prof_token)).status_code == 403

    # Admin cannot invoke professor-only endpoints
    admin_token = _login(client, "admin", "Admin@1234")
    assert client.get("/api/professors/my-subjects", headers=_auth_header(admin_token)).status_code == 403


def test_admin_crud_and_dashboard(client: TestClient):
    admin_token = _login(client, "admin", "Admin@1234")
    headers = _auth_header(admin_token)

    dash = client.get("/api/dashboard/admin", headers=headers)
    assert dash.status_code == 200
    body = dash.json()
    assert body["total_students"] >= 17
    assert body["active_professors"] >= 3
    assert body["total_subjects"] >= 6
    assert body["closed_lectures"] >= 11
    assert body["students_below_75"] > 0

    # Create student and prevent duplicate enrollment_no
    stu_payload = {
        "enrollment_no": "CS2025999",
        "full_name": "Test Student",
        "email": "test.student999@student.college.edu",
        "phone": "+91-9999999999",
        "admission_year": 2025,
        "is_active": True,
    }
    created = client.post("/api/students", json=stu_payload, headers=headers)
    assert created.status_code == 201
    student_id = created.json()["student_id"]

    dup = client.post("/api/students", json=stu_payload, headers=headers)
    assert dup.status_code == 409

    # Update & toggle status
    updated = client.put(
        f"/api/students/{student_id}",
        json={"full_name": "Test Student Updated"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Test Student Updated"

    toggled = client.patch(
        f"/api/students/{student_id}/status",
        json={"is_active": False},
        headers=headers,
    )
    assert toggled.status_code == 200
    assert toggled.json()["is_active"] is False

    # Enrollments, sections, academic years, subjects, offerings list
    assert client.get("/api/academic-years", headers=headers).status_code == 200
    assert client.get("/api/sections", headers=headers).status_code == 200
    assert client.get("/api/subjects", headers=headers).status_code == 200
    assert client.get("/api/subject-offerings", headers=headers).status_code == 200
    assert client.get("/api/enrollments", headers=headers).status_code == 200


def test_historical_roster_dates(client: TestClient):
    # Student CS2024008 (id=8) transferred from Div A (section 3) to Div B (section 4) on 2025-08-15
    prof_token = _login(client, "prof.sharma", "Prof@1234")
    headers = _auth_header(prof_token)

    r1 = client.get("/api/lectures/1/roster", headers=headers)  # 2025-08-04 Div A
    assert r1.status_code == 200
    ids_lec1 = {s["student_id"] for s in r1.json()["students"]}
    assert 8 in ids_lec1

    r3 = client.get("/api/lectures/3/roster", headers=headers)  # 2025-08-18 Div A
    assert r3.status_code == 200
    ids_lec3 = {s["student_id"] for s in r3.json()["students"]}
    assert 8 not in ids_lec3


def test_attendance_transaction_close_and_closed_immutability(
    client: TestClient, db_session: Session
):
    prof_token = _login(client, "prof.sharma", "Prof@1234")
    headers = _auth_header(prof_token)

    # Lecture 12 is OPEN for offering 1 (CS301 Sem 3 Div A, 7 active students)
    roster_resp = client.get("/api/lectures/12/roster", headers=headers)
    assert roster_resp.status_code == 200
    roster = roster_resp.json()["students"]
    assert len(roster) == 7
    # Never auto-marked present
    assert all(item["status"] is None for item in roster)

    # Reject non-enrolled student without partial save (student 15 is Sem 5, not Sem 3 Div A)
    bad_bulk = client.post(
        "/api/lectures/12/attendance",
        json={
            "records": [
                {"student_id": roster[0]["student_id"], "status": "PRESENT"},
                {"student_id": 15, "status": "PRESENT"},
            ],
            "close_lecture": False,
        },
        headers=headers,
    )
    assert bad_bulk.status_code == 400
    # Verify nothing was partially saved
    roster_after_bad = client.get("/api/lectures/12/roster", headers=headers).json()["students"]
    assert all(item["status"] is None for item in roster_after_bad)

    # Cannot close lecture when only 1 student is marked
    incomplete_close = client.post(
        "/api/lectures/12/attendance",
        json={
            "records": [{"student_id": roster[0]["student_id"], "status": "PRESENT"}],
            "close_lecture": True,
        },
        headers=headers,
    )
    assert incomplete_close.status_code == 400

    # Save all 7 students, keep open, edit 1 via PUT /api/attendance/{id}, then close
    records = [
        {
            "student_id": item["student_id"],
            "status": "ABSENT" if idx == 0 else "PRESENT",
        }
        for idx, item in enumerate(roster)
    ]
    saved = client.post(
        "/api/lectures/12/attendance",
        json={"records": records, "close_lecture": False},
        headers=headers,
    )
    assert saved.status_code == 200
    assert saved.json()["lecture_status"] == "OPEN"
    assert saved.json()["present_count"] == 6
    assert saved.json()["absent_count"] == 1

    # Find first attendance_id and toggle ABSENT -> PRESENT
    updated_roster = client.get("/api/lectures/12/roster", headers=headers).json()["students"]
    first_att_id = updated_roster[0]["attendance_id"]
    assert first_att_id is not None

    edit_resp = client.put(
        f"/api/attendance/{first_att_id}",
        json={"status": "PRESENT", "remarks": "Arrived 2 min late"},
        headers=headers,
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["status"] == "PRESENT"

    # Trigger must have written both INSERT and UPDATE audit logs
    audit_rows = (
        db_session.query(AttendanceAudit)
        .filter(AttendanceAudit.lecture_id == 12)
        .all()
    )
    assert any(a.action_type == "UPDATE" and a.old_status == "ABSENT" and a.new_status == "PRESENT" for a in audit_rows)

    # Now close lecture 12
    close_resp = client.post("/api/lectures/12/close", headers=headers)
    assert close_resp.status_code == 200
    assert close_resp.json()["status"] == "CLOSED"

    # Closed lecture cannot be edited via PUT or POST
    closed_edit = client.put(
        f"/api/attendance/{first_att_id}",
        json={"status": "ABSENT"},
        headers=headers,
    )
    assert closed_edit.status_code == 409

    closed_post = client.post(
        "/api/lectures/12/attendance",
        json={"records": [{"student_id": roster[0]["student_id"], "status": "ABSENT"}]},
        headers=headers,
    )
    assert closed_post.status_code == 409


def test_professor_views_and_reports(client: TestClient):
    prof_token = _login(client, "prof.sharma", "Prof@1234")
    headers = _auth_header(prof_token)

    assert client.get("/api/dashboard/professor", headers=headers).status_code == 200
    subjects = client.get("/api/professors/my-subjects", headers=headers)
    assert subjects.status_code == 200
    assert len(subjects.json()) == 3  # CS301 Div A, CS301 Div B, CS501 Div A

    classes = client.get("/api/professors/my-classes", headers=headers)
    assert classes.status_code == 200
    assert len(classes.json()) > 0

    history = client.get("/api/attendance/history", headers=headers)
    assert history.status_code == 200
    assert history.json()["total"] >= 9

    reports = client.get("/api/reports/attendance", headers=headers)
    assert reports.status_code == 200
    rep_json = reports.json()
    assert len(rep_json["student_wise"]) > 0
    assert len(rep_json["below_75"]) > 0

    csv_export = client.get("/api/reports/attendance/export?report_type=below_75", headers=headers)
    assert csv_export.status_code == 200
    assert "text/csv" in csv_export.headers["content-type"]


def test_student_individual_monthly_records_and_dashboard_alerts(client: TestClient):
    admin_headers = _auth_header(_login(client, "admin", "Admin@1234"))
    sharma_headers = _auth_header(_login(client, "prof.sharma", "Prof@1234"))
    iyer_headers = _auth_header(_login(client, "prof.iyer", "Prof@1234"))

    # Admin dashboard includes total_classes, today_attendance_percentage, incomplete_classes (Lecture 12 OPEN)
    dash = client.get("/api/dashboard/admin", headers=admin_headers)
    assert dash.status_code == 200
    d_body = dash.json()
    assert d_body["total_classes"] >= 5
    assert "today_attendance_percentage" in d_body
    assert any(item["lecture_id"] == 12 and item["status"] == "OPEN" for item in d_body["incomplete_classes"])

    # Students list includes separated semester, division, and overall_attendance_percentage
    stu_list = client.get("/api/students?page=1&page_size=20", headers=admin_headers)
    assert stu_list.status_code == 200
    first_stu = [s for s in stu_list.json()["items"] if s["student_id"] == 1][0]
    assert first_stu["current_semester"] == 3
    assert first_stu["current_division"] == "A"
    assert first_stu["overall_attendance_percentage"] == 100.0

    # Student individual report (Aarav: 6/6 = 100%, no shortage)
    stu_rep = client.get("/api/reports/student/1", headers=admin_headers)
    assert stu_rep.status_code == 200
    sr = stu_rep.json()
    assert sr["department_name"] == "Computer Science & Engineering"
    assert sr["total_lectures_conducted"] == 6
    assert sr["total_present"] == 6
    assert sr["overall_attendance_percentage"] == 100.0
    assert sr["has_shortage"] is False
    assert sr["has_no_records"] is False
    assert len(sr["subject_wise"]) >= 2
    assert len(sr["monthly_breakdown"]) >= 1
    assert len(sr["history"]) == 6

    # CSV export for individual student report
    stu_csv = client.get("/api/reports/student/1/export", headers=admin_headers)
    assert stu_csv.status_code == 200
    assert "text/csv" in stu_csv.headers["content-type"]

    # Professor RBAC check on student individual report (Iyer only teaches Sem 5; Student 1 is Sem 3 -> 403)
    assert client.get("/api/reports/student/1", headers=iyer_headers).status_code == 403
    assert client.get("/api/reports/student/1", headers=sharma_headers).status_code == 200

    # Zero-record newly added student must return 0.0% safely with has_no_records=True and appear in dashboard alerts
    new_stu = client.post(
        "/api/students",
        json={
            "enrollment_no": "CS2025880",
            "full_name": "Zero Record Student",
            "email": "zero880@student.college.edu",
            "admission_year": 2025,
            "is_active": True,
        },
        headers=admin_headers,
    )
    assert new_stu.status_code == 201
    new_sid = new_stu.json()["student_id"]

    zero_rep = client.get(f"/api/reports/student/{new_sid}", headers=admin_headers)
    assert zero_rep.status_code == 200
    zr = zero_rep.json()
    assert zr["total_lectures_conducted"] == 0
    assert zr["overall_attendance_percentage"] == 0.0
    assert zr["has_no_records"] is True
    assert zr["has_shortage"] is False

    dash_after = client.get("/api/dashboard/admin", headers=admin_headers).json()
    assert any(a["student_id"] == new_sid for a in dash_after["students_no_records"])

    # Monthly attendance report (August 2025: 11 closed lectures)
    m_rep = client.get("/api/reports/monthly?year=2025&month=8", headers=admin_headers)
    assert m_rep.status_code == 200
    mr = m_rep.json()
    assert mr["total_working_lectures"] == 11
    assert mr["present_count"] > 0
    assert mr["total_attendance_entries"] == mr["present_count"] + mr["absent_count"]
    statuses = {r["status"] for r in mr["student_rows"]}
    assert statuses.issubset({"Excellent", "Good", "Shortage"})
    assert sum(b["count"] for b in mr["distribution"]) == len(mr["student_rows"])

    m_csv = client.get("/api/reports/monthly/export?year=2025&month=8", headers=admin_headers)
    assert m_csv.status_code == 200
    assert "text/csv" in m_csv.headers["content-type"]

    # Scoped filter context, department settings, attendance records, offering roster preview, and professor history
    ctx = client.get("/api/filters/context", headers=sharma_headers)
    assert ctx.status_code == 200
    assert ctx.json()["department_name"] == "Computer Science & Engineering"

    settings_res = client.get("/api/settings/department", headers=admin_headers)
    assert settings_res.status_code == 200
    assert settings_res.json()["department_code"] == "CSE"

    rec_res = client.get("/api/attendance/records?year=2025&month=8&semester=3&division=A", headers=admin_headers)
    assert rec_res.status_code == 200
    assert rec_res.json()["total"] > 0

    preview_res = client.get("/api/offerings/1/roster?lecture_date=2025-09-02", headers=sharma_headers)
    assert preview_res.status_code == 200
    assert len(preview_res.json()["students"]) == 7

    prof_hist = client.get("/api/professors/1/marking-history", headers=admin_headers)
    assert prof_hist.status_code == 200
    assert prof_hist.json()["total_lectures_conducted"] >= 7


def test_production_settings_and_tls_configuration():
    from app.core.config import Settings
    from app.database import _build_connect_args

    prod = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        FRONTEND_URL="https://attenddb.vercel.app/",
        CORS_ORIGINS="https://custom.example.com",
        DATABASE_URL="mysql://clouduser:s3cr3t@db.aivencloud.com:25060/defaultdb?ssl-mode=REQUIRED",
        JWT_SECRET_KEY="a-very-strong-production-secret-key-123456",
    )
    assert prod.is_production is True
    assert prod.cors_origins_list == [
        "https://custom.example.com",
        "https://attenddb.vercel.app",
    ]
    assert all("localhost" not in o and "127.0.0.1" not in o for o in prod.cors_origins_list)
    assert prod.resolved_db_target == (
        "db.aivencloud.com",
        25060,
        "clouduser",
        "s3cr3t",
        "defaultdb",
    )
    assert prod.effective_ssl_mode == "REQUIRED"
    connect_args = _build_connect_args(prod)
    assert connect_args["ssl_disabled"] is False


def test_complete_reporting_and_export_endpoints(client: TestClient):
    admin_headers = _auth_header(_login(client, "admin", "Admin@1234"))
    sharma_headers = _auth_header(_login(client, "prof.sharma", "Prof@1234"))
    iyer_headers = _auth_header(_login(client, "prof.iyer", "Prof@1234"))

    # 1. Student monthly breakdown endpoint
    s_monthly = client.get("/api/reports/student/1/monthly", headers=admin_headers)
    assert s_monthly.status_code == 200
    sm_body = s_monthly.json()
    assert sm_body["student"]["student_id"] == 1
    assert sm_body["total_months"] >= 1
    assert sm_body["overall_attendance_percentage"] == 100.0
    assert sm_body["monthly_breakdown"][0]["present_count"] == 6

    # 2. Monthly report includes total_students, shortage_students, monthly_overview
    m_rep = client.get(
        "/api/reports/monthly?year=2025&month=8&semester=3&division=A",
        headers=admin_headers,
    )
    assert m_rep.status_code == 200
    mr = m_rep.json()
    assert mr["total_students"] == len(mr["student_rows"]) >= 7
    assert len(mr["monthly_overview"]) >= 1
    assert mr["students_below_75_count"] == len(mr["shortage_students"])

    # Empty month still lists enrolled active students safely with 0 lectures (no division by zero)
    empty_m = client.get(
        "/api/reports/monthly?year=2026&month=12&semester=3&division=A",
        headers=admin_headers,
    )
    assert empty_m.status_code == 200
    em = empty_m.json()
    assert em["total_working_lectures"] == 0
    assert em["average_attendance_percentage"] == 0.0
    assert em["total_students"] >= 7
    assert all(r["attendance_percentage"] == 0.0 and r["has_no_records"] for r in em["student_rows"])

    # 3. Subject detailed report + RBAC check (Subject 1 is CS301 taught by Sharma, not Iyer)
    sub_rep = client.get(
        "/api/reports/subject?subject_id=1&semester=3&division=A",
        headers=admin_headers,
    )
    assert sub_rep.status_code == 200
    sr = sub_rep.json()
    assert sr["subject_code"] == "CS301"
    assert sr["total_lectures"] >= 4
    assert sr["total_students"] == len(sr["student_rows"]) >= 7
    assert client.get("/api/reports/subject?subject_id=1", headers=sharma_headers).status_code == 200
    assert client.get("/api/reports/subject?subject_id=1", headers=iyer_headers).status_code == 403

    # 4. Attendance history endpoint
    hist = client.get(
        "/api/reports/attendance-history?student_id=1&year=2025&month=8",
        headers=admin_headers,
    )
    assert hist.status_code == 200
    hb = hist.json()
    assert hb["total"] == 6
    assert hb["present_count"] == 6
    assert hb["absent_count"] == 0

    # 5. Unified CSV exports
    for query in [
        "report_type=student&student_id=1",
        "report_type=monthly&year=2025&month=8&semester=3&division=A",
        "report_type=subject&subject_id=1&semester=3&division=A",
        "report_type=attendance_history&student_id=1",
    ]:
        csv_res = client.get(f"/api/reports/export/csv?{query}", headers=admin_headers)
        assert csv_res.status_code == 200, csv_res.text
        assert "text/csv" in csv_res.headers["content-type"]
        assert len(csv_res.text.strip()) > 20

    # 6. Unified PDF exports (student, monthly, subject) return genuine %PDF bytes
    for query in [
        "report_type=student&student_id=1",
        "report_type=monthly&year=2025&month=8&semester=3&division=A",
        "report_type=subject&subject_id=1&semester=3&division=A",
    ]:
        pdf_res = client.get(f"/api/reports/export/pdf?{query}", headers=admin_headers)
        assert pdf_res.status_code == 200, pdf_res.text
        assert pdf_res.headers["content-type"].startswith("application/pdf")
        assert pdf_res.content[:5] == b"%PDF-"
