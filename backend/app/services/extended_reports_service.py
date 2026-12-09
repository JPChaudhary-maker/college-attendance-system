"""Extended analytics, alerts, individual student reports, monthly reports, and filter context."""

from calendar import monthrange
import csv
from datetime import date
import io
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy import extract, func, or_, text
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicYear, ClassSection, Subject, SubjectOffering
from app.models.attendance import Attendance, Lecture
from app.models.student import Student, StudentSectionEnrollment
from app.models.user import Professor
from app.schemas.attendance import (
    AttendanceHistoryReportItem,
    AttendanceHistoryReportResponse,
    AttendanceTrendPoint,
    DepartmentSettingsResponse,
    FilterAcademicYear,
    FilterContextResponse,
    FilterOptionSection,
    FilterOptionStudent,
    FilterOptionSubject,
    IncompleteClassAlert,
    LectureOut,
    MonthlyDistributionBucket,
    MonthlyOverviewPoint,
    MonthlyReportResponse,
    MonthlyStudentReportRow,
    ProfessorMarkingHistoryOut,
    StudentAttendanceHistoryItem,
    StudentIndividualReportResponse,
    StudentIndividualSubjectRow,
    StudentMonthlyBreakdownRow,
    StudentMonthlyReportResponse,
    StudentNoRecordAlert,
    StudentReportInfo,
    SubjectDetailedReportResponse,
    SubjectStudentReportRow,
)
from app.services.attendance_service import (
    get_professor_subjects,
    list_global_audit_logs,
    serialize_lecture_out,
)
from app.services.report_service import (
    LOW_ATTENDANCE_THRESHOLD,
    _FACT_FROM_SQL,
    build_attendance_reports,
)

DEPARTMENT_NAME = "Computer Science & Engineering"
DEPARTMENT_CODE = "CSE"
INSTITUTION_TYPE = "Single-Department Academic Attendance System"


def get_available_months(
    db: Session,
    academic_year_id: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Return distinct (year, month, label) pairs present in recorded lectures."""
    query = (
        db.query(
            extract("year", Lecture.lecture_date).label("yr"),
            extract("month", Lecture.lecture_date).label("mo"),
        )
        .join(Lecture.offering)
        .join(SubjectOffering.section)
    )
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if professor_id is not None:
        query = query.filter(SubjectOffering.professor_id == professor_id)

    rows = (
        query.distinct()
        .order_by(
            extract("year", Lecture.lecture_date).desc(),
            extract("month", Lecture.lecture_date).desc(),
        )
        .all()
    )
    return [
        {
            "year": int(r.yr),
            "month": int(r.mo),
            "label": date(int(r.yr), int(r.mo), 1).strftime("%B %Y"),
        }
        for r in rows
        if r.yr is not None and r.mo is not None
    ]


def compute_dashboard_alerts(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> dict[str, Any]:
    """Compute real DB counts for classes, today's attendance, no-record students, and open lectures."""
    sec_query = db.query(func.count(func.distinct(ClassSection.section_id))).filter(
        ClassSection.is_active == 1
    )
    if professor_id is not None:
        sec_query = sec_query.join(
            SubjectOffering, SubjectOffering.section_id == ClassSection.section_id
        ).filter(
            SubjectOffering.professor_id == professor_id,
            SubjectOffering.is_active == 1,
        )
    if academic_year_id is not None:
        sec_query = sec_query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        sec_query = sec_query.filter(ClassSection.semester == semester)
    if section_id is not None:
        sec_query = sec_query.filter(ClassSection.section_id == section_id)
    if division:
        sec_query = sec_query.filter(ClassSection.division == division.strip().upper())
    total_classes = int(sec_query.scalar() or 0)

    # Today's attendance (strictly CURDATE() sessions)
    today_date = date.today()
    today_lec_q = (
        db.query(Lecture)
        .join(Lecture.offering)
        .join(SubjectOffering.section)
        .filter(Lecture.lecture_date == today_date)
    )
    if professor_id is not None:
        today_lec_q = today_lec_q.filter(SubjectOffering.professor_id == professor_id)
    if academic_year_id is not None:
        today_lec_q = today_lec_q.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        today_lec_q = today_lec_q.filter(ClassSection.semester == semester)
    if section_id is not None:
        today_lec_q = today_lec_q.filter(SubjectOffering.section_id == section_id)
    if division:
        today_lec_q = today_lec_q.filter(ClassSection.division == division.strip().upper())
    if subject_id is not None:
        today_lec_q = today_lec_q.filter(SubjectOffering.subject_id == subject_id)

    today_lecs = today_lec_q.all()
    today_lectures_count = len(today_lecs)
    if today_lectures_count > 0:
        today_present = 0
        today_total = 0
        for lec in today_lecs:
            ser = serialize_lecture_out(db, lec)
            today_present += ser.present_count
            today_total += ser.present_count + ser.absent_count
        today_pct = round((today_present * 100.0) / today_total, 2) if today_total > 0 else 0.0
    else:
        today_pct = 0.0

    # Active students with zero attendance records anywhere in `attendance`
    assigned_sec_ids: list[int] | None = None
    if professor_id is not None:
        assigned_sec_ids = [
            row[0]
            for row in db.query(SubjectOffering.section_id)
            .filter(
                SubjectOffering.professor_id == professor_id,
                SubjectOffering.is_active == 1,
            )
            .distinct()
            .all()
        ]

    if professor_id is not None and not assigned_sec_ids:
        no_rec_students_raw = []
    else:
        no_rec_id_q = (
            db.query(Student.student_id)
            .outerjoin(Attendance, Attendance.student_id == Student.student_id)
            .filter(Student.is_active == 1)
        )
        if (
            professor_id is not None
            or academic_year_id is not None
            or semester is not None
            or section_id is not None
            or division
        ):
            no_rec_id_q = (
                no_rec_id_q.join(Student.enrollments)
                .join(StudentSectionEnrollment.section)
                .filter(StudentSectionEnrollment.enrollment_status == "ACTIVE")
            )
            if professor_id is not None and assigned_sec_ids:
                no_rec_id_q = no_rec_id_q.filter(ClassSection.section_id.in_(assigned_sec_ids))
            if academic_year_id is not None:
                no_rec_id_q = no_rec_id_q.filter(ClassSection.academic_year_id == academic_year_id)
            if semester is not None:
                no_rec_id_q = no_rec_id_q.filter(ClassSection.semester == semester)
            if section_id is not None:
                no_rec_id_q = no_rec_id_q.filter(ClassSection.section_id == section_id)
            if division:
                no_rec_id_q = no_rec_id_q.filter(ClassSection.division == division.strip().upper())

        no_rec_ids = [
            row[0]
            for row in no_rec_id_q.group_by(Student.student_id)
            .having(func.count(Attendance.attendance_id) == 0)
            .all()
        ]
        if not no_rec_ids:
            no_rec_students_raw = []
        else:
            no_rec_students_raw = (
                db.query(Student)
                .options(
                    joinedload(Student.enrollments).joinedload(StudentSectionEnrollment.section)
                )
                .filter(Student.student_id.in_(no_rec_ids))
                .order_by(Student.enrollment_no.asc())
                .all()
            )

    students_no_records: list[StudentNoRecordAlert] = []
    for stu in no_rec_students_raw:
        active_enr = [e for e in stu.enrollments if e.enrollment_status == "ACTIVE"]
        latest_enr = (
            sorted(active_enr, key=lambda x: x.enrolled_from, reverse=True)[0]
            if active_enr
            else None
        )
        sec = latest_enr.section if latest_enr else None
        students_no_records.append(
            StudentNoRecordAlert(
                student_id=stu.student_id,
                enrollment_no=stu.enrollment_no,
                student_name=stu.full_name,
                semester=sec.semester if sec else None,
                division=sec.division if sec else None,
                roll_number=latest_enr.roll_number if latest_enr else None,
            )
        )

    # Incomplete classes: OPEN lectures or lectures missing full roster marks
    open_lec_q = (
        db.query(Lecture)
        .join(Lecture.offering)
        .join(SubjectOffering.section)
        .options(
            joinedload(Lecture.offering).joinedload(SubjectOffering.subject),
            joinedload(Lecture.offering).joinedload(SubjectOffering.professor),
            joinedload(Lecture.offering).joinedload(SubjectOffering.section),
        )
        .filter(Lecture.status == "OPEN")
    )
    if professor_id is not None:
        open_lec_q = open_lec_q.filter(SubjectOffering.professor_id == professor_id)
    if academic_year_id is not None:
        open_lec_q = open_lec_q.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        open_lec_q = open_lec_q.filter(ClassSection.semester == semester)
    if section_id is not None:
        open_lec_q = open_lec_q.filter(SubjectOffering.section_id == section_id)
    if division:
        open_lec_q = open_lec_q.filter(ClassSection.division == division.strip().upper())
    if subject_id is not None:
        open_lec_q = open_lec_q.filter(SubjectOffering.subject_id == subject_id)

    open_lectures = open_lec_q.order_by(Lecture.lecture_date.desc(), Lecture.lecture_id.desc()).all()
    marked_counts = {}
    if open_lectures:
        lec_ids = [l.lecture_id for l in open_lectures]
        cnt_rows = (
            db.query(Attendance.lecture_id, func.count(Attendance.attendance_id))
            .filter(Attendance.lecture_id.in_(lec_ids))
            .group_by(Attendance.lecture_id)
            .all()
        )
        marked_counts = {lid: int(cnt) for lid, cnt in cnt_rows}

    incomplete_classes: list[IncompleteClassAlert] = []
    for lec in open_lectures:
        ser = serialize_lecture_out(db, lec)
        incomplete_classes.append(
            IncompleteClassAlert(
                lecture_id=lec.lecture_id,
                lecture_number=lec.lecture_number,
                lecture_date=lec.lecture_date,
                subject_code=ser.subject_code,
                subject_name=ser.subject_name,
                semester=ser.semester,
                division=ser.division,
                professor_name=ser.professor_name,
                expected_students=ser.expected_students,
                marked_students=marked_counts.get(lec.lecture_id, 0),
                status=lec.status,
            )
        )

    return {
        "total_classes": total_classes,
        "today_attendance_percentage": today_pct,
        "today_lectures_count": today_lectures_count,
        "students_no_records": students_no_records,
        "incomplete_classes": incomplete_classes,
    }


def get_student_individual_report(
    db: Session,
    student_id: int,
    academic_year_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> StudentIndividualReportResponse:
    """Build detailed individual attendance report for one student across subjects and months."""
    student = (
        db.query(Student)
        .options(
            joinedload(Student.enrollments)
            .joinedload(StudentSectionEnrollment.section)
            .joinedload(ClassSection.academic_year)
        )
        .filter(Student.student_id == student_id)
        .first()
    )
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    if professor_id is not None:
        student_sec_ids = {
            e.section_id for e in student.enrollments if e.enrollment_status != "DROPPED"
        }
        has_shared_section = False
        if student_sec_ids:
            shared = (
                db.query(SubjectOffering.offering_id)
                .filter(
                    SubjectOffering.professor_id == professor_id,
                    SubjectOffering.is_active == 1,
                    SubjectOffering.section_id.in_(list(student_sec_ids)),
                )
                .first()
            )
            has_shared_section = shared is not None
        if not has_shared_section:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to any class section containing this student.",
            )

    active_enr = [e for e in student.enrollments if e.enrollment_status == "ACTIVE"]
    latest_enr = (
        sorted(active_enr, key=lambda x: x.enrolled_from, reverse=True)[0]
        if active_enr
        else (
            sorted(student.enrollments, key=lambda x: x.enrolled_from, reverse=True)[0]
            if student.enrollments
            else None
        )
    )
    latest_sec = latest_enr.section if latest_enr else None

    year_label: Optional[str] = None
    if academic_year_id is not None:
        ay = db.get(AcademicYear, academic_year_id)
        if ay:
            year_label = ay.year_label
    elif latest_sec and latest_sec.academic_year:
        year_label = latest_sec.academic_year.year_label

    # Query all closed lectures historically matching this student's enrollments
    lecs_q = (
        db.query(Lecture, SubjectOffering, Subject, Professor, ClassSection)
        .join(SubjectOffering, SubjectOffering.offering_id == Lecture.offering_id)
        .join(Subject, Subject.subject_id == SubjectOffering.subject_id)
        .join(Professor, Professor.professor_id == SubjectOffering.professor_id)
        .join(ClassSection, ClassSection.section_id == SubjectOffering.section_id)
        .filter(Lecture.status == "CLOSED")
    )
    if academic_year_id is not None:
        lecs_q = lecs_q.filter(ClassSection.academic_year_id == academic_year_id)
    if professor_id is not None:
        lecs_q = lecs_q.filter(SubjectOffering.professor_id == professor_id)

    all_closed = lecs_q.order_by(Lecture.lecture_date.desc(), Lecture.lecture_number.desc()).all()

    att_rows = db.query(Attendance).filter(Attendance.student_id == student_id).all()
    att_by_lec = {r.lecture_id: r for r in att_rows}

    enrolled_lectures: list[tuple[Lecture, SubjectOffering, Subject, Professor, ClassSection]] = []
    seen_lec_ids: set[int] = set()
    for lec, off, sub, prof, sec in all_closed:
        if lec.lecture_id in seen_lec_ids:
            continue
        was_enrolled = any(
            e.section_id == sec.section_id
            and e.enrollment_status != "DROPPED"
            and e.enrolled_from <= lec.lecture_date
            and (e.enrolled_to is None or e.enrolled_to >= lec.lecture_date)
            for e in student.enrollments
        )
        if was_enrolled and (bool(student.is_active) or lec.lecture_id in att_by_lec):
            seen_lec_ids.add(lec.lecture_id)
            enrolled_lectures.append((lec, off, sub, prof, sec))

    # Monthly breakdown spans the selected academic year / faculty scope (before month filter)
    month_buckets: dict[tuple[int, int], dict[str, int]] = {}
    avail_months_set: set[tuple[int, int]] = set()
    for lec, _off, _sub, _prof, _sec in enrolled_lectures:
        ym = (lec.lecture_date.year, lec.lecture_date.month)
        avail_months_set.add(ym)
        bucket = month_buckets.setdefault(ym, {"total": 0, "present": 0})
        bucket["total"] += 1
        att = att_by_lec.get(lec.lecture_id)
        if att is not None and att.status == "PRESENT":
            bucket["present"] += 1

    monthly_breakdown: list[StudentMonthlyBreakdownRow] = []
    for yr_k, mo_k in sorted(month_buckets.keys()):
        tot = month_buckets[(yr_k, mo_k)]["total"]
        pres = month_buckets[(yr_k, mo_k)]["present"]
        ab = max(0, tot - pres)
        pct = round((pres * 100.0) / tot, 2) if tot > 0 else 0.0
        monthly_breakdown.append(
            StudentMonthlyBreakdownRow(
                year=yr_k,
                month=mo_k,
                month_key=f"{yr_k:04d}-{mo_k:02d}",
                month_label=date(yr_k, mo_k, 1).strftime("%b %Y"),
                total_lectures=tot,
                present_count=pres,
                absent_count=ab,
                attendance_percentage=pct,
            )
        )

    # Apply optional (year, month) filter for summary, subject_wise, and history
    filtered_lectures = []
    for row in enrolled_lectures:
        lec = row[0]
        if year is not None and lec.lecture_date.year != year:
            continue
        if month is not None and lec.lecture_date.month != month:
            continue
        filtered_lectures.append(row)

    sub_buckets: dict[int, dict[str, Any]] = {}
    history: list[StudentAttendanceHistoryItem] = []
    total_conducted = len(filtered_lectures)
    total_present = 0

    for lec, _off, sub, prof, _sec in filtered_lectures:
        att = att_by_lec.get(lec.lecture_id)
        is_present = att is not None and att.status == "PRESENT"
        eff_status = att.status if att is not None else "ABSENT"
        if is_present:
            total_present += 1

        sb = sub_buckets.setdefault(
            sub.subject_id,
            {
                "subject_id": sub.subject_id,
                "subject_code": sub.subject_code,
                "subject_name": sub.subject_name,
                "total": 0,
                "present": 0,
            },
        )
        sb["total"] += 1
        if is_present:
            sb["present"] += 1

        history.append(
            StudentAttendanceHistoryItem(
                attendance_id=att.attendance_id if att else None,
                lecture_id=lec.lecture_id,
                lecture_date=lec.lecture_date,
                lecture_number=lec.lecture_number,
                subject_code=sub.subject_code,
                subject_name=sub.subject_name,
                topic=lec.topic,
                professor_name=prof.full_name,
                status=eff_status,
                remarks=att.remarks if att else "Unmarked in closed session",
                marked_at=att.marked_at if att else None,
            )
        )

    subject_wise: list[StudentIndividualSubjectRow] = []
    for item in sorted(sub_buckets.values(), key=lambda x: x["subject_code"]):
        tot = item["total"]
        pres = item["present"]
        ab = max(0, tot - pres)
        pct = round((pres * 100.0) / tot, 2) if tot > 0 else 0.0
        subject_wise.append(
            StudentIndividualSubjectRow(
                subject_id=item["subject_id"],
                subject_code=item["subject_code"],
                subject_name=item["subject_name"],
                total_lectures=tot,
                present_count=pres,
                absent_count=ab,
                attendance_percentage=pct,
            )
        )

    total_absent = max(0, total_conducted - total_present)
    overall_pct = round((total_present * 100.0) / total_conducted, 2) if total_conducted > 0 else 0.0
    has_no_records = total_conducted == 0
    has_shortage = total_conducted > 0 and overall_pct < LOW_ATTENDANCE_THRESHOLD

    available_months = [
        {
            "year": yr_k,
            "month": mo_k,
            "label": date(yr_k, mo_k, 1).strftime("%B %Y"),
        }
        for yr_k, mo_k in sorted(avail_months_set, reverse=True)
    ]

    return StudentIndividualReportResponse(
        student=StudentReportInfo(
            student_id=student.student_id,
            enrollment_no=student.enrollment_no,
            full_name=student.full_name,
            email=student.email,
            phone=student.phone,
            department_name=DEPARTMENT_NAME,
            year_label=year_label,
            semester=latest_sec.semester if latest_sec else None,
            division=latest_sec.division if latest_sec else None,
            roll_number=latest_enr.roll_number if latest_enr else None,
            is_active=bool(student.is_active),
        ),
        department_name=DEPARTMENT_NAME,
        academic_year_id=academic_year_id,
        year_label=year_label,
        selected_year=year,
        selected_month=month,
        total_lectures_conducted=total_conducted,
        total_present=total_present,
        total_absent=total_absent,
        overall_attendance_percentage=overall_pct,
        has_shortage=has_shortage,
        has_no_records=has_no_records,
        subject_wise=subject_wise,
        monthly_breakdown=monthly_breakdown,
        history=history,
        available_months=available_months,
    )


def export_student_individual_csv(report: StudentIndividualReportResponse) -> str:
    """Serialize individual student attendance report to downloadable CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Department", report.department_name])
    writer.writerow(["Student Name", report.student.full_name])
    writer.writerow(["Enrollment No", report.student.enrollment_no])
    writer.writerow(["Semester", report.student.semester or "N/A"])
    writer.writerow(["Division", report.student.division or "N/A"])
    writer.writerow(["Academic Year", report.year_label or "All Years"])
    writer.writerow(
        [
            "Summary",
            f"Conducted={report.total_lectures_conducted}",
            f"Present={report.total_present}",
            f"Absent={report.total_absent}",
            f"Percentage={report.overall_attendance_percentage:.2f}%",
        ]
    )
    writer.writerow([])
    writer.writerow(["Subject Code", "Subject Name", "Total Lectures", "Present", "Absent", "Attendance %"])
    for row in report.subject_wise:
        writer.writerow(
            [
                row.subject_code,
                row.subject_name,
                row.total_lectures,
                row.present_count,
                row.absent_count,
                f"{row.attendance_percentage:.2f}%",
            ]
        )
    writer.writerow([])
    writer.writerow(["Date", "Lecture No", "Subject Code", "Subject Name", "Topic", "Faculty", "Status", "Remarks"])
    for item in report.history:
        writer.writerow(
            [
                item.lecture_date.isoformat(),
                item.lecture_number,
                item.subject_code,
                item.subject_name,
                item.topic,
                item.professor_name,
                item.status,
                item.remarks or "",
            ]
        )
    return buf.getvalue()


def _classify_report_status(pct: float, total_lectures: int = 1) -> str:
    if total_lectures <= 0:
        return "No Records"
    if pct >= 90.0:
        return "Excellent"
    if pct >= 75.0:
        return "Good"
    return "Shortage"


def _build_distribution_buckets(rows: list[Any]) -> list[MonthlyDistributionBucket]:
    """Compute Excellent / Good / Shortage distribution matching exact student_rows total."""
    total_students = len(rows)
    excellent_cnt = sum(1 for r in rows if not r.has_no_records and r.attendance_percentage >= 90.0)
    good_cnt = sum(
        1 for r in rows if not r.has_no_records and 75.0 <= r.attendance_percentage < 90.0
    )
    shortage_cnt = sum(1 for r in rows if not r.has_no_records and r.attendance_percentage < 75.0)
    no_rec_cnt = sum(1 for r in rows if r.has_no_records)

    buckets = [
        MonthlyDistributionBucket(
            key="EXCELLENT",
            label="Excellent (>=90%)",
            count=excellent_cnt,
            percentage=round((excellent_cnt * 100.0) / total_students, 2) if total_students > 0 else 0.0,
        ),
        MonthlyDistributionBucket(
            key="GOOD",
            label="Good (75%-89.9%)",
            count=good_cnt,
            percentage=round((good_cnt * 100.0) / total_students, 2) if total_students > 0 else 0.0,
        ),
        MonthlyDistributionBucket(
            key="SHORTAGE",
            label="Shortage (<75%)",
            count=shortage_cnt,
            percentage=round((shortage_cnt * 100.0) / total_students, 2) if total_students > 0 else 0.0,
        ),
    ]
    if no_rec_cnt > 0:
        buckets.append(
            MonthlyDistributionBucket(
                key="NO_RECORDS",
                label="No Records",
                count=no_rec_cnt,
                percentage=round((no_rec_cnt * 100.0) / total_students, 2) if total_students > 0 else 0.0,
            )
        )
    return buckets


def _query_enrolled_students_for_scope(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
    period_start: Optional[date] = None,
    period_end: Optional[date] = None,
) -> list[dict[str, Any]]:
    """Return active students enrolled in matching section/offering scope so zero-lecture students appear cleanly."""
    q = (
        db.query(
            Student.student_id,
            Student.enrollment_no,
            Student.full_name,
            ClassSection.semester,
            ClassSection.division,
        )
        .join(StudentSectionEnrollment, StudentSectionEnrollment.student_id == Student.student_id)
        .join(ClassSection, ClassSection.section_id == StudentSectionEnrollment.section_id)
        .filter(
            Student.is_active == 1,
            ClassSection.is_active == 1,
            StudentSectionEnrollment.enrollment_status != "DROPPED",
        )
    )
    if period_start is not None and period_end is not None:
        q = q.filter(
            StudentSectionEnrollment.enrolled_from <= period_end,
            or_(
                StudentSectionEnrollment.enrolled_to.is_(None),
                StudentSectionEnrollment.enrolled_to >= period_start,
            ),
        )
    else:
        q = q.filter(StudentSectionEnrollment.enrollment_status == "ACTIVE")

    if subject_id is not None or professor_id is not None:
        q = q.join(SubjectOffering, SubjectOffering.section_id == ClassSection.section_id).filter(
            SubjectOffering.is_active == 1
        )
        if subject_id is not None:
            q = q.filter(SubjectOffering.subject_id == subject_id)
        if professor_id is not None:
            q = q.filter(SubjectOffering.professor_id == professor_id)

    if academic_year_id is not None:
        q = q.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        q = q.filter(ClassSection.semester == semester)
    if division:
        q = q.filter(ClassSection.division == division.strip().upper())

    rows = (
        q.distinct()
        .order_by(ClassSection.semester.asc(), ClassSection.division.asc(), Student.enrollment_no.asc())
        .all()
    )
    return [
        {
            "student_id": int(r.student_id),
            "enrollment_no": r.enrollment_no,
            "student_name": r.full_name,
            "semester": int(r.semester),
            "division": r.division,
        }
        for r in rows
    ]


def _query_monthly_overview_series(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> list[MonthlyOverviewPoint]:
    """Query month-by-month closed-lecture attendance overview across matching academic scope."""
    clauses = ["l.status = 'CLOSED'", "(st.is_active = 1 OR a.attendance_id IS NOT NULL)"]
    params: dict[str, Any] = {}
    if academic_year_id is not None:
        clauses.append("cs.academic_year_id = :academic_year_id")
        params["academic_year_id"] = academic_year_id
    if semester is not None:
        clauses.append("cs.semester = :semester")
        params["semester"] = semester
    if division:
        clauses.append("cs.division = :division")
        params["division"] = division.strip().upper()
    if subject_id is not None:
        clauses.append("so.subject_id = :subject_id")
        params["subject_id"] = subject_id
    if professor_id is not None:
        clauses.append("so.professor_id = :professor_id")
        params["professor_id"] = professor_id

    rows = db.execute(
        text(
            f"""
            SELECT
              YEAR(l.lecture_date) AS yr,
              MONTH(l.lecture_date) AS mo,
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
            WHERE {' AND '.join(clauses)}
            GROUP BY YEAR(l.lecture_date), MONTH(l.lecture_date)
            ORDER BY yr ASC, mo ASC
            """
        ),
        params,
    ).mappings().all()

    return [
        MonthlyOverviewPoint(
            month_key=f"{int(r['yr']):04d}-{int(r['mo']):02d}",
            month_label=date(int(r["yr"]), int(r["mo"]), 1).strftime("%b %Y"),
            present_count=int(r["present_count"] or 0),
            absent_count=int(r["absent_count"] or 0),
            attendance_percentage=round(float(r["attendance_percentage"] or 0), 2),
        )
        for r in rows
    ]


def get_student_monthly_report(
    db: Session,
    student_id: int,
    academic_year_id: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> StudentMonthlyReportResponse:
    """Return individual student's chronological monthly attendance breakdown."""
    full_rep = get_student_individual_report(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        professor_id=professor_id,
    )
    return StudentMonthlyReportResponse(
        student=full_rep.student,
        department_name=full_rep.department_name,
        academic_year_id=full_rep.academic_year_id,
        year_label=full_rep.year_label,
        total_months=len(full_rep.monthly_breakdown),
        overall_attendance_percentage=full_rep.overall_attendance_percentage,
        monthly_breakdown=full_rep.monthly_breakdown,
    )


def get_monthly_attendance_report(
    db: Session,
    year: int,
    month: int,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    professor_id: Optional[int] = None,
) -> MonthlyReportResponse:
    """Compute monthly attendance stats, student table, shortage list, and charts strictly from selected month."""
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])
    month_label = first_day.strftime("%B %Y")

    reports = build_attendance_reports(
        db=db,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        professor_id=professor_id,
        date_from=first_day,
        date_to=last_day,
    )

    open_q = (
        db.query(func.count(Lecture.lecture_id))
        .join(Lecture.offering)
        .join(SubjectOffering.section)
        .filter(
            Lecture.status == "OPEN",
            Lecture.lecture_date >= first_day,
            Lecture.lecture_date <= last_day,
        )
    )
    if academic_year_id is not None:
        open_q = open_q.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        open_q = open_q.filter(ClassSection.semester == semester)
    if division:
        open_q = open_q.filter(ClassSection.division == division.strip().upper())
    if subject_id is not None:
        open_q = open_q.filter(SubjectOffering.subject_id == subject_id)
    if professor_id is not None:
        open_q = open_q.filter(SubjectOffering.professor_id == professor_id)
    open_lectures_count = int(open_q.scalar() or 0)

    student_rows: list[MonthlyStudentReportRow] = []
    seen_student_section: set[tuple[int, int, str]] = set()

    for row in reports.student_wise:
        status_label = _classify_report_status(row.attendance_percentage, row.total_lectures)
        seen_student_section.add((row.student_id, row.semester, row.division))
        student_rows.append(
            MonthlyStudentReportRow(
                student_id=row.student_id,
                enrollment_no=row.enrollment_no,
                student_name=row.student_name,
                semester=row.semester,
                division=row.division,
                total_lectures=row.total_lectures,
                present_lectures=row.present_lectures,
                absent_lectures=row.absent_lectures,
                attendance_percentage=row.attendance_percentage,
                status=status_label,
                has_no_records=row.total_lectures == 0,
            )
        )

    # Ensure active students enrolled in selected semester/division with 0 lectures in this month still appear cleanly
    enrolled_scope = _query_enrolled_students_for_scope(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        professor_id=professor_id,
        period_start=first_day,
        period_end=last_day,
    )
    for stu in enrolled_scope:
        key = (stu["student_id"], stu["semester"], stu["division"])
        if key in seen_student_section:
            continue
        seen_student_section.add(key)
        student_rows.append(
            MonthlyStudentReportRow(
                student_id=stu["student_id"],
                enrollment_no=stu["enrollment_no"],
                student_name=stu["student_name"],
                semester=stu["semester"],
                division=stu["division"],
                total_lectures=0,
                present_lectures=0,
                absent_lectures=0,
                attendance_percentage=0.0,
                status="No Records",
                has_no_records=True,
            )
        )

    student_rows.sort(key=lambda r: (r.semester, r.division, r.enrollment_no))
    total_students = len(student_rows)
    shortage_students = sorted(
        [
            r
            for r in student_rows
            if not r.has_no_records and r.attendance_percentage < LOW_ATTENDANCE_THRESHOLD
        ],
        key=lambda r: (r.attendance_percentage, r.enrollment_no),
    )
    distribution = _build_distribution_buckets(student_rows)

    present_count = sum(d.present_count for d in reports.date_wise)
    absent_count = sum(d.absent_count for d in reports.date_wise)
    total_entries = present_count + absent_count
    avg_pct = round((present_count * 100.0) / total_entries, 2) if total_entries > 0 else 0.0

    monthly_overview = _query_monthly_overview_series(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        professor_id=professor_id,
    )

    return MonthlyReportResponse(
        academic_year_id=academic_year_id,
        year=year,
        month=month,
        month_label=month_label,
        semester=semester,
        division=division.strip().upper() if division else None,
        subject_id=subject_id,
        total_students=total_students,
        total_working_lectures=len(reports.lecture_wise),
        open_lectures_count=open_lectures_count,
        total_attendance_entries=total_entries,
        present_count=present_count,
        absent_count=absent_count,
        average_attendance_percentage=avg_pct,
        students_below_75_count=len(shortage_students),
        student_rows=student_rows,
        shortage_students=shortage_students,
        daily_trend=reports.date_wise,
        subject_comparison=reports.subject_wise,
        distribution=distribution,
        monthly_overview=monthly_overview,
        available_months=get_available_months(db, academic_year_id=academic_year_id, professor_id=professor_id),
    )


def get_subject_detailed_report(
    db: Session,
    subject_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    professor_id: Optional[int] = None,
) -> SubjectDetailedReportResponse:
    """Generate student-wise attendance breakdown and trends for one selected subject."""
    if subject_id is None:
        sub_q = db.query(Subject).filter(Subject.is_active == 1)
        if professor_id is not None:
            sub_q = sub_q.join(SubjectOffering, SubjectOffering.subject_id == Subject.subject_id).filter(
                SubjectOffering.professor_id == professor_id,
                SubjectOffering.is_active == 1,
            )
        if semester is not None:
            sub_q = sub_q.filter(Subject.semester == semester)
        subject = sub_q.order_by(Subject.semester.asc(), Subject.subject_code.asc()).first()
        if not subject:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No matching active subjects found.",
            )
    else:
        subject = db.get(Subject, subject_id)
        if not subject:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    if professor_id is not None:
        assigned = (
            db.query(SubjectOffering.offering_id)
            .filter(
                SubjectOffering.subject_id == subject.subject_id,
                SubjectOffering.professor_id == professor_id,
                SubjectOffering.is_active == 1,
            )
            .first()
        )
        if not assigned:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not assigned to this subject.",
            )

    period_start = date_from
    period_end = date_to
    month_label: Optional[str] = None
    if year is not None and month is not None and period_start is None and period_end is None:
        period_start = date(year, month, 1)
        period_end = date(year, month, monthrange(year, month)[1])
        month_label = period_start.strftime("%B %Y")
    elif year is not None and period_start is None and period_end is None:
        period_start = date(year, 1, 1)
        period_end = date(year, 12, 31)
        month_label = str(year)

    ay_obj = db.get(AcademicYear, academic_year_id) if academic_year_id is not None else None

    fac_q = (
        db.query(Professor.full_name)
        .join(SubjectOffering, SubjectOffering.professor_id == Professor.professor_id)
        .join(ClassSection, ClassSection.section_id == SubjectOffering.section_id)
        .filter(
            SubjectOffering.subject_id == subject.subject_id,
            SubjectOffering.is_active == 1,
        )
    )
    if academic_year_id is not None:
        fac_q = fac_q.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        fac_q = fac_q.filter(ClassSection.semester == semester)
    if division:
        fac_q = fac_q.filter(ClassSection.division == division.strip().upper())
    if professor_id is not None:
        fac_q = fac_q.filter(SubjectOffering.professor_id == professor_id)
    faculty_names = sorted({r[0] for r in fac_q.all()})

    clauses = [
        "l.status = 'CLOSED'",
        "so.subject_id = :subject_id",
        "(st.is_active = 1 OR a.attendance_id IS NOT NULL)",
    ]
    params: dict[str, Any] = {"subject_id": subject.subject_id}
    if academic_year_id is not None:
        clauses.append("cs.academic_year_id = :academic_year_id")
        params["academic_year_id"] = academic_year_id
    if semester is not None:
        clauses.append("cs.semester = :semester")
        params["semester"] = semester
    if division:
        clauses.append("cs.division = :division")
        params["division"] = division.strip().upper()
    if professor_id is not None:
        clauses.append("so.professor_id = :professor_id")
        params["professor_id"] = professor_id
    if period_start is not None:
        clauses.append("l.lecture_date >= :period_start")
        params["period_start"] = period_start
    if period_end is not None:
        clauses.append("l.lecture_date <= :period_end")
        params["period_end"] = period_end

    where_sql = " AND ".join(clauses)

    stu_rows = db.execute(
        text(
            f"""
            SELECT
              st.student_id,
              st.enrollment_no,
              st.full_name AS student_name,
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
            GROUP BY st.student_id, st.enrollment_no, st.full_name, cs.semester, cs.division
            ORDER BY cs.semester ASC, cs.division ASC, st.enrollment_no ASC
            """
        ),
        params,
    ).mappings().all()

    student_rows: list[SubjectStudentReportRow] = []
    seen_keys: set[tuple[int, int, str]] = set()
    for row in stu_rows:
        tot = int(row["total_lectures"] or 0)
        pres = int(row["present_lectures"] or 0)
        ab = max(0, tot - pres)
        pct = round(float(row["attendance_percentage"] or 0), 2)
        seen_keys.add((int(row["student_id"]), int(row["semester"]), row["division"]))
        student_rows.append(
            SubjectStudentReportRow(
                student_id=int(row["student_id"]),
                enrollment_no=row["enrollment_no"],
                student_name=row["student_name"],
                semester=int(row["semester"]),
                division=row["division"],
                total_lectures=tot,
                present_lectures=pres,
                absent_lectures=ab,
                attendance_percentage=pct,
                status=_classify_report_status(pct, tot),
                has_no_records=tot == 0,
            )
        )

    # Also include active enrolled students for this subject scope who have zero closed lectures
    enrolled_scope = _query_enrolled_students_for_scope(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject.subject_id,
        professor_id=professor_id,
        period_start=period_start,
        period_end=period_end,
    )
    for stu in enrolled_scope:
        key = (stu["student_id"], stu["semester"], stu["division"])
        if key in seen_keys:
            continue
        seen_keys.add(key)
        student_rows.append(
            SubjectStudentReportRow(
                student_id=stu["student_id"],
                enrollment_no=stu["enrollment_no"],
                student_name=stu["student_name"],
                semester=stu["semester"],
                division=stu["division"],
                total_lectures=0,
                present_lectures=0,
                absent_lectures=0,
                attendance_percentage=0.0,
                status="No Records",
                has_no_records=True,
            )
        )

    student_rows.sort(key=lambda r: (r.semester, r.division, r.enrollment_no))

    trend_rows = db.execute(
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

    daily_trend = [
        AttendanceTrendPoint(
            lecture_date=r["lecture_date"],
            total_lectures=int(r["total_lectures"] or 0),
            present_count=int(r["present_count"] or 0),
            absent_count=int(r["absent_count"] or 0),
            attendance_percentage=round(float(r["attendance_percentage"] or 0), 2),
        )
        for r in trend_rows
    ]

    total_lectures = sum(d.total_lectures for d in daily_trend)
    present_count = sum(d.present_count for d in daily_trend)
    absent_count = sum(d.absent_count for d in daily_trend)
    total_marks = present_count + absent_count
    avg_pct = round((present_count * 100.0) / total_marks, 2) if total_marks > 0 else 0.0

    shortage_students = sorted(
        [
            r
            for r in student_rows
            if not r.has_no_records and r.attendance_percentage < LOW_ATTENDANCE_THRESHOLD
        ],
        key=lambda r: (r.attendance_percentage, r.enrollment_no),
    )

    return SubjectDetailedReportResponse(
        subject_id=subject.subject_id,
        subject_code=subject.subject_code,
        subject_name=subject.subject_name,
        semester=subject.semester,
        academic_year_id=academic_year_id,
        year_label=ay_obj.year_label if ay_obj else None,
        division=division.strip().upper() if division else None,
        year=year,
        month=month,
        month_label=month_label,
        faculty_names=faculty_names,
        total_lectures=total_lectures,
        total_students=len(student_rows),
        present_count=present_count,
        absent_count=absent_count,
        average_attendance_percentage=avg_pct,
        students_below_75_count=len(shortage_students),
        student_rows=student_rows,
        shortage_students=shortage_students,
        daily_trend=daily_trend,
        distribution=_build_distribution_buckets(student_rows),
    )


def get_attendance_history_report(
    db: Session,
    student_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    attendance_status: Optional[str] = None,
    search: Optional[str] = None,
    professor_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 25,
) -> AttendanceHistoryReportResponse:
    """Return paginated session-by-session attendance history for closed lectures matching filters."""
    clauses = ["l.status = 'CLOSED'", "(st.is_active = 1 OR a.attendance_id IS NOT NULL)"]
    params: dict[str, Any] = {}

    if student_id is not None:
        clauses.append("st.student_id = :student_id")
        params["student_id"] = student_id
    if academic_year_id is not None:
        clauses.append("cs.academic_year_id = :academic_year_id")
        params["academic_year_id"] = academic_year_id
    if semester is not None:
        clauses.append("cs.semester = :semester")
        params["semester"] = semester
    if division:
        clauses.append("cs.division = :division")
        params["division"] = division.strip().upper()
    if subject_id is not None:
        clauses.append("so.subject_id = :subject_id")
        params["subject_id"] = subject_id
    if professor_id is not None:
        clauses.append("so.professor_id = :professor_id")
        params["professor_id"] = professor_id
    if year is not None:
        clauses.append("YEAR(l.lecture_date) = :yr")
        params["yr"] = year
    if month is not None:
        clauses.append("MONTH(l.lecture_date) = :mo")
        params["mo"] = month
    if date_from is not None:
        clauses.append("l.lecture_date >= :date_from")
        params["date_from"] = date_from
    if date_to is not None:
        clauses.append("l.lecture_date <= :date_to")
        params["date_to"] = date_to
    if attendance_status in {"PRESENT", "ABSENT"}:
        if attendance_status == "PRESENT":
            clauses.append("a.status = 'PRESENT'")
        else:
            clauses.append("(a.status = 'ABSENT' OR a.attendance_id IS NULL)")
    if search and search.strip():
        clauses.append(
            "(st.enrollment_no LIKE :term OR st.full_name LIKE :term OR sub.subject_code LIKE :term OR sub.subject_name LIKE :term OR l.topic LIKE :term)"
        )
        params["term"] = f"%{search.strip()}%"

    where_sql = " AND ".join(clauses)
    base_from = f"{_FACT_FROM_SQL}\nJOIN professors p ON p.professor_id = so.professor_id"

    agg = db.execute(
        text(
            f"""
            SELECT
              COUNT(*) AS total_rows,
              SUM(CASE WHEN a.status = 'PRESENT' THEN 1 ELSE 0 END) AS present_cnt,
              SUM(CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN 1 ELSE 0 END) AS absent_cnt
            {base_from}
            WHERE {where_sql}
            """
        ),
        params,
    ).mappings().first()

    total = int(agg["total_rows"] or 0) if agg else 0
    present_cnt = int(agg["present_cnt"] or 0) if agg else 0
    absent_cnt = int(agg["absent_cnt"] or 0) if agg else 0

    limit = max(1, min(page_size, 500))
    offset = max(0, (page - 1) * limit)
    rows = db.execute(
        text(
            f"""
            SELECT
              l.lecture_id,
              l.lecture_date,
              l.lecture_number,
              sub.subject_id,
              sub.subject_code,
              sub.subject_name,
              l.topic,
              p.full_name AS professor_name,
              cs.academic_year_id,
              ay.year_label,
              cs.semester,
              cs.division,
              st.student_id,
              st.enrollment_no,
              st.full_name AS student_name,
              COALESCE(a.status, 'ABSENT') AS eff_status,
              a.remarks
            {base_from}
            WHERE {where_sql}
            ORDER BY l.lecture_date DESC, l.lecture_id DESC, st.enrollment_no ASC
            LIMIT :limit_rows OFFSET :offset_rows
            """
        ),
        {**params, "limit_rows": limit, "offset_rows": offset},
    ).mappings().all()

    items = [
        AttendanceHistoryReportItem(
            lecture_id=int(r["lecture_id"]),
            lecture_date=r["lecture_date"],
            lecture_number=int(r["lecture_number"]),
            subject_id=int(r["subject_id"]),
            subject_code=r["subject_code"],
            subject_name=r["subject_name"],
            topic=r["topic"],
            professor_name=r["professor_name"],
            academic_year_id=int(r["academic_year_id"]),
            year_label=r["year_label"],
            semester=int(r["semester"]),
            division=r["division"],
            student_id=int(r["student_id"]),
            enrollment_no=r["enrollment_no"],
            student_name=r["student_name"],
            status=r["eff_status"],
            remarks=r["remarks"],
        )
        for r in rows
    ]

    return AttendanceHistoryReportResponse(
        total=total,
        page=page,
        page_size=limit,
        present_count=present_cnt,
        absent_count=absent_cnt,
        items=items,
    )


def export_subject_report_csv(report: SubjectDetailedReportResponse) -> str:
    """Serialize Subject-wise Student Report rows to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Department", DEPARTMENT_NAME])
    writer.writerow(["Subject Report", f"{report.subject_code} - {report.subject_name}"])
    writer.writerow(
        [
            f"Semester={report.semester}",
            f"Division={report.division or 'All'}",
            f"Academic Year={report.year_label or 'All Years'}",
            f"Period={report.month_label or 'All Dates'}",
        ]
    )
    writer.writerow(
        [
            f"Total Students={report.total_students}",
            f"Total Lectures={report.total_lectures}",
            f"Present={report.present_count}",
            f"Absent={report.absent_count}",
            f"Average %={report.average_attendance_percentage:.2f}%",
            f"Students Below 75%={report.students_below_75_count}",
        ]
    )
    writer.writerow([])
    writer.writerow(
        ["Enrollment No", "Student Name", "Semester", "Division", "Total Lectures", "Present", "Absent", "Attendance %", "Status"]
    )
    for row in report.student_rows:
        writer.writerow(
            [
                row.enrollment_no,
                row.student_name,
                row.semester,
                row.division,
                row.total_lectures,
                row.present_lectures,
                row.absent_lectures,
                f"{row.attendance_percentage:.2f}%",
                row.status,
            ]
        )
    return buf.getvalue()


def export_attendance_history_csv(items: list[AttendanceHistoryReportItem]) -> str:
    """Serialize daily attendance history ledger items to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Date",
            "Lecture No",
            "Subject Code",
            "Subject Name",
            "Topic",
            "Faculty",
            "Academic Year",
            "Semester",
            "Division",
            "Enrollment No",
            "Student Name",
            "Status",
            "Remarks",
        ]
    )
    for item in items:
        writer.writerow(
            [
                item.lecture_date.isoformat(),
                item.lecture_number,
                item.subject_code,
                item.subject_name,
                item.topic,
                item.professor_name,
                item.year_label,
                item.semester,
                item.division,
                item.enrollment_no,
                item.student_name,
                item.status,
                item.remarks or "",
            ]
        )
    return buf.getvalue()


def export_monthly_report_csv(report: MonthlyReportResponse) -> str:
    """Serialize Monthly Attendance Report student rows to CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Monthly Attendance Report", report.month_label])
    writer.writerow(
        [
            f"Total Students={report.total_students}",
            f"Working Lectures={report.total_working_lectures}",
            f"Total Entries={report.total_attendance_entries}",
            f"Present={report.present_count}",
            f"Absent={report.absent_count}",
            f"Average %={report.average_attendance_percentage:.2f}%",
            f"Below 75%={report.students_below_75_count}",
        ]
    )
    writer.writerow([])
    writer.writerow(
        ["Enrollment No", "Student Name", "Semester", "Division", "Total Lectures", "Present", "Absent", "Attendance %", "Status"]
    )
    for row in report.student_rows:
        writer.writerow(
            [
                row.enrollment_no,
                row.student_name,
                row.semester,
                row.division,
                row.total_lectures,
                row.present_lectures,
                row.absent_lectures,
                f"{row.attendance_percentage:.2f}%",
                row.status,
            ]
        )
    return buf.getvalue()


def get_filter_context(
    db: Session,
    professor_id: Optional[int] = None,
) -> FilterContextResponse:
    """Return scoped dropdown options (academic years, sections, subjects, students, months)."""
    years = db.query(AcademicYear).order_by(AcademicYear.start_date.desc()).all()
    year_items = [
        FilterAcademicYear(
            academic_year_id=y.academic_year_id,
            year_label=y.year_label,
            start_date=y.start_date,
            end_date=y.end_date,
            is_current=bool(y.is_current),
            is_active=bool(y.is_active),
        )
        for y in years
    ]

    sec_q = (
        db.query(ClassSection)
        .options(joinedload(ClassSection.academic_year))
        .filter(ClassSection.is_active == 1)
    )
    if professor_id is not None:
        sec_q = sec_q.join(
            SubjectOffering, SubjectOffering.section_id == ClassSection.section_id
        ).filter(SubjectOffering.professor_id == professor_id, SubjectOffering.is_active == 1)
    sections = sec_q.distinct().order_by(
        ClassSection.academic_year_id.desc(), ClassSection.semester.asc(), ClassSection.division.asc()
    ).all()
    sec_items = [
        FilterOptionSection(
            section_id=s.section_id,
            academic_year_id=s.academic_year_id,
            year_label=s.academic_year.year_label if s.academic_year else "",
            semester=s.semester,
            division=s.division,
            program_name=s.program_name,
        )
        for s in sections
    ]

    sub_q = db.query(Subject).filter(Subject.is_active == 1)
    if professor_id is not None:
        sub_q = sub_q.join(SubjectOffering, SubjectOffering.subject_id == Subject.subject_id).filter(
            SubjectOffering.professor_id == professor_id, SubjectOffering.is_active == 1
        )
    subjects = sub_q.distinct().order_by(Subject.semester.asc(), Subject.subject_code.asc()).all()
    sub_items = [
        FilterOptionSubject(
            subject_id=sub.subject_id,
            subject_code=sub.subject_code,
            subject_name=sub.subject_name,
            semester=sub.semester,
        )
        for sub in subjects
    ]

    stu_q = db.query(Student).options(
        joinedload(Student.enrollments)
        .joinedload(StudentSectionEnrollment.section)
        .joinedload(ClassSection.academic_year)
    )
    if professor_id is not None:
        sec_ids = [s.section_id for s in sections]
        if not sec_ids:
            students = []
        else:
            students = (
                stu_q.join(Student.enrollments)
                .filter(
                    StudentSectionEnrollment.section_id.in_(sec_ids),
                    StudentSectionEnrollment.enrollment_status != "DROPPED",
                )
                .distinct()
                .order_by(Student.enrollment_no.asc())
                .all()
            )
    else:
        students = stu_q.order_by(Student.enrollment_no.asc()).all()

    stu_items: list[FilterOptionStudent] = []
    for st in students:
        act = [e for e in st.enrollments if e.enrollment_status == "ACTIVE"]
        latest = (
            sorted(act, key=lambda x: x.enrolled_from, reverse=True)[0]
            if act
            else (sorted(st.enrollments, key=lambda x: x.enrolled_from, reverse=True)[0] if st.enrollments else None)
        )
        sec = latest.section if latest else None
        stu_items.append(
            FilterOptionStudent(
                student_id=st.student_id,
                enrollment_no=st.enrollment_no,
                full_name=st.full_name,
                academic_year_id=sec.academic_year_id if sec else None,
                semester=sec.semester if sec else None,
                division=sec.division if sec else None,
                year_label=sec.academic_year.year_label if sec and sec.academic_year else None,
                is_active=bool(st.is_active),
            )
        )

    return FilterContextResponse(
        department_name=DEPARTMENT_NAME,
        academic_years=year_items,
        sections=sec_items,
        subjects=sub_items,
        students=stu_items,
        available_months=get_available_months(db, professor_id=professor_id),
    )


def get_department_settings_summary(db: Session) -> DepartmentSettingsResponse:
    """Return single-department overview counts from MySQL."""
    cur_ay = db.query(AcademicYear).filter(AcademicYear.is_current == 1).first()
    return DepartmentSettingsResponse(
        department_name=DEPARTMENT_NAME,
        department_code=DEPARTMENT_CODE,
        institution_type=INSTITUTION_TYPE,
        attendance_threshold=LOW_ATTENDANCE_THRESHOLD,
        current_academic_year=cur_ay.year_label if cur_ay else None,
        total_academic_years=int(db.query(func.count(AcademicYear.academic_year_id)).scalar() or 0),
        total_active_classes=int(
            db.query(func.count(ClassSection.section_id)).filter(ClassSection.is_active == 1).scalar() or 0
        ),
        total_subjects=int(db.query(func.count(Subject.subject_id)).filter(Subject.is_active == 1).scalar() or 0),
        total_faculty=int(
            db.query(func.count(Professor.professor_id)).filter(Professor.is_active == 1).scalar() or 0
        ),
        total_students=int(
            db.query(func.count(Student.student_id)).filter(Student.is_active == 1).scalar() or 0
        ),
    )


def get_professor_marking_history(db: Session, professor_id: int) -> ProfessorMarkingHistoryOut:
    """Return assigned offerings, conducted lectures, and audit actions for one faculty member."""
    prof = db.get(Professor, professor_id)
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Faculty member not found.")

    offerings = get_professor_subjects(db, professor_id)
    lecs = (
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
    audit_page = list_global_audit_logs(db, professor_id=professor_id, page=1, page_size=20)
    return ProfessorMarkingHistoryOut(
        professor_id=prof.professor_id,
        employee_code=prof.employee_code,
        full_name=prof.full_name,
        email=prof.email,
        designation=prof.designation,
        department_name=prof.department_name,
        is_active=bool(prof.is_active),
        total_lectures_conducted=len(lecs),
        closed_lectures_count=sum(1 for l in lecs if l.status == "CLOSED"),
        open_lectures_count=sum(1 for l in lecs if l.status == "OPEN"),
        assigned_offerings=offerings,
        recent_lectures=[serialize_lecture_out(db, l) for l in lecs],
        recent_audit_actions=audit_page.items,
    )
