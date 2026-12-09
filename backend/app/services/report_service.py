"""Database-driven dashboard statistics and attendance report generation using SQL views and stored procedures."""

import csv
import io
from datetime import date
from typing import Any, Optional

from sqlalchemy import func, text
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicYear, ClassSection, Subject, SubjectOffering
from app.models.attendance import Lecture
from app.models.student import Student, StudentSectionEnrollment
from app.models.user import Professor
from app.schemas.attendance import (
    AdminDashboardResponse,
    AttendanceReportsResponse,
    AttendanceTrendPoint,
    DivisionAttendanceReportRow,
    DivisionCountItem,
    LectureOut,
    MonthlyOverviewPoint,
    ProfessorDashboardResponse,
    SemesterStatItem,
    StudentAttendanceReportRow,
    SubjectAttendanceReportRow,
)
from app.services.attendance_service import get_professor_subjects, serialize_lecture_out
from app.services.common import call_stored_procedure

LOW_ATTENDANCE_THRESHOLD = 75.0


def _build_filter_clauses(
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
    student_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> tuple[str, dict[str, Any]]:
    """Build parameterized SQL WHERE clauses for closed-lecture report queries."""
    clauses = [
        "l.status = 'CLOSED'",
        "(st.is_active = 1 OR a.attendance_id IS NOT NULL)",
    ]
    params: dict[str, Any] = {}
    if academic_year_id is not None:
        clauses.append("cs.academic_year_id = :academic_year_id")
        params["academic_year_id"] = academic_year_id
    if semester is not None:
        clauses.append("cs.semester = :semester")
        params["semester"] = semester
    if section_id is not None:
        clauses.append("cs.section_id = :section_id")
        params["section_id"] = section_id
    if division:
        clauses.append("cs.division = :division")
        params["division"] = division.strip().upper()
    if subject_id is not None:
        clauses.append("so.subject_id = :subject_id")
        params["subject_id"] = subject_id
    if professor_id is not None:
        clauses.append("so.professor_id = :professor_id")
        params["professor_id"] = professor_id
    if student_id is not None:
        clauses.append("st.student_id = :student_id")
        params["student_id"] = student_id
    if date_from is not None:
        clauses.append("l.lecture_date >= :date_from")
        params["date_from"] = date_from
    if date_to is not None:
        clauses.append("l.lecture_date <= :date_to")
        params["date_to"] = date_to

    return " AND ".join(clauses), params


_FACT_FROM_SQL = """
FROM lectures l
JOIN subject_offerings so ON so.offering_id = l.offering_id
JOIN subjects sub ON sub.subject_id = so.subject_id
JOIN class_sections cs ON cs.section_id = so.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
JOIN student_section_enrollments sse
  ON sse.section_id = cs.section_id
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
  AND sse.enrollment_status <> 'DROPPED'
JOIN students st ON st.student_id = sse.student_id
LEFT JOIN attendance a
  ON a.lecture_id = l.lecture_id
  AND a.student_id = st.student_id
"""


def build_attendance_reports(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
    student_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> AttendanceReportsResponse:
    """Compute all attendance reports directly in MySQL via stored procedures, views, and SQL aggregations."""
    where_sql, params = _build_filter_clauses(
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
        professor_id=professor_id,
        student_id=student_id,
        date_from=date_from,
        date_to=date_to,
    )

    # 1. Student-wise report (via sp_generate_student_attendance_report when compatible, else parameterized SQL)
    if division is None and subject_id is None and professor_id is None:
        stu_rows = call_stored_procedure(
            db,
            "sp_generate_student_attendance_report",
            (academic_year_id, semester, section_id, student_id, date_from, date_to),
        )
    else:
        stu_rows = db.execute(
            text(
                f"""
                SELECT
                  st.student_id,
                  st.enrollment_no,
                  st.full_name AS student_name,
                  ay.year_label,
                  cs.semester,
                  cs.division,
                  COUNT(DISTINCT l.lecture_id) AS total_lectures,
                  COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) AS present_lectures,
                  COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN l.lecture_id END) AS absent_lectures,
                  ROUND(
                    CASE
                      WHEN COUNT(DISTINCT l.lecture_id) = 0 THEN 0.00
                      ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) * 100.0) / COUNT(DISTINCT l.lecture_id)
                    END,
                    2
                  ) AS attendance_percentage
                {_FACT_FROM_SQL}
                WHERE {where_sql}
                GROUP BY st.student_id, st.enrollment_no, st.full_name, cs.section_id, ay.year_label, cs.semester, cs.division
                ORDER BY cs.semester ASC, cs.division ASC, st.enrollment_no ASC
                """
            ),
            params,
        ).mappings().all()

    student_wise: list[StudentAttendanceReportRow] = []
    for row in stu_rows:
        pct = round(float(row["attendance_percentage"] or 0), 2)
        student_wise.append(
            StudentAttendanceReportRow(
                student_id=int(row["student_id"]),
                enrollment_no=row["enrollment_no"],
                student_name=row["student_name"],
                year_label=row["year_label"],
                semester=int(row["semester"]),
                division=row["division"],
                total_lectures=int(row["total_lectures"]),
                present_lectures=int(row["present_lectures"]),
                absent_lectures=int(row["absent_lectures"]),
                attendance_percentage=pct,
                below_threshold=pct < LOW_ATTENDANCE_THRESHOLD,
            )
        )

    # 2. Subject-wise report (via sp_generate_subject_attendance_report when compatible)
    if division is None and student_id is None:
        sub_rows = call_stored_procedure(
            db,
            "sp_generate_subject_attendance_report",
            (academic_year_id, semester, section_id, subject_id, professor_id, date_from, date_to),
        )
    else:
        sub_rows = db.execute(
            text(
                f"""
                SELECT
                  sub.subject_id,
                  sub.subject_code,
                  sub.subject_name,
                  sub.semester,
                  COUNT(DISTINCT l.lecture_id) AS total_lectures,
                  COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) AS total_records,
                  COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS present_count,
                  COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS absent_count,
                  ROUND(
                    CASE
                      WHEN COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) = 0 THEN 0.00
                      ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) * 100.0)
                           / COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id))
                    END,
                    2
                  ) AS attendance_percentage
                {_FACT_FROM_SQL}
                WHERE {where_sql}
                GROUP BY sub.subject_id, sub.subject_code, sub.subject_name, sub.semester
                ORDER BY sub.semester ASC, sub.subject_code ASC
                """
            ),
            params,
        ).mappings().all()

    subject_wise = [
        SubjectAttendanceReportRow(
            subject_id=int(row["subject_id"]),
            subject_code=row["subject_code"],
            subject_name=row["subject_name"],
            semester=int(row["semester"]),
            total_lectures=int(row["total_lectures"]),
            total_records=int(row["total_records"]),
            present_count=int(row["present_count"]),
            absent_count=int(row["absent_count"]),
            attendance_percentage=round(float(row["attendance_percentage"] or 0), 2),
        )
        for row in sub_rows
    ]

    # 3. Semester-wise SQL aggregation
    sem_rows = db.execute(
        text(
            f"""
            SELECT
              cs.semester,
              COUNT(DISTINCT st.student_id) AS total_students,
              COUNT(DISTINCT l.lecture_id) AS total_lectures,
              ROUND(
                CASE
                  WHEN COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) = 0 THEN 0.00
                  ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) * 100.0)
                       / COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id))
                END,
                2
              ) AS attendance_percentage
            {_FACT_FROM_SQL}
            WHERE {where_sql}
            GROUP BY cs.semester
            ORDER BY cs.semester ASC
            """
        ),
        params,
    ).mappings().all()
    semester_wise = [
        SemesterStatItem(
            semester=int(row["semester"]),
            total_students=int(row["total_students"]),
            total_lectures=int(row["total_lectures"]),
            attendance_percentage=round(float(row["attendance_percentage"] or 0), 2),
        )
        for row in sem_rows
    ]

    # 4. Division-wise report (uses vw_division_attendance_summary when unfiltered, SQL GROUP BY when filtered)
    if all(v is None for v in (academic_year_id, semester, section_id, division, subject_id, professor_id, student_id, date_from, date_to)):
        div_rows = db.execute(
            text(
                """
                SELECT
                  section_id,
                  year_label,
                  semester,
                  division,
                  active_students AS total_students,
                  total_closed_lectures AS total_lectures,
                  present_count,
                  absent_count,
                  attendance_percentage
                FROM vw_division_attendance_summary
                WHERE total_closed_lectures > 0
                ORDER BY semester ASC, division ASC
                """
            )
        ).mappings().all()
    else:
        div_rows = db.execute(
            text(
                f"""
                SELECT
                  cs.section_id,
                  ay.year_label,
                  cs.semester,
                  cs.division,
                  COUNT(DISTINCT st.student_id) AS total_students,
                  COUNT(DISTINCT l.lecture_id) AS total_lectures,
                  COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS present_count,
                  COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS absent_count,
                  ROUND(
                    CASE
                      WHEN COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) = 0 THEN 0.00
                      ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) * 100.0)
                           / COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id))
                    END,
                    2
                  ) AS attendance_percentage
                {_FACT_FROM_SQL}
                WHERE {where_sql}
                GROUP BY cs.section_id, ay.year_label, cs.semester, cs.division
                ORDER BY cs.semester ASC, cs.division ASC
                """
            ),
            params,
        ).mappings().all()

    division_wise = [
        DivisionAttendanceReportRow(
            section_id=int(row["section_id"]),
            year_label=row["year_label"],
            semester=int(row["semester"]),
            division=row["division"],
            total_students=int(row["total_students"]),
            total_lectures=int(row["total_lectures"]),
            present_count=int(row["present_count"]),
            absent_count=int(row["absent_count"]),
            attendance_percentage=round(float(row["attendance_percentage"] or 0), 2),
        )
        for row in div_rows
    ]

    # 5. Date-wise trend SQL aggregation
    date_rows = db.execute(
        text(
            f"""
            SELECT
              l.lecture_date,
              COUNT(DISTINCT l.lecture_id) AS total_lectures,
              COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS present_count,
              COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS absent_count,
              ROUND(
                CASE
                  WHEN COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) = 0 THEN 0.00
                  ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) * 100.0)
                       / COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id))
                END,
                2
              ) AS attendance_percentage
            {_FACT_FROM_SQL}
            WHERE {where_sql}
            GROUP BY l.lecture_date
            ORDER BY l.lecture_date ASC
            """
        ),
        params,
    ).mappings().all()
    date_wise = [
        AttendanceTrendPoint(
            lecture_date=row["lecture_date"],
            total_lectures=int(row["total_lectures"]),
            present_count=int(row["present_count"]),
            absent_count=int(row["absent_count"]),
            attendance_percentage=round(float(row["attendance_percentage"] or 0), 2),
        )
        for row in date_rows
    ]

    # 6. Below 75% (consistent with student_wise)
    below_75 = sorted(
        [row for row in student_wise if row.below_threshold],
        key=lambda r: (r.attendance_percentage, r.enrollment_no),
    )

    # 7. Lecture-wise summary using vw_lecture_attendance_summary
    lec_clauses = ["v.lecture_status = 'CLOSED'"]
    lec_params: dict[str, Any] = {}
    if academic_year_id is not None:
        lec_clauses.append("v.academic_year_id = :academic_year_id")
        lec_params["academic_year_id"] = academic_year_id
    if semester is not None:
        lec_clauses.append("v.semester = :semester")
        lec_params["semester"] = semester
    if section_id is not None:
        lec_clauses.append("v.section_id = :section_id")
        lec_params["section_id"] = section_id
    if division:
        lec_clauses.append("v.division = :division")
        lec_params["division"] = division.strip().upper()
    if subject_id is not None:
        lec_clauses.append("v.subject_id = :subject_id")
        lec_params["subject_id"] = subject_id
    if professor_id is not None:
        lec_clauses.append("v.professor_id = :professor_id")
        lec_params["professor_id"] = professor_id
    if date_from is not None:
        lec_clauses.append("v.lecture_date >= :date_from")
        lec_params["date_from"] = date_from
    if date_to is not None:
        lec_clauses.append("v.lecture_date <= :date_to")
        lec_params["date_to"] = date_to
    if student_id is not None:
        lec_clauses.append(
            """EXISTS (
              SELECT 1 FROM student_section_enrollments sse2
              WHERE sse2.student_id = :student_id
                AND sse2.section_id = v.section_id
                AND sse2.enrolled_from <= v.lecture_date
                AND (sse2.enrolled_to IS NULL OR sse2.enrolled_to >= v.lecture_date)
                AND sse2.enrollment_status <> 'DROPPED'
            )"""
        )
        lec_params["student_id"] = student_id

    lec_rows = db.execute(
        text(
            f"""
            SELECT v.*, l.closed_at
            FROM vw_lecture_attendance_summary v
            JOIN lectures l ON l.lecture_id = v.lecture_id
            WHERE {' AND '.join(lec_clauses)}
            ORDER BY v.lecture_date DESC, v.lecture_id DESC
            """
        ),
        lec_params,
    ).mappings().all()

    lecture_wise: list[LectureOut] = []
    for row in lec_rows:
        expected = int(row["expected_students"] or 0)
        present = int(row["present_count"] or 0)
        absent = max(0, expected - present)
        pct = round((present * 100.0) / expected, 2) if expected > 0 else 0.0
        lecture_wise.append(
            LectureOut(
                lecture_id=int(row["lecture_id"]),
                offering_id=int(row["offering_id"]),
                subject_id=int(row["subject_id"]),
                subject_code=row["subject_code"],
                subject_name=row["subject_name"],
                professor_id=int(row["professor_id"]),
                professor_name=row["professor_name"],
                section_id=int(row["section_id"]),
                academic_year_id=int(row["academic_year_id"]),
                year_label=row["year_label"],
                semester=int(row["semester"]),
                division=row["division"],
                lecture_number=int(row["lecture_number"]),
                lecture_date=row["lecture_date"],
                topic=row["topic"],
                status=row["lecture_status"],
                closed_at=row["closed_at"],
                expected_students=expected,
                present_count=present,
                absent_count=absent,
                attendance_percentage=pct,
            )
        )

    return AttendanceReportsResponse(
        student_wise=student_wise,
        subject_wise=subject_wise,
        semester_wise=semester_wise,
        division_wise=division_wise,
        date_wise=date_wise,
        below_75=below_75,
        lecture_wise=lecture_wise,
    )


def _aggregate_monthly_trend(date_wise: list[AttendanceTrendPoint]) -> list[MonthlyOverviewPoint]:
    """Aggregate closed-lecture date points into chronological monthly attendance series."""
    buckets: dict[tuple[int, int], dict[str, int]] = {}
    for pt in date_wise:
        ym = (pt.lecture_date.year, pt.lecture_date.month)
        b = buckets.setdefault(ym, {"present": 0, "absent": 0})
        b["present"] += int(pt.present_count or 0)
        b["absent"] += int(pt.absent_count or 0)

    points: list[MonthlyOverviewPoint] = []
    for yr, mo in sorted(buckets.keys()):
        pres = buckets[(yr, mo)]["present"]
        ab = buckets[(yr, mo)]["absent"]
        tot = pres + ab
        pct = round((pres * 100.0) / tot, 2) if tot > 0 else 0.0
        points.append(
            MonthlyOverviewPoint(
                month_key=f"{yr:04d}-{mo:02d}",
                month_label=date(yr, mo, 1).strftime("%b %Y"),
                present_count=pres,
                absent_count=ab,
                attendance_percentage=pct,
            )
        )
    return points


def get_admin_dashboard(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
) -> AdminDashboardResponse:
    stu_query = db.query(func.count(func.distinct(Student.student_id))).filter(Student.is_active == 1)
    if academic_year_id is not None or semester is not None or section_id is not None or division:
        stu_query = stu_query.join(Student.enrollments).join(StudentSectionEnrollment.section).filter(
            StudentSectionEnrollment.enrollment_status == "ACTIVE"
        )
        if academic_year_id is not None:
            stu_query = stu_query.filter(ClassSection.academic_year_id == academic_year_id)
        if semester is not None:
            stu_query = stu_query.filter(ClassSection.semester == semester)
        if section_id is not None:
            stu_query = stu_query.filter(ClassSection.section_id == section_id)
        if division:
            stu_query = stu_query.filter(ClassSection.division == division.strip().upper())
    total_students = int(stu_query.scalar() or 0)

    active_professors = int(
        db.query(func.count(Professor.professor_id)).filter(Professor.is_active == 1).scalar() or 0
    )

    sub_query = db.query(func.count(Subject.subject_id)).filter(Subject.is_active == 1)
    if semester is not None:
        sub_query = sub_query.filter(Subject.semester == semester)
    if subject_id is not None:
        sub_query = sub_query.filter(Subject.subject_id == subject_id)
    total_subjects = int(sub_query.scalar() or 0)

    all_lec_query = (
        db.query(Lecture)
        .join(Lecture.offering)
        .join(SubjectOffering.section)
        .options(
            joinedload(Lecture.offering).joinedload(SubjectOffering.subject),
            joinedload(Lecture.offering).joinedload(SubjectOffering.professor),
            joinedload(Lecture.offering)
            .joinedload(SubjectOffering.section)
            .joinedload(ClassSection.academic_year),
        )
    )
    if academic_year_id is not None:
        all_lec_query = all_lec_query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        all_lec_query = all_lec_query.filter(ClassSection.semester == semester)
    if section_id is not None:
        all_lec_query = all_lec_query.filter(SubjectOffering.section_id == section_id)
    if division:
        all_lec_query = all_lec_query.filter(ClassSection.division == division.strip().upper())
    if subject_id is not None:
        all_lec_query = all_lec_query.filter(SubjectOffering.subject_id == subject_id)

    all_lectures = all_lec_query.order_by(Lecture.lecture_date.desc(), Lecture.lecture_id.desc()).all()
    total_lectures = len(all_lectures)
    closed_lectures_cnt = sum(1 for l in all_lectures if l.status == "CLOSED")
    recent_lectures: list[LectureOut] = [serialize_lecture_out(db, l) for l in all_lectures[:8]]

    reports = build_attendance_reports(
        db=db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
    )

    present_students = sum(row.present_count for row in reports.date_wise)
    absent_students = sum(row.absent_count for row in reports.date_wise)
    total_marks = present_students + absent_students
    avg_att = round((present_students * 100.0) / total_marks, 2) if total_marks > 0 else 0.0

    div_query = (
        db.query(
            ClassSection.section_id,
            AcademicYear.year_label,
            ClassSection.semester,
            ClassSection.division,
            func.count(func.distinct(StudentSectionEnrollment.student_id)).label("cnt"),
        )
        .join(AcademicYear, AcademicYear.academic_year_id == ClassSection.academic_year_id)
        .outerjoin(
            StudentSectionEnrollment,
            (StudentSectionEnrollment.section_id == ClassSection.section_id)
            & (StudentSectionEnrollment.enrollment_status == "ACTIVE"),
        )
        .filter(ClassSection.is_active == 1)
    )
    if academic_year_id is not None:
        div_query = div_query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        div_query = div_query.filter(ClassSection.semester == semester)
    if section_id is not None:
        div_query = div_query.filter(ClassSection.section_id == section_id)
    if division:
        div_query = div_query.filter(ClassSection.division == division.strip().upper())

    div_rows = (
        div_query.group_by(
            ClassSection.section_id,
            AcademicYear.year_label,
            ClassSection.semester,
            ClassSection.division,
        )
        .order_by(AcademicYear.start_date.desc(), ClassSection.semester.asc(), ClassSection.division.asc())
        .all()
    )
    division_counts = [
        DivisionCountItem(
            section_id=r.section_id,
            year_label=r.year_label,
            semester=r.semester,
            division=r.division,
            student_count=int(r.cnt or 0),
        )
        for r in div_rows
    ]

    from app.services.extended_reports_service import compute_dashboard_alerts

    alerts = compute_dashboard_alerts(
        db=db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
    )

    return AdminDashboardResponse(
        total_students=total_students,
        active_professors=active_professors,
        total_subjects=total_subjects,
        total_classes=alerts["total_classes"],
        total_lectures=total_lectures,
        closed_lectures=closed_lectures_cnt,
        present_students=present_students,
        absent_students=absent_students,
        average_attendance=avg_att,
        today_attendance_percentage=alerts["today_attendance_percentage"],
        today_lectures_count=alerts["today_lectures_count"],
        students_below_75=len(reports.below_75),
        attendance_trend=reports.date_wise,
        semester_stats=reports.semester_wise,
        division_counts=division_counts,
        monthly_trend=_aggregate_monthly_trend(reports.date_wise),
        recent_lectures=recent_lectures,
        below_75_students=reports.below_75,
        students_no_records=alerts["students_no_records"],
        incomplete_classes=alerts["incomplete_classes"],
    )


def get_professor_dashboard(db: Session, professor_id: int) -> ProfessorDashboardResponse:
    offerings = get_professor_subjects(db, professor_id)
    unique_sections = {o.section_id for o in offerings}

    recent_lecs = (
        db.query(Lecture)
        .join(Lecture.offering)
        .options(
            joinedload(Lecture.offering).joinedload(SubjectOffering.subject),
            joinedload(Lecture.offering).joinedload(SubjectOffering.professor),
            joinedload(Lecture.offering)
            .joinedload(SubjectOffering.section)
            .joinedload(ClassSection.academic_year),
        )
        .filter(SubjectOffering.professor_id == professor_id)
        .order_by(Lecture.lecture_date.desc(), Lecture.lecture_id.desc())
        .all()
    )

    from app.services.extended_reports_service import compute_dashboard_alerts

    reports = build_attendance_reports(db=db, professor_id=professor_id)
    total_present = sum(r.present_count for r in reports.date_wise)
    total_absent = sum(r.absent_count for r in reports.date_wise)
    total_marks = total_present + total_absent
    avg_att = round((total_present * 100.0) / total_marks, 2) if total_marks > 0 else 0.0

    total_students = 0
    if unique_sections:
        total_students = int(
            db.query(func.count(func.distinct(StudentSectionEnrollment.student_id)))
            .join(Student, Student.student_id == StudentSectionEnrollment.student_id)
            .filter(
                StudentSectionEnrollment.section_id.in_(list(unique_sections)),
                StudentSectionEnrollment.enrollment_status == "ACTIVE",
                Student.is_active == 1,
            )
            .scalar()
            or 0
        )

    alerts = compute_dashboard_alerts(db=db, professor_id=professor_id)
    active_faculty = int(
        db.query(func.count(Professor.professor_id)).filter(Professor.is_active == 1).scalar() or 0
    )

    return ProfessorDashboardResponse(
        assigned_subjects_count=len({o.subject_id for o in offerings}),
        assigned_sections_count=len(unique_sections),
        active_professors=active_faculty,
        total_students=total_students,
        total_classes=alerts["total_classes"],
        total_lectures=len(recent_lecs),
        closed_lectures=sum(1 for l in recent_lecs if l.status == "CLOSED"),
        average_attendance=avg_att,
        today_attendance_percentage=alerts["today_attendance_percentage"],
        today_lectures_count=alerts["today_lectures_count"],
        present_students=total_present,
        absent_students=total_absent,
        students_below_75_count=len(reports.below_75),
        assigned_offerings=offerings,
        recent_sessions=[serialize_lecture_out(db, l) for l in recent_lecs[:8]],
        attendance_trend=reports.date_wise,
        monthly_trend=_aggregate_monthly_trend(reports.date_wise),
        semester_stats=reports.semester_wise,
        below_75_students=reports.below_75,
        students_no_records=alerts["students_no_records"],
        incomplete_classes=alerts["incomplete_classes"],
    )


def export_reports_csv(reports: AttendanceReportsResponse, report_type: str = "student_wise") -> str:
    """Serialize selected attendance report slice to CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "subject_wise":
        writer.writerow(["Subject Code", "Subject Name", "Semester", "Lectures", "Present", "Absent", "Attendance %"])
        for row in reports.subject_wise:
            writer.writerow([
                row.subject_code,
                row.subject_name,
                row.semester,
                row.total_lectures,
                row.present_count,
                row.absent_count,
                row.attendance_percentage,
            ])
    elif report_type == "semester_wise":
        writer.writerow(["Semester", "Students", "Lectures", "Attendance %"])
        for row in reports.semester_wise:
            writer.writerow([row.semester, row.total_students, row.total_lectures, row.attendance_percentage])
    elif report_type == "division_wise":
        writer.writerow(["Academic Year", "Semester", "Division", "Students", "Lectures", "Present", "Absent", "Attendance %"])
        for row in reports.division_wise:
            writer.writerow([
                row.year_label,
                row.semester,
                row.division,
                row.total_students,
                row.total_lectures,
                row.present_count,
                row.absent_count,
                row.attendance_percentage,
            ])
    elif report_type == "date_wise":
        writer.writerow(["Date", "Lectures", "Present", "Absent", "Attendance %"])
        for row in reports.date_wise:
            writer.writerow([
                row.lecture_date.isoformat(),
                row.total_lectures,
                row.present_count,
                row.absent_count,
                row.attendance_percentage,
            ])
    elif report_type == "below_75":
        writer.writerow(["Enrollment No", "Student Name", "Academic Year", "Semester", "Division", "Total Lectures", "Present", "Absent", "Attendance %"])
        for row in reports.below_75:
            writer.writerow([
                row.enrollment_no,
                row.student_name,
                row.year_label,
                row.semester,
                row.division,
                row.total_lectures,
                row.present_lectures,
                row.absent_lectures,
                row.attendance_percentage,
            ])
    else:
        writer.writerow(["Enrollment No", "Student Name", "Academic Year", "Semester", "Division", "Total Lectures", "Present", "Absent", "Attendance %", "Below 75%"])
        for row in reports.student_wise:
            writer.writerow([
                row.enrollment_no,
                row.student_name,
                row.year_label,
                row.semester,
                row.division,
                row.total_lectures,
                row.present_lectures,
                row.absent_lectures,
                row.attendance_percentage,
                "YES" if row.below_threshold else "NO",
            ])

    return buf.getvalue()
