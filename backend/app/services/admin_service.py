"""Admin business logic for managing students, professors, academic structures, and enrollments."""

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import bindparam, delete, func, or_, text
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.models.academic import AcademicYear, ClassSection, Subject, SubjectOffering
from app.models.attendance import Attendance, Lecture
from app.models.student import Student, StudentSectionEnrollment
from app.models.user import Professor, User
from app.schemas.admin import (
    AcademicYearCreate,
    AcademicYearOut,
    AcademicYearUpdate,
    AssignedSubjectBrief,
    ClassSectionCreate,
    ClassSectionOut,
    ClassSectionUpdate,
    EnrollmentCreate,
    EnrollmentOut,
    EnrollmentSummary,
    EnrollmentUpdate,
    ProfessorCreate,
    ProfessorOut,
    ProfessorUpdate,
    StudentCreate,
    StudentDetailOut,
    StudentOut,
    StudentUpdate,
    SubjectCreate,
    SubjectOfferingCreate,
    SubjectOfferingOut,
    SubjectOfferingUpdate,
    SubjectOut,
    SubjectUpdate,
)
from app.schemas.common import PaginatedResponse
from app.services.common import commit_session, paginate_query, run_and_commit


# --- Academic Years ---
def list_academic_years(db: Session) -> list[AcademicYearOut]:
    rows = db.query(AcademicYear).order_by(AcademicYear.start_date.desc()).all()
    return [
        AcademicYearOut(
            academic_year_id=r.academic_year_id,
            year_label=r.year_label,
            start_date=r.start_date,
            end_date=r.end_date,
            is_current=bool(r.is_current),
            is_active=bool(r.is_active),
            created_at=r.created_at,
        )
        for r in rows
    ]


def create_academic_year(db: Session, payload: AcademicYearCreate) -> AcademicYearOut:
    existing = (
        db.query(AcademicYear)
        .filter(AcademicYear.year_label == payload.year_label)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Academic year '{payload.year_label}' already exists.",
        )

    if payload.is_current:
        db.query(AcademicYear).update({AcademicYear.is_current: 0})

    item = AcademicYear(
        year_label=payload.year_label,
        start_date=payload.start_date,
        end_date=payload.end_date,
        is_current=1 if payload.is_current else 0,
        is_active=1 if payload.is_active else 0,
    )
    db.add(item)
    commit_session(db, "Academic year already exists.")
    db.refresh(item)
    return AcademicYearOut(
        academic_year_id=item.academic_year_id,
        year_label=item.year_label,
        start_date=item.start_date,
        end_date=item.end_date,
        is_current=bool(item.is_current),
        is_active=bool(item.is_active),
        created_at=item.created_at,
    )


def update_academic_year(db: Session, academic_year_id: int, payload: AcademicYearUpdate) -> AcademicYearOut:
    item = db.get(AcademicYear, academic_year_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academic year not found.")

    if payload.is_current is True:
        db.query(AcademicYear).filter(
            AcademicYear.academic_year_id != academic_year_id
        ).update({AcademicYear.is_current: 0})
        item.is_current = 1
    elif payload.is_current is False:
        item.is_current = 0

    if payload.is_active is not None:
        item.is_active = 1 if payload.is_active else 0

    commit_session(db)
    db.refresh(item)
    return AcademicYearOut(
        academic_year_id=item.academic_year_id,
        year_label=item.year_label,
        start_date=item.start_date,
        end_date=item.end_date,
        is_current=bool(item.is_current),
        is_active=bool(item.is_active),
        created_at=item.created_at,
    )


# --- Class Sections (Semesters & Divisions) ---
def list_sections(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    is_active: Optional[bool] = None,
) -> list[ClassSectionOut]:
    query = db.query(ClassSection).options(joinedload(ClassSection.academic_year))
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if is_active is not None:
        query = query.filter(ClassSection.is_active == (1 if is_active else 0))

    sections = query.order_by(
        ClassSection.academic_year_id.desc(),
        ClassSection.semester.asc(),
        ClassSection.division.asc(),
    ).all()

    counts = dict(
        db.query(
            StudentSectionEnrollment.section_id,
            func.count(func.distinct(StudentSectionEnrollment.student_id)),
        )
        .filter(StudentSectionEnrollment.enrollment_status == "ACTIVE")
        .group_by(StudentSectionEnrollment.section_id)
        .all()
    )

    return [
        ClassSectionOut(
            section_id=s.section_id,
            academic_year_id=s.academic_year_id,
            year_label=s.academic_year.year_label if s.academic_year else None,
            semester=s.semester,
            division=s.division,
            program_name=s.program_name,
            is_active=bool(s.is_active),
            student_count=int(counts.get(s.section_id, 0)),
        )
        for s in sections
    ]


def create_section(db: Session, payload: ClassSectionCreate) -> ClassSectionOut:
    year = db.get(AcademicYear, payload.academic_year_id)
    if not year:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academic year not found.")

    dup = (
        db.query(ClassSection)
        .filter(
            ClassSection.academic_year_id == payload.academic_year_id,
            ClassSection.semester == payload.semester,
            ClassSection.division == payload.division,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Semester {payload.semester} Division {payload.division} already exists for {year.year_label}.",
        )

    section = ClassSection(
        academic_year_id=payload.academic_year_id,
        semester=payload.semester,
        division=payload.division,
        program_name=payload.program_name.strip(),
        is_active=1 if payload.is_active else 0,
    )
    db.add(section)
    commit_session(db, "Duplicate semester and division for this academic year.")
    db.refresh(section)
    return ClassSectionOut(
        section_id=section.section_id,
        academic_year_id=section.academic_year_id,
        year_label=year.year_label,
        semester=section.semester,
        division=section.division,
        program_name=section.program_name,
        is_active=bool(section.is_active),
        student_count=0,
    )


def update_section(db: Session, section_id: int, payload: ClassSectionUpdate) -> ClassSectionOut:
    section = (
        db.query(ClassSection)
        .options(joinedload(ClassSection.academic_year))
        .filter(ClassSection.section_id == section_id)
        .first()
    )
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class section not found.")

    if payload.program_name is not None:
        section.program_name = payload.program_name.strip()
    if payload.is_active is not None:
        section.is_active = 1 if payload.is_active else 0

    commit_session(db, "Unable to update class section.")
    db.refresh(section)
    student_count = (
        db.query(func.count(func.distinct(StudentSectionEnrollment.student_id)))
        .filter(
            StudentSectionEnrollment.section_id == section.section_id,
            StudentSectionEnrollment.enrollment_status == "ACTIVE",
        )
        .scalar()
        or 0
    )
    return ClassSectionOut(
        section_id=section.section_id,
        academic_year_id=section.academic_year_id,
        year_label=section.academic_year.year_label if section.academic_year else None,
        semester=section.semester,
        division=section.division,
        program_name=section.program_name,
        is_active=bool(section.is_active),
        student_count=int(student_count),
    )


def delete_section(db: Session, section_id: int) -> None:
    section = db.get(ClassSection, section_id)
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class section not found.")
    run_and_commit(
        db,
        lambda: db.execute(delete(ClassSection).where(ClassSection.section_id == section_id)),
        "Cannot delete section because students or subject offerings reference it.",
    )


# --- Subjects ---
def list_subjects(
    db: Session,
    semester: Optional[int] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
) -> list[SubjectOut]:
    query = db.query(Subject)
    if semester is not None:
        query = query.filter(Subject.semester == semester)
    if is_active is not None:
        query = query.filter(Subject.is_active == (1 if is_active else 0))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Subject.subject_code.ilike(term), Subject.subject_name.ilike(term))
        )

    rows = query.order_by(Subject.semester.asc(), Subject.subject_code.asc()).all()
    return [
        SubjectOut(
            subject_id=s.subject_id,
            subject_code=s.subject_code,
            subject_name=s.subject_name,
            semester=s.semester,
            credits=s.credits,
            subject_type=s.subject_type,
            is_active=bool(s.is_active),
        )
        for s in rows
    ]


def create_subject(db: Session, payload: SubjectCreate) -> SubjectOut:
    dup = db.query(Subject).filter(Subject.subject_code == payload.subject_code).first()
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Subject code '{payload.subject_code}' already exists.",
        )

    item = Subject(
        subject_code=payload.subject_code,
        subject_name=payload.subject_name,
        semester=payload.semester,
        credits=payload.credits,
        subject_type=payload.subject_type,
        is_active=1 if payload.is_active else 0,
    )
    db.add(item)
    commit_session(db, "Subject code already exists.")
    db.refresh(item)
    return SubjectOut(
        subject_id=item.subject_id,
        subject_code=item.subject_code,
        subject_name=item.subject_name,
        semester=item.semester,
        credits=item.credits,
        subject_type=item.subject_type,
        is_active=bool(item.is_active),
    )


def update_subject(db: Session, subject_id: int, payload: SubjectUpdate) -> SubjectOut:
    item = db.get(Subject, subject_id)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    if payload.subject_code is not None and payload.subject_code != item.subject_code:
        dup = db.query(Subject).filter(Subject.subject_code == payload.subject_code).first()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Subject code '{payload.subject_code}' already exists.",
            )
        item.subject_code = payload.subject_code

    if payload.subject_name is not None:
        item.subject_name = payload.subject_name.strip()
    if payload.semester is not None:
        item.semester = payload.semester
    if payload.credits is not None:
        item.credits = payload.credits
    if payload.subject_type is not None:
        item.subject_type = payload.subject_type
    if payload.is_active is not None:
        item.is_active = 1 if payload.is_active else 0

    commit_session(db, "Subject code conflict.")
    db.refresh(item)
    return SubjectOut(
        subject_id=item.subject_id,
        subject_code=item.subject_code,
        subject_name=item.subject_name,
        semester=item.semester,
        credits=item.credits,
        subject_type=item.subject_type,
        is_active=bool(item.is_active),
    )


# --- Professors ---
def _serialize_professor(prof: Professor, db: Session) -> ProfessorOut:
    offerings = (
        db.query(SubjectOffering)
        .options(
            joinedload(SubjectOffering.subject),
            joinedload(SubjectOffering.section).joinedload(ClassSection.academic_year),
        )
        .filter(SubjectOffering.professor_id == prof.professor_id)
        .all()
    )
    assigned = [
        AssignedSubjectBrief(
            offering_id=o.offering_id,
            subject_code=o.subject.subject_code,
            subject_name=o.subject.subject_name,
            semester=o.section.semester,
            division=o.section.division,
            year_label=o.section.academic_year.year_label,
            is_active=bool(o.is_active),
        )
        for o in offerings
    ]
    return ProfessorOut(
        professor_id=prof.professor_id,
        user_id=prof.user_id,
        username=prof.user.username if prof.user else None,
        employee_code=prof.employee_code,
        full_name=prof.full_name,
        email=prof.email,
        phone=prof.phone,
        designation=prof.designation,
        department_name=prof.department_name,
        is_active=bool(prof.is_active),
        assigned_subjects=assigned,
    )


def list_professors(
    db: Session,
    search: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[ProfessorOut]:
    query = db.query(Professor).options(joinedload(Professor.user))
    if is_active is not None:
        query = query.filter(Professor.is_active == (1 if is_active else 0))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Professor.full_name.ilike(term),
                Professor.employee_code.ilike(term),
                Professor.email.ilike(term),
            )
        )

    query = query.order_by(Professor.full_name.asc())
    rows, total, total_pages = paginate_query(query, page, page_size)
    return PaginatedResponse(
        items=[_serialize_professor(p, db) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def create_professor(db: Session, payload: ProfessorCreate) -> ProfessorOut:
    email_norm = payload.email.lower()
    dup_user = (
        db.query(User)
        .filter(or_(User.username == payload.username, User.email == email_norm))
        .first()
    )
    if dup_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user account with this username or email already exists.",
        )

    dup_prof = (
        db.query(Professor)
        .filter(
            or_(
                Professor.employee_code == payload.employee_code,
                Professor.email == email_norm,
            )
        )
        .first()
    )
    if dup_prof:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A professor with this employee code or email already exists.",
        )

    user = User(
        username=payload.username,
        email=email_norm,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="PROFESSOR",
        is_active=1 if payload.is_active else 0,
    )
    db.add(user)
    db.flush()

    prof = Professor(
        user_id=user.user_id,
        employee_code=payload.employee_code,
        full_name=payload.full_name,
        email=email_norm,
        phone=payload.phone.strip() if payload.phone else None,
        designation=payload.designation.strip(),
        department_name=payload.department_name.strip(),
        is_active=1 if payload.is_active else 0,
    )
    db.add(prof)
    commit_session(db, "Duplicate professor employee code, username, or email.")
    db.refresh(prof)
    return _serialize_professor(prof, db)


def update_professor(db: Session, professor_id: int, payload: ProfessorUpdate) -> ProfessorOut:
    prof = (
        db.query(Professor)
        .options(joinedload(Professor.user))
        .filter(Professor.professor_id == professor_id)
        .first()
    )
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Professor not found.")

    if payload.email is not None:
        email_norm = payload.email.lower()
        if email_norm != prof.email:
            dup = (
                db.query(User)
                .filter(User.email == email_norm, User.user_id != prof.user_id)
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email is already in use by another account.",
                )
            prof.email = email_norm
            prof.user.email = email_norm

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        prof.full_name = cleaned_name
        prof.user.full_name = cleaned_name

    if payload.phone is not None:
        prof.phone = payload.phone.strip() or None
    if payload.designation is not None:
        prof.designation = payload.designation.strip()
    if payload.department_name is not None:
        prof.department_name = payload.department_name.strip()
    if payload.is_active is not None:
        flag = 1 if payload.is_active else 0
        prof.is_active = flag
        prof.user.is_active = flag
    if payload.password is not None:
        prof.user.password_hash = hash_password(payload.password)

    commit_session(db, "Professor update conflicts with an existing record.")
    db.refresh(prof)
    return _serialize_professor(prof, db)


# --- Subject Offerings ---
def list_offerings(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    professor_id: Optional[int] = None,
    subject_id: Optional[int] = None,
) -> list[SubjectOfferingOut]:
    query = (
        db.query(SubjectOffering)
        .join(SubjectOffering.subject)
        .join(SubjectOffering.professor)
        .join(SubjectOffering.section)
        .join(ClassSection.academic_year)
        .options(
            joinedload(SubjectOffering.subject),
            joinedload(SubjectOffering.professor),
            joinedload(SubjectOffering.section).joinedload(ClassSection.academic_year),
        )
    )
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if section_id is not None:
        query = query.filter(SubjectOffering.section_id == section_id)
    if professor_id is not None:
        query = query.filter(SubjectOffering.professor_id == professor_id)
    if subject_id is not None:
        query = query.filter(SubjectOffering.subject_id == subject_id)

    offerings = query.order_by(
        AcademicYear.start_date.desc(),
        ClassSection.semester.asc(),
        ClassSection.division.asc(),
        Subject.subject_code.asc(),
    ).all()

    lecture_counts = dict(
        db.query(Lecture.offering_id, func.count(Lecture.lecture_id))
        .group_by(Lecture.offering_id)
        .all()
    )

    return [
        SubjectOfferingOut(
            offering_id=o.offering_id,
            subject_id=o.subject_id,
            subject_code=o.subject.subject_code,
            subject_name=o.subject.subject_name,
            professor_id=o.professor_id,
            professor_name=o.professor.full_name,
            employee_code=o.professor.employee_code,
            section_id=o.section_id,
            academic_year_id=o.section.academic_year_id,
            year_label=o.section.academic_year.year_label,
            semester=o.section.semester,
            division=o.section.division,
            is_active=bool(o.is_active),
            total_lectures=int(lecture_counts.get(o.offering_id, 0)),
        )
        for o in offerings
    ]


def create_offering(db: Session, payload: SubjectOfferingCreate) -> SubjectOfferingOut:
    subject = db.get(Subject, payload.subject_id)
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")

    professor = db.get(Professor, payload.professor_id)
    if not professor or not bool(professor.is_active):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected professor was not found or is inactive.",
        )

    section = (
        db.query(ClassSection)
        .options(joinedload(ClassSection.academic_year))
        .filter(ClassSection.section_id == payload.section_id)
        .first()
    )
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class section not found.")

    if subject.semester != section.semester:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Subject {subject.subject_code} belongs to Semester {subject.semester}, "
            f"which does not match section Semester {section.semester}.",
        )

    dup = (
        db.query(SubjectOffering)
        .filter(
            SubjectOffering.subject_id == payload.subject_id,
            SubjectOffering.section_id == payload.section_id,
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This subject is already assigned to the selected semester and division.",
        )

    offering = SubjectOffering(
        subject_id=payload.subject_id,
        professor_id=payload.professor_id,
        section_id=payload.section_id,
        is_active=1 if payload.is_active else 0,
    )
    db.add(offering)
    commit_session(db, "Subject assignment already exists for this section.")
    db.refresh(offering)
    return SubjectOfferingOut(
        offering_id=offering.offering_id,
        subject_id=subject.subject_id,
        subject_code=subject.subject_code,
        subject_name=subject.subject_name,
        professor_id=professor.professor_id,
        professor_name=professor.full_name,
        employee_code=professor.employee_code,
        section_id=section.section_id,
        academic_year_id=section.academic_year_id,
        year_label=section.academic_year.year_label,
        semester=section.semester,
        division=section.division,
        is_active=bool(offering.is_active),
        total_lectures=0,
    )


def update_offering(db: Session, offering_id: int, payload: SubjectOfferingUpdate) -> SubjectOfferingOut:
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

    if payload.professor_id is not None:
        professor = db.get(Professor, payload.professor_id)
        if not professor or not bool(professor.is_active):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected professor was not found or is inactive.",
            )
        offering.professor_id = payload.professor_id

    if payload.is_active is not None:
        offering.is_active = 1 if payload.is_active else 0

    commit_session(db)
    db.refresh(offering)
    total_lectures = (
        db.query(func.count(Lecture.lecture_id))
        .filter(Lecture.offering_id == offering.offering_id)
        .scalar()
        or 0
    )
    return SubjectOfferingOut(
        offering_id=offering.offering_id,
        subject_id=offering.subject_id,
        subject_code=offering.subject.subject_code,
        subject_name=offering.subject.subject_name,
        professor_id=offering.professor_id,
        professor_name=offering.professor.full_name,
        employee_code=offering.professor.employee_code,
        section_id=offering.section_id,
        academic_year_id=offering.section.academic_year_id,
        year_label=offering.section.academic_year.year_label,
        semester=offering.section.semester,
        division=offering.section.division,
        is_active=bool(offering.is_active),
        total_lectures=int(total_lectures),
    )


# --- Students ---
def _latest_active_enrollment(student: Student) -> Optional[StudentSectionEnrollment]:
    active = [e for e in student.enrollments if e.enrollment_status == "ACTIVE"]
    if active:
        return sorted(active, key=lambda x: x.enrolled_from, reverse=True)[0]
    if student.enrollments:
        return sorted(student.enrollments, key=lambda x: x.enrolled_from, reverse=True)[0]
    return None


def _compute_student_attendance_map(
    db: Session,
    student_ids: list[int],
) -> dict[int, tuple[int, int, float]]:
    """Compute overall (total_lectures, present_lectures, pct) for given student IDs."""
    if not student_ids:
        return {}
    stmt = text(
        """
        SELECT sse.student_id AS student_id,
               COUNT(DISTINCT l.lecture_id) AS total_lectures,
               COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) AS present_lectures
        FROM student_section_enrollments sse
        JOIN subject_offerings so ON so.section_id = sse.section_id
        JOIN lectures l
          ON l.offering_id = so.offering_id
          AND l.status = 'CLOSED'
          AND sse.enrolled_from <= l.lecture_date
          AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
          AND sse.enrollment_status <> 'DROPPED'
        LEFT JOIN attendance a
          ON a.lecture_id = l.lecture_id
          AND a.student_id = sse.student_id
        WHERE sse.student_id IN :sids
        GROUP BY sse.student_id
        """
    ).bindparams(bindparam("sids", expanding=True))
    rows = db.execute(stmt, {"sids": student_ids}).mappings().all()
    stats: dict[int, tuple[int, int, float]] = {}
    for r in rows:
        tot = int(r["total_lectures"] or 0)
        pres = int(r["present_lectures"] or 0)
        pct = round((pres * 100.0) / tot, 2) if tot > 0 else 0.0
        stats[int(r["student_id"])] = (tot, pres, pct)
    return stats


def _serialize_student(
    student: Student,
    att_stats: tuple[int, int, float] | None = None,
) -> StudentOut:
    latest = _latest_active_enrollment(student)
    section = latest.section if latest else None
    tot, pres, pct = att_stats if att_stats is not None else (0, 0, 0.0)
    return StudentOut(
        student_id=student.student_id,
        enrollment_no=student.enrollment_no,
        full_name=student.full_name,
        email=student.email,
        phone=student.phone,
        admission_year=student.admission_year,
        is_active=bool(student.is_active),
        current_section=f"Sem {section.semester} - Div {section.division}" if section else None,
        current_section_id=section.section_id if section else None,
        current_semester=section.semester if section else None,
        current_division=section.division if section else None,
        current_year_label=section.academic_year.year_label if section and section.academic_year else None,
        roll_number=latest.roll_number if latest else None,
        overall_attendance_percentage=pct,
        total_lectures=tot,
        present_lectures=pres,
    )


def list_students(
    db: Session,
    search: Optional[str] = None,
    semester: Optional[int] = None,
    division: Optional[str] = None,
    academic_year_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[StudentOut]:
    query = db.query(Student).options(
        joinedload(Student.enrollments)
        .joinedload(StudentSectionEnrollment.section)
        .joinedload(ClassSection.academic_year)
    )

    if is_active is not None:
        query = query.filter(Student.is_active == (1 if is_active else 0))

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Student.enrollment_no.ilike(term),
                Student.full_name.ilike(term),
                Student.email.ilike(term),
            )
        )

    if semester is not None or division is not None or academic_year_id is not None:
        query = query.join(Student.enrollments).join(StudentSectionEnrollment.section).filter(
            StudentSectionEnrollment.enrollment_status == "ACTIVE"
        )
        if academic_year_id is not None:
            query = query.filter(ClassSection.academic_year_id == academic_year_id)
        if semester is not None:
            query = query.filter(ClassSection.semester == semester)
        if division is not None:
            query = query.filter(ClassSection.division == division.strip().upper())
        query = query.distinct()

    query = query.order_by(Student.enrollment_no.asc())
    rows, total, total_pages = paginate_query(query, page, page_size)
    stats_map = _compute_student_attendance_map(db, [s.student_id for s in rows])
    return PaginatedResponse(
        items=[_serialize_student(s, stats_map.get(s.student_id)) for s in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def create_student(db: Session, payload: StudentCreate) -> StudentOut:
    email_norm = payload.email.lower()
    dup = (
        db.query(Student)
        .filter(
            or_(
                Student.enrollment_no == payload.enrollment_no,
                Student.email == email_norm,
            )
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this enrollment number or email already exists.",
        )

    student = Student(
        enrollment_no=payload.enrollment_no,
        full_name=payload.full_name,
        email=email_norm,
        phone=payload.phone.strip() if payload.phone else None,
        admission_year=payload.admission_year,
        is_active=1 if payload.is_active else 0,
    )
    db.add(student)
    commit_session(db, "Duplicate student enrollment number or email.")
    db.refresh(student)
    return _serialize_student(student)


def get_student_detail(db: Session, student_id: int) -> StudentDetailOut:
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

    base = _serialize_student(student)
    enrollments = [
        EnrollmentSummary(
            enrollment_id=e.enrollment_id,
            section_id=e.section_id,
            academic_year_id=e.section.academic_year_id,
            year_label=e.section.academic_year.year_label,
            semester=e.section.semester,
            division=e.section.division,
            roll_number=e.roll_number,
            enrolled_from=e.enrolled_from,
            enrolled_to=e.enrolled_to,
            enrollment_status=e.enrollment_status,
        )
        for e in sorted(student.enrollments, key=lambda x: x.enrolled_from, reverse=True)
    ]

    # Compute closed-lecture attendance summary across all historical enrollments
    total_lectures = 0
    present_lectures = 0
    closed_lectures = (
        db.query(Lecture, SubjectOffering.section_id)
        .join(Lecture.offering)
        .filter(Lecture.status == "CLOSED")
        .all()
    )
    att_map = {
        row.lecture_id: row.status
        for row in db.query(Attendance).filter(Attendance.student_id == student_id).all()
    }
    for lec, sec_id in closed_lectures:
        was_enrolled = any(
            e.section_id == sec_id
            and e.enrollment_status != "DROPPED"
            and e.enrolled_from <= lec.lecture_date
            and (e.enrolled_to is None or e.enrolled_to >= lec.lecture_date)
            for e in student.enrollments
        )
        if was_enrolled:
            total_lectures += 1
            if att_map.get(lec.lecture_id) == "PRESENT":
                present_lectures += 1

    absent_lectures = max(0, total_lectures - present_lectures)
    db_pct = db.execute(
        text("SELECT fn_calculate_student_attendance_pct(:sid, NULL, NULL) AS pct"),
        {"sid": student_id},
    ).scalar()
    pct = float(db_pct) if db_pct is not None else 0.0

    return StudentDetailOut(
        **{
            **base.model_dump(),
            "overall_attendance_percentage": pct,
            "total_lectures": total_lectures,
            "present_lectures": present_lectures,
        },
        enrollments=enrollments,
        absent_lectures=absent_lectures,
        attendance_percentage=pct,
    )


def update_student(db: Session, student_id: int, payload: StudentUpdate) -> StudentOut:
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

    if payload.enrollment_no is not None and payload.enrollment_no != student.enrollment_no:
        dup = (
            db.query(Student)
            .filter(
                Student.enrollment_no == payload.enrollment_no,
                Student.student_id != student_id,
            )
            .first()
        )
        if dup:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Enrollment number already belongs to another student.",
            )
        student.enrollment_no = payload.enrollment_no

    if payload.email is not None:
        email_norm = payload.email.lower()
        if email_norm != student.email:
            dup = (
                db.query(Student)
                .filter(Student.email == email_norm, Student.student_id != student_id)
                .first()
            )
            if dup:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already belongs to another student.",
                )
            student.email = email_norm

    if payload.full_name is not None:
        student.full_name = payload.full_name.strip()
    if payload.phone is not None:
        student.phone = payload.phone.strip() or None
    if payload.admission_year is not None:
        student.admission_year = payload.admission_year

    commit_session(db, "Student update conflicts with existing data.")
    db.refresh(student)
    return _serialize_student(student)


def update_student_status(db: Session, student_id: int, is_active: bool) -> StudentOut:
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

    student.is_active = 1 if is_active else 0
    commit_session(db)
    db.refresh(student)
    return _serialize_student(student)


# --- Enrollments ---
def _serialize_enrollment(e: StudentSectionEnrollment) -> EnrollmentOut:
    return EnrollmentOut(
        enrollment_id=e.enrollment_id,
        student_id=e.student_id,
        enrollment_no=e.student.enrollment_no,
        student_name=e.student.full_name,
        section_id=e.section_id,
        academic_year_id=e.section.academic_year_id,
        year_label=e.section.academic_year.year_label,
        semester=e.section.semester,
        division=e.section.division,
        roll_number=e.roll_number,
        enrolled_from=e.enrolled_from,
        enrolled_to=e.enrolled_to,
        enrollment_status=e.enrollment_status,
    )


def list_enrollments(
    db: Session,
    academic_year_id: Optional[int] = None,
    semester: Optional[int] = None,
    section_id: Optional[int] = None,
    student_id: Optional[int] = None,
    enrollment_status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
) -> PaginatedResponse[EnrollmentOut]:
    query = (
        db.query(StudentSectionEnrollment)
        .join(StudentSectionEnrollment.student)
        .join(StudentSectionEnrollment.section)
        .options(
            joinedload(StudentSectionEnrollment.student),
            joinedload(StudentSectionEnrollment.section).joinedload(ClassSection.academic_year),
        )
    )
    if academic_year_id is not None:
        query = query.filter(ClassSection.academic_year_id == academic_year_id)
    if semester is not None:
        query = query.filter(ClassSection.semester == semester)
    if section_id is not None:
        query = query.filter(StudentSectionEnrollment.section_id == section_id)
    if student_id is not None:
        query = query.filter(StudentSectionEnrollment.student_id == student_id)
    if enrollment_status:
        query = query.filter(StudentSectionEnrollment.enrollment_status == enrollment_status)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Student.enrollment_no.ilike(term), Student.full_name.ilike(term))
        )

    query = query.order_by(
        ClassSection.academic_year_id.desc(),
        ClassSection.semester.asc(),
        ClassSection.division.asc(),
        Student.enrollment_no.asc(),
    )
    rows, total, total_pages = paginate_query(query, page, page_size)
    return PaginatedResponse(
        items=[_serialize_enrollment(e) for e in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def create_enrollment(db: Session, payload: EnrollmentCreate) -> EnrollmentOut:
    student = db.get(Student, payload.student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")

    section = (
        db.query(ClassSection)
        .options(joinedload(ClassSection.academic_year))
        .filter(ClassSection.section_id == payload.section_id)
        .first()
    )
    if not section:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Class section not found.")

    if payload.enrollment_status == "ACTIVE":
        existing_active = (
            db.query(StudentSectionEnrollment)
            .join(StudentSectionEnrollment.section)
            .filter(
                StudentSectionEnrollment.student_id == payload.student_id,
                ClassSection.academic_year_id == section.academic_year_id,
                StudentSectionEnrollment.enrollment_status == "ACTIVE",
            )
            .first()
        )
        if existing_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Student already has an ACTIVE enrollment in {section.academic_year.year_label}. "
                "Update or transfer the existing enrollment first.",
            )

    enrollment = StudentSectionEnrollment(
        student_id=payload.student_id,
        section_id=payload.section_id,
        roll_number=payload.roll_number.strip() if payload.roll_number else None,
        enrolled_from=payload.enrolled_from,
        enrolled_to=payload.enrolled_to,
        enrollment_status=payload.enrollment_status,
    )
    db.add(enrollment)
    commit_session(db, "Duplicate student section enrollment for this start date.")
    db.refresh(enrollment)
    return _serialize_enrollment(
        db.query(StudentSectionEnrollment)
        .options(
            joinedload(StudentSectionEnrollment.student),
            joinedload(StudentSectionEnrollment.section).joinedload(ClassSection.academic_year),
        )
        .filter(StudentSectionEnrollment.enrollment_id == enrollment.enrollment_id)
        .one()
    )


def update_enrollment(db: Session, enrollment_id: int, payload: EnrollmentUpdate) -> EnrollmentOut:
    enrollment = (
        db.query(StudentSectionEnrollment)
        .options(
            joinedload(StudentSectionEnrollment.student),
            joinedload(StudentSectionEnrollment.section).joinedload(ClassSection.academic_year),
        )
        .filter(StudentSectionEnrollment.enrollment_id == enrollment_id)
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found.")

    new_to = payload.enrolled_to if payload.enrolled_to is not None else enrollment.enrolled_to
    if new_to is not None and new_to < enrollment.enrolled_from:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="enrolled_to cannot be earlier than enrolled_from.",
        )

    if payload.roll_number is not None:
        enrollment.roll_number = payload.roll_number.strip() or None
    if payload.enrolled_to is not None:
        enrollment.enrolled_to = payload.enrolled_to
    if payload.enrollment_status is not None:
        enrollment.enrollment_status = payload.enrollment_status
        if (
            payload.enrollment_status in ("TRANSFERRED", "DROPPED", "COMPLETED")
            and enrollment.enrolled_to is None
        ):
            enrollment.enrolled_to = date.today()

    commit_session(db, "Unable to update enrollment.")
    db.refresh(enrollment)
    return _serialize_enrollment(enrollment)


def delete_student(db: Session, student_id: int) -> None:
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    run_and_commit(
        db,
        lambda: db.execute(delete(Student).where(Student.student_id == student_id)),
        "Cannot delete student with existing enrollments or attendance records.",
    )


def delete_professor(db: Session, professor_id: int) -> None:
    prof = db.get(Professor, professor_id)
    if not prof:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Professor not found.")
    uid = prof.user_id

    def _delete_prof_and_user() -> None:
        db.execute(delete(Professor).where(Professor.professor_id == professor_id))
        db.execute(delete(User).where(User.user_id == uid))

    run_and_commit(
        db,
        _delete_prof_and_user,
        "Cannot delete professor assigned to subject offerings or lectures.",
    )


def delete_subject(db: Session, subject_id: int) -> None:
    subject = db.get(Subject, subject_id)
    if not subject:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")
    run_and_commit(
        db,
        lambda: db.execute(delete(Subject).where(Subject.subject_id == subject_id)),
        "Cannot delete subject assigned to offerings or lectures.",
    )


def delete_offering(db: Session, offering_id: int) -> None:
    offering = db.get(SubjectOffering, offering_id)
    if not offering:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject offering not found.")
    run_and_commit(
        db,
        lambda: db.execute(delete(SubjectOffering).where(SubjectOffering.offering_id == offering_id)),
        "Cannot delete subject offering with existing lectures.",
    )
