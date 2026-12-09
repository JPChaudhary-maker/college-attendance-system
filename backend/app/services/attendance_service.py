"""Professor and lecture attendance business logic with atomic transaction safety."""

from datetime import date, datetime
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import and_, extract, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.academic import AcademicYear, ClassSection, Subject, SubjectOffering
from app.models.attendance import Attendance, AttendanceAudit, Lecture
from app.models.student import Student, StudentSectionEnrollment
from app.models.user import User
from app.schemas.attendance import (
    AttendanceAuditOut,
    AttendanceRecordOut,
    AttendanceSingleUpdate,
    AttendanceStudentRecordOut,
    BulkAttendanceRequest,
    BulkAttendanceResponse,
    GlobalAttendanceAuditOut,
    LectureCreate,
    LectureOut,
    LectureRosterOut,
    OfferingRosterPreviewOut,
    ProfessorClassStudentOut,
    ProfessorSubjectOut,
    RosterStudentItem,
)
from app.schemas.common import PaginatedResponse
from app.services.common import call_stored_procedure, commit_session, paginate_query


def _get_expected_enrollments_for_lecture(
    db: Session,
    section_id: int,
    lecture_date,
    existing_student_ids: set[int] | None = None,
) -> list[tuple[StudentSectionEnrollment, Student]]:
    """Return historical enrolled students for section_id as of lecture_date."""
    rows = (
        db.query(StudentSectionEnrollment, Student)
        .join(Student, Student.student_id == StudentSectionEnrollment.student_id)
        .filter(
            StudentSectionEnrollment.section_id == section_id,
            StudentSectionEnrollment.enrolled_from <= lecture_date,
            or_(
                StudentSectionEnrollment.enrolled_to.is_(None),
                StudentSectionEnrollment.enrolled_to >= lecture_date,
            ),
            StudentSectionEnrollment.enrollment_status != "DROPPED",
        )
        .order_by(
            StudentSectionEnrollment.roll_number.asc(),
            Student.enrollment_no.asc(),
        )
        .all()
    )

    seen: set[int] = set()
    result: list[tuple[StudentSectionEnrollment, Student]] = []
    existing_ids = existing_student_ids or set()
    for enrollment, student in rows:
        if student.student_id in seen:
            continue
        if bool(student.is_active) or student.student_id in existing_ids:
            seen.add(student.student_id)
            result.append((enrollment, student))
    return result


def serialize_lecture_out(db: Session, lecture: Lecture) -> LectureOut:
    """Build LectureOut with accurate expected, present, absent, and percentage counts."""
    offering = lecture.offering
    section = offering.section
    subject = offering.subject
    professor = offering.professor
    year = section.academic_year

    att_rows = db.query(Attendance).filter(Attendance.lecture_id == lecture.lecture_id).all()
    att_map = {row.student_id: row.status for row in att_rows}

    roster = _get_expected_enrollments_for_lecture(
        db,
        section.section_id,
        lecture.lecture_date,
        existing_student_ids=set(att_map.keys()),
    )
    expected_count = len(roster)
    present_count = sum(1 for row in att_rows if row.status == "PRESENT")

    if lecture.status == "CLOSED":
        # Missing attendance row in a closed lecture is treated as absent
        absent_count = max(0, expected_count - present_count)
        denom = expected_count
    else:
        absent_count = sum(1 for row in att_rows if row.status == "ABSENT")
        denom = expected_count

    pct = round((present_count * 100.0) / denom, 2) if denom > 0 else 0.0

    return LectureOut(
        lecture_id=lecture.lecture_id,
        offering_id=offering.offering_id,
        subject_id=subject.subject_id,
        subject_code=subject.subject_code,
        subject_name=subject.subject_name,
        professor_id=professor.professor_id,
        professor_name=professor.full_name,
        section_id=section.section_id,
        academic_year_id=section.academic_year_id,
        year_label=year.year_label,
        semester=section.semester,
        division=section.division,
        lecture_number=lecture.lecture_number,
        lecture_date=lecture.lecture_date,
        topic=lecture.topic,
        status=lecture.status,
        closed_at=lecture.closed_at,
        expected_students=expected_count,
        present_count=present_count,
        absent_count=absent_count,
        attendance_percentage=pct,
    )


def get_professor_subjects(db: Session, professor_id: int) -> list[ProfessorSubjectOut]:
    offerings = (
        db.query(SubjectOffering)
        .join(SubjectOffering.subject)
        .join(SubjectOffering.section)
        .join(ClassSection.academic_year)
        .options(
            joinedload(SubjectOffering.subject),
            joinedload(SubjectOffering.section).joinedload(ClassSection.academic_year),
        )
        .filter(
            SubjectOffering.professor_id == professor_id,
            SubjectOffering.is_active == 1,
        )
        .order_by(
            AcademicYear.start_date.desc(),
            ClassSection.semester.asc(),
            ClassSection.division.asc(),
            Subject.subject_code.asc(),
        )
        .all()
    )

    lecture_stats = (
        db.query(
            Lecture.offering_id,
            func.count(Lecture.lecture_id).label("total"),
            func.sum(func.if_(Lecture.status == "CLOSED", 1, 0)).label("closed"),
            func.sum(func.if_(Lecture.status == "OPEN", 1, 0)).label("open_cnt"),
        )
        .group_by(Lecture.offering_id)
        .all()
    )
    stats_map = {row.offering_id: row for row in lecture_stats}

    results: list[ProfessorSubjectOut] = []
    for o in offerings:
        st = stats_map.get(o.offering_id)
        results.append(
            ProfessorSubjectOut(
                offering_id=o.offering_id,
                subject_id=o.subject_id,
                subject_code=o.subject.subject_code,
                subject_name=o.subject.subject_name,
                credits=o.subject.credits,
                subject_type=o.subject.subject_type,
                section_id=o.section_id,
                academic_year_id=o.section.academic_year_id,
                year_label=o.section.academic_year.year_label,
                semester=o.section.semester,
                division=o.section.division,
                total_lectures=int(st.total) if st else 0,
                closed_lectures=int(st.closed or 0) if st else 0,
                open_lectures=int(st.open_cnt or 0) if st else 0,
            )
        )
    return results


def get_professor_classes(
    db: Session,
    professor_id: int,
    section_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    enrollment_status: Optional[str] = None,
    search: Optional[str] = None,
) -> list[ProfessorClassStudentOut]:
    assigned_section_ids = [
        row[0]
        for row in db.query(SubjectOffering.section_id)
        .filter(
            SubjectOffering.professor_id == professor_id,
            SubjectOffering.is_active == 1,
        )
        .distinct()
        .all()
    ]
    if not assigned_section_ids:
        return []

    if section_id is not None and section_id not in assigned_section_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to the selected class section.",
        )

    query = (
        db.query(StudentSectionEnrollment, Student, ClassSection, AcademicYear)
        .join(Student, Student.student_id == StudentSectionEnrollment.student_id)
        .join(ClassSection, ClassSection.section_id == StudentSectionEnrollment.section_id)
        .join(AcademicYear, AcademicYear.academic_year_id == ClassSection.academic_year_id)
        .filter(StudentSectionEnrollment.section_id.in_(assigned_section_ids))
    )

    if section_id is not None:
        query = query.filter(StudentSectionEnrollment.section_id == section_id)
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if division:
        query = query.filter(ClassSection.division == division.strip().upper())
    if enrollment_status:
        query = query.filter(StudentSectionEnrollment.enrollment_status == enrollment_status)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Student.enrollment_no.ilike(term),
                Student.full_name.ilike(term),
                Student.email.ilike(term),
            )
        )

    from app.services.admin_service import _compute_student_attendance_map

    rows = query.order_by(
        ClassSection.semester.asc(),
        ClassSection.division.asc(),
        StudentSectionEnrollment.roll_number.asc(),
        Student.enrollment_no.asc(),
    ).all()
    stats_map = _compute_student_attendance_map(db, list({st.student_id for _sse, st, _cs, _ay in rows}))

    return [
        ProfessorClassStudentOut(
            student_id=st.student_id,
            enrollment_no=st.enrollment_no,
            full_name=st.full_name,
            email=st.email,
            phone=st.phone,
            roll_number=sse.roll_number,
            section_id=cs.section_id,
            year_label=ay.year_label,
            semester=cs.semester,
            division=cs.division,
            enrolled_from=sse.enrolled_from,
            enrolled_to=sse.enrolled_to,
            enrollment_status=sse.enrollment_status,
            student_is_active=bool(st.is_active),
            overall_attendance_percentage=stats_map.get(st.student_id, (0, 0, 0.0))[2],
            total_lectures=stats_map.get(st.student_id, (0, 0, 0.0))[0],
            present_lectures=stats_map.get(st.student_id, (0, 0, 0.0))[1],
        )
        for sse, st, cs, ay in rows
    ]


def list_lectures(
    db: Session,
    professor_id: Optional[int] = None,
    offering_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    section_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    lecture_status: Optional[str] = None,
    date_from=None,
    date_to=None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    student_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[LectureOut]:
    query = (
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

    if professor_id is not None:
        query = query.filter(SubjectOffering.professor_id == professor_id)
    if offering_id is not None:
        query = query.filter(Lecture.offering_id == offering_id)
    if subject_id is not None:
        query = query.filter(SubjectOffering.subject_id == subject_id)
    if section_id is not None:
        query = query.filter(SubjectOffering.section_id == section_id)
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if division:
        query = query.filter(ClassSection.division == division.strip().upper())
    if lecture_status:
        query = query.filter(Lecture.status == lecture_status)
    if date_from is not None:
        query = query.filter(Lecture.lecture_date >= date_from)
    if date_to is not None:
        query = query.filter(Lecture.lecture_date <= date_to)
    if year is not None:
        query = query.filter(extract("year", Lecture.lecture_date) == year)
    if month is not None:
        query = query.filter(extract("month", Lecture.lecture_date) == month)
    if student_id is not None:
        query = query.join(Attendance, Attendance.lecture_id == Lecture.lecture_id).filter(
            Attendance.student_id == student_id
        ).distinct()

    query = query.order_by(Lecture.lecture_date.desc(), Lecture.lecture_id.desc())
    rows, total, total_pages = paginate_query(query, page, page_size)
    return PaginatedResponse(
        items=[serialize_lecture_out(db, lec) for lec in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def _load_authorized_lecture(
    db: Session,
    lecture_id: int,
    professor_id: Optional[int] = None,
) -> Lecture:
    lecture = (
        db.query(Lecture)
        .options(
            joinedload(Lecture.offering).joinedload(SubjectOffering.subject),
            joinedload(Lecture.offering).joinedload(SubjectOffering.professor),
            joinedload(Lecture.offering)
            .joinedload(SubjectOffering.section)
            .joinedload(ClassSection.academic_year),
        )
        .filter(Lecture.lecture_id == lecture_id)
        .first()
    )
    if not lecture:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lecture not found.")

    if professor_id is not None and lecture.offering.professor_id != professor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this subject offering.",
        )
    return lecture


def create_lecture(
    db: Session,
    user_id: int,
    professor_id: Optional[int],
    payload: LectureCreate,
) -> LectureOut:
    offering = (
        db.query(SubjectOffering)
        .options(
            joinedload(SubjectOffering.subject),
            joinedload(SubjectOffering.professor),
            joinedload(SubjectOffering.section).joinedload(ClassSection.academic_year),
        )
        .filter(SubjectOffering.offering_id == payload.offering_id)
        .first()
    )
    if not offering or not bool(offering.is_active):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active subject offering not found.",
        )

    if professor_id is not None and offering.professor_id != professor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only create lectures for your own assigned subjects.",
        )

    dup = (
        db.query(Lecture)
        .filter(
            Lecture.offering_id == payload.offering_id,
            Lecture.lecture_number == payload.lecture_number,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Lecture #{payload.lecture_number} already exists for this subject and division.",
        )

    lecture = Lecture(
        offering_id=payload.offering_id,
        lecture_number=payload.lecture_number,
        lecture_date=payload.lecture_date,
        topic=payload.topic.strip(),
        status="OPEN",
        created_by_user_id=user_id,
    )
    db.add(lecture)
    commit_session(db, "Duplicate lecture number for this offering.")
    return serialize_lecture_out(db, _load_authorized_lecture(db, lecture.lecture_id, professor_id))


def get_lecture_roster(
    db: Session,
    lecture_id: int,
    professor_id: Optional[int] = None,
) -> LectureRosterOut:
    lecture = _load_authorized_lecture(db, lecture_id, professor_id)
    roster_rows = call_stored_procedure(db, "sp_get_lecture_roster", (lecture_id,))

    seen_ids: set[int] = set()
    students_out: list[RosterStudentItem] = []
    for row in roster_rows:
        sid = int(row["student_id"])
        if sid in seen_ids:
            continue
        seen_ids.add(sid)
        att_status = row["attendance_status"]
        effective_status = att_status if att_status else ("ABSENT" if lecture.status == "CLOSED" else None)
        students_out.append(
            RosterStudentItem(
                student_id=sid,
                enrollment_no=row["enrollment_no"],
                full_name=row["full_name"],
                email=row["email"],
                phone=row["phone"],
                roll_number=row["roll_number"],
                enrollment_status=row["enrollment_status"],
                attendance_id=row["attendance_id"],
                status=effective_status,
                remarks=row["remarks"],
                marked_at=row["marked_at"],
            )
        )

    return LectureRosterOut(
        lecture=serialize_lecture_out(db, lecture),
        students=students_out,
    )


def save_lecture_attendance(
    db: Session,
    lecture_id: int,
    user_id: int,
    professor_id: Optional[int],
    payload: BulkAttendanceRequest,
) -> BulkAttendanceResponse:
    """Save attendance marks in an atomic, locked transaction without silent overwrites."""
    lecture = _load_authorized_lecture(db, lecture_id, professor_id)
    if lecture.status == "CLOSED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This lecture is closed. Attendance records cannot be modified.",
        )

    seen_ids: set[int] = set()
    for item in payload.records:
        if item.student_id in seen_ids:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Duplicate attendance entry for student_id {item.student_id}.",
            )
        seen_ids.add(item.student_id)

    expected_roster = _get_expected_enrollments_for_lecture(
        db,
        lecture.offering.section_id,
        lecture.lecture_date,
    )
    # Only active students currently in the roster on lecture_date can be newly marked
    expected_ids = {student.student_id for _, student in expected_roster if bool(student.is_active)}

    invalid_ids = seen_ids - expected_ids
    if invalid_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Students {sorted(invalid_ids)} are not enrolled in this division on {lecture.lecture_date}.",
        )

    try:
        # Pessimistic lock on lecture row for Isolation against concurrent submissions
        locked_lecture = (
            db.query(Lecture)
            .filter(Lecture.lecture_id == lecture_id)
            .with_for_update()
            .one()
        )
        if locked_lecture.status == "CLOSED":
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This lecture was just closed. Attendance records cannot be modified.",
            )

        existing_rows = {
            row.student_id: row
            for row in db.query(Attendance)
            .filter(Attendance.lecture_id == lecture_id)
            .with_for_update()
            .all()
        }
        already_marked = sorted(seen_ids.intersection(existing_rows.keys()))
        if already_marked:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Duplicate attendance prevented: student(s) {already_marked} already have "
                    "recorded attendance for this lecture. Use the explicit Edit Attendance action "
                    "with a reason to modify an existing record."
                ),
            )

        now = datetime.now()
        for item in payload.records:
            call_stored_procedure(
                db,
                "sp_add_lecture_attendance",
                (
                    lecture_id,
                    item.student_id,
                    item.status,
                    user_id,
                    item.remarks or "Manual lecture roll call",
                    0,
                ),
            )

        db.flush()

        all_marked = db.query(Attendance).filter(Attendance.lecture_id == lecture_id).all()
        marked_ids = {row.student_id for row in all_marked}

        if payload.close_lecture:
            missing_ids = expected_ids - marked_ids
            if missing_ids:
                db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Cannot close lecture until every enrolled student has a status. Missing {len(missing_ids)} student(s).",
                )
            locked_lecture.status = "CLOSED"
            locked_lecture.closed_at = now
            locked_lecture.closed_by_user_id = user_id

        db.commit()
    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()
        err_msg = str(getattr(exc, "orig", exc))
        if "Duplicate attendance" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=err_msg.split(":")[-1].strip(),
            ) from exc
        if "1644" in err_msg or "45000" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err_msg.split(":")[-1].strip(),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Transaction rolled back: unable to save attendance.",
        ) from exc

    final_rows = db.query(Attendance).filter(Attendance.lecture_id == lecture_id).all()
    present_cnt = sum(1 for r in final_rows if r.status == "PRESENT")
    absent_cnt = sum(1 for r in final_rows if r.status == "ABSENT")
    denom = len(expected_ids) if len(expected_ids) > 0 else len(final_rows)
    pct = round((present_cnt * 100.0) / denom, 2) if denom > 0 else 0.0

    return BulkAttendanceResponse(
        lecture_id=lecture_id,
        lecture_status=locked_lecture.status,
        saved_count=len(payload.records),
        present_count=present_cnt,
        absent_count=absent_cnt,
        attendance_percentage=pct,
        message=(
            "Attendance saved and lecture closed successfully."
            if locked_lecture.status == "CLOSED"
            else "Attendance saved successfully."
        ),
    )


def close_lecture(
    db: Session,
    lecture_id: int,
    user_id: int,
    professor_id: Optional[int],
) -> LectureOut:
    lecture = _load_authorized_lecture(db, lecture_id, professor_id)
    if lecture.status == "CLOSED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Lecture is already closed.",
        )

    expected_roster = _get_expected_enrollments_for_lecture(
        db, lecture.offering.section_id, lecture.lecture_date
    )
    expected_ids = {st.student_id for _, st in expected_roster if bool(st.is_active)}
    marked_ids = {
        row[0]
        for row in db.query(Attendance.student_id).filter(Attendance.lecture_id == lecture_id).all()
    }
    missing = expected_ids - marked_ids
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot close lecture until every enrolled student has a status. Missing {len(missing)} student(s).",
        )

    lecture.status = "CLOSED"
    lecture.closed_at = datetime.now()
    lecture.closed_by_user_id = user_id
    commit_session(db, "Unable to close lecture.")
    return serialize_lecture_out(db, _load_authorized_lecture(db, lecture_id, professor_id))


def update_single_attendance(
    db: Session,
    attendance_id: int,
    user_id: int,
    professor_id: Optional[int],
    payload: AttendanceSingleUpdate,
) -> AttendanceRecordOut:
    record = db.get(Attendance, attendance_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found.")

    lecture = _load_authorized_lecture(db, record.lecture_id, professor_id)
    if lecture.status == "CLOSED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Attendance for closed lectures cannot be modified.",
        )

    remarks_clean = payload.remarks.strip() if payload.remarks is not None else (record.remarks or "Attendance updated")
    try:
        call_stored_procedure(
            db,
            "sp_add_lecture_attendance",
            (
                record.lecture_id,
                record.student_id,
                payload.status,
                user_id,
                remarks_clean or "Attendance updated",
                1,
            ),
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        err_msg = str(getattr(exc, "orig", exc))
        if "1644" in err_msg or "45000" in err_msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err_msg.split(":")[-1].strip(),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update attendance record.",
        ) from exc

    db.expire_all()
    refreshed = db.get(Attendance, attendance_id)
    return AttendanceRecordOut(
        attendance_id=refreshed.attendance_id,
        lecture_id=refreshed.lecture_id,
        student_id=refreshed.student_id,
        status=refreshed.status,
        remarks=refreshed.remarks,
        marked_by_user_id=refreshed.marked_by_user_id,
        marked_at=refreshed.marked_at,
    )


def list_global_audit_logs(
    db: Session,
    professor_id: Optional[int] = None,
    lecture_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    section_id: Optional[int] = None,
    action_type: Optional[str] = None,
    date_from=None,
    date_to=None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedResponse[GlobalAttendanceAuditOut]:
    query = (
        db.query(
            AttendanceAudit,
            Student,
            User,
            Lecture,
            Subject,
            ClassSection,
            AcademicYear,
        )
        .join(Student, Student.student_id == AttendanceAudit.student_id)
        .join(User, User.user_id == AttendanceAudit.changed_by_user_id)
        .join(Lecture, Lecture.lecture_id == AttendanceAudit.lecture_id)
        .join(SubjectOffering, SubjectOffering.offering_id == Lecture.offering_id)
        .join(Subject, Subject.subject_id == SubjectOffering.subject_id)
        .join(ClassSection, ClassSection.section_id == SubjectOffering.section_id)
        .join(AcademicYear, AcademicYear.academic_year_id == ClassSection.academic_year_id)
    )

    if professor_id is not None:
        query = query.filter(SubjectOffering.professor_id == professor_id)
    if lecture_id is not None:
        query = query.filter(AttendanceAudit.lecture_id == lecture_id)
    if subject_id is not None:
        query = query.filter(SubjectOffering.subject_id == subject_id)
    if section_id is not None:
        query = query.filter(SubjectOffering.section_id == section_id)
    if action_type:
        query = query.filter(AttendanceAudit.action_type == action_type.strip().upper())
    if date_from is not None:
        query = query.filter(Lecture.lecture_date >= date_from)
    if date_to is not None:
        query = query.filter(Lecture.lecture_date <= date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Student.enrollment_no.ilike(term),
                Student.full_name.ilike(term),
                Subject.subject_code.ilike(term),
                User.full_name.ilike(term),
                AttendanceAudit.change_reason.ilike(term),
            )
        )

    query = query.order_by(AttendanceAudit.changed_at.desc(), AttendanceAudit.audit_id.desc())
    rows, total, total_pages = paginate_query(query, page, page_size)
    items = [
        GlobalAttendanceAuditOut(
            audit_id=audit.audit_id,
            attendance_id=audit.attendance_id,
            lecture_id=audit.lecture_id,
            student_id=audit.student_id,
            enrollment_no=st.enrollment_no,
            student_name=st.full_name,
            action_type=audit.action_type,
            old_status=audit.old_status,
            new_status=audit.new_status,
            changed_by_name=usr.full_name,
            change_reason=audit.change_reason,
            changed_at=audit.changed_at,
            subject_code=sub.subject_code,
            subject_name=sub.subject_name,
            semester=cs.semester,
            division=cs.division,
            year_label=ay.year_label,
            lecture_number=lec.lecture_number,
            lecture_date=lec.lecture_date,
            changed_by_role=usr.role,
        )
        for audit, st, usr, lec, sub, cs, ay in rows
    ]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_lecture_audit(
    db: Session,
    lecture_id: int,
    professor_id: Optional[int] = None,
) -> list[AttendanceAuditOut]:
    _load_authorized_lecture(db, lecture_id, professor_id)

    rows = (
        db.query(AttendanceAudit, Student, User)
        .join(Student, Student.student_id == AttendanceAudit.student_id)
        .join(User, User.user_id == AttendanceAudit.changed_by_user_id)
        .filter(AttendanceAudit.lecture_id == lecture_id)
        .order_by(AttendanceAudit.changed_at.desc(), AttendanceAudit.audit_id.desc())
        .all()
    )
    return [
        AttendanceAuditOut(
            audit_id=audit.audit_id,
            attendance_id=audit.attendance_id,
            lecture_id=audit.lecture_id,
            student_id=audit.student_id,
            enrollment_no=st.enrollment_no,
            student_name=st.full_name,
            action_type=audit.action_type,
            old_status=audit.old_status,
            new_status=audit.new_status,
            changed_by_name=usr.full_name,
            change_reason=audit.change_reason,
            changed_at=audit.changed_at,
        )
        for audit, st, usr in rows
    ]


def get_offering_roster_preview(
    db: Session,
    offering_id: int,
    lecture_date: date,
    professor_id: Optional[int] = None,
) -> OfferingRosterPreviewOut:
    """Load expected enrolled roster for an offering on a target date without creating a lecture."""
    offering = (
        db.query(SubjectOffering)
        .options(
            joinedload(SubjectOffering.subject),
            joinedload(SubjectOffering.professor),
            joinedload(SubjectOffering.section).joinedload(ClassSection.academic_year),
        )
        .filter(SubjectOffering.offering_id == offering_id)
        .first()
    )
    if not offering:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject offering not found.")
    if professor_id is not None and offering.professor_id != professor_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this subject offering.",
        )

    max_num = (
        db.query(func.max(Lecture.lecture_number))
        .filter(Lecture.offering_id == offering_id)
        .scalar()
        or 0
    )
    existing = (
        db.query(Lecture)
        .options(
            joinedload(Lecture.offering).joinedload(SubjectOffering.subject),
            joinedload(Lecture.offering).joinedload(SubjectOffering.professor),
            joinedload(Lecture.offering)
            .joinedload(SubjectOffering.section)
            .joinedload(ClassSection.academic_year),
        )
        .filter(
            Lecture.offering_id == offering_id,
            Lecture.lecture_date == lecture_date,
        )
        .order_by(Lecture.lecture_number.asc())
        .all()
    )

    enrollments = _get_expected_enrollments_for_lecture(
        db,
        offering.section_id,
        lecture_date,
    )
    students_out = [
        RosterStudentItem(
            student_id=st.student_id,
            enrollment_no=st.enrollment_no,
            full_name=st.full_name,
            email=st.email,
            phone=st.phone,
            roll_number=enr.roll_number,
            enrollment_status=enr.enrollment_status,
            attendance_id=None,
            status=None,
            remarks=None,
            marked_at=None,
        )
        for enr, st in enrollments
        if bool(st.is_active)
    ]

    return OfferingRosterPreviewOut(
        offering_id=offering.offering_id,
        subject_id=offering.subject_id,
        subject_code=offering.subject.subject_code,
        subject_name=offering.subject.subject_name,
        professor_id=offering.professor_id,
        professor_name=offering.professor.full_name,
        section_id=offering.section_id,
        academic_year_id=offering.section.academic_year_id,
        year_label=offering.section.academic_year.year_label,
        semester=offering.section.semester,
        division=offering.section.division,
        lecture_date=lecture_date,
        suggested_lecture_number=int(max_num) + 1,
        existing_lectures=[serialize_lecture_out(db, lec) for lec in existing],
        students=students_out,
    )


def list_attendance_records(
    db: Session,
    professor_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    subject_id: Optional[int] = None,
    student_id: Optional[int] = None,
    attendance_status: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedResponse[AttendanceStudentRecordOut]:
    """Return student-level attendance rows with full filters for Attendance Records."""
    from app.models.user import Professor  # local import avoids top-level cycle

    query = (
        db.query(
            Attendance,
            Student,
            Lecture,
            SubjectOffering,
            Subject,
            Professor,
            ClassSection,
            AcademicYear,
        )
        .join(Student, Student.student_id == Attendance.student_id)
        .join(Lecture, Lecture.lecture_id == Attendance.lecture_id)
        .join(SubjectOffering, SubjectOffering.offering_id == Lecture.offering_id)
        .join(Subject, Subject.subject_id == SubjectOffering.subject_id)
        .join(Professor, Professor.professor_id == SubjectOffering.professor_id)
        .join(ClassSection, ClassSection.section_id == SubjectOffering.section_id)
        .join(AcademicYear, AcademicYear.academic_year_id == ClassSection.academic_year_id)
    )

    if professor_id is not None:
        query = query.filter(SubjectOffering.professor_id == professor_id)
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if division:
        query = query.filter(ClassSection.division == division.strip().upper())
    if subject_id is not None:
        query = query.filter(SubjectOffering.subject_id == subject_id)
    if student_id is not None:
        query = query.filter(Attendance.student_id == student_id)
    if attendance_status:
        query = query.filter(Attendance.status == attendance_status.strip().upper())
    if year is not None:
        query = query.filter(extract("year", Lecture.lecture_date) == year)
    if month is not None:
        query = query.filter(extract("month", Lecture.lecture_date) == month)
    if date_from is not None:
        query = query.filter(Lecture.lecture_date >= date_from)
    if date_to is not None:
        query = query.filter(Lecture.lecture_date <= date_to)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Student.enrollment_no.ilike(term),
                Student.full_name.ilike(term),
                Subject.subject_code.ilike(term),
                Subject.subject_name.ilike(term),
                Lecture.topic.ilike(term),
            )
        )

    query = query.order_by(
        Lecture.lecture_date.desc(),
        Lecture.lecture_id.desc(),
        Student.enrollment_no.asc(),
    )
    rows, total, total_pages = paginate_query(query, page, page_size)

    # Fetch roll numbers for (student_id, section_id) pairs cleanly without duplicating paginated rows
    pair_student_ids = list({st.student_id for _a, st, *_rest in rows})
    roll_map: dict[tuple[int, int], Optional[str]] = {}
    if pair_student_ids:
        enr_rows = (
            db.query(StudentSectionEnrollment)
            .filter(
                StudentSectionEnrollment.student_id.in_(pair_student_ids),
                StudentSectionEnrollment.enrollment_status != "DROPPED",
            )
            .order_by(StudentSectionEnrollment.enrolled_from.desc())
            .all()
        )
        for enr in enr_rows:
            roll_map.setdefault((enr.student_id, enr.section_id), enr.roll_number)

    items = [
        AttendanceStudentRecordOut(
            attendance_id=att.attendance_id,
            lecture_id=lec.lecture_id,
            lecture_number=lec.lecture_number,
            lecture_date=lec.lecture_date,
            lecture_status=lec.status,
            topic=lec.topic,
            offering_id=off.offering_id,
            subject_id=sub.subject_id,
            subject_code=sub.subject_code,
            subject_name=sub.subject_name,
            professor_id=prof.professor_id,
            professor_name=prof.full_name,
            section_id=sec.section_id,
            academic_year_id=ay.academic_year_id,
            year_label=ay.year_label,
            semester=sec.semester,
            division=sec.division,
            student_id=st.student_id,
            enrollment_no=st.enrollment_no,
            roll_number=roll_map.get((st.student_id, sec.section_id)),
            student_name=st.full_name,
            status=att.status,
            remarks=att.remarks,
            marked_at=att.marked_at,
        )
        for att, st, lec, off, sub, prof, sec, ay in rows
    ]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
