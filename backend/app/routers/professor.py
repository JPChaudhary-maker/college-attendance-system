"""Professor and lecture attendance API routes."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_professor
from app.database import get_db
from app.models.user import Professor, User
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
)
from app.schemas.common import PaginatedResponse
from app.services import attendance_service

router = APIRouter(prefix="/api", tags=["Professor & Attendance"])


def _resolve_professor_scope(current_user: User, db: Session) -> Optional[int]:
    """Return professor_id when current user is a PROFESSOR, or None for ADMIN."""
    if current_user.role == "ADMIN":
        return None
    prof = db.query(Professor).filter(Professor.user_id == current_user.user_id).first()
    if prof is None or not bool(prof.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Professor profile is missing or deactivated.",
        )
    return prof.professor_id


@router.get("/professors/my-subjects", response_model=list[ProfessorSubjectOut])
def get_my_subjects(
    prof_ctx: tuple[User, Professor] = Depends(require_professor),
    db: Session = Depends(get_db),
):
    _user, professor = prof_ctx
    return attendance_service.get_professor_subjects(db, professor.professor_id)


@router.get("/professors/my-classes", response_model=list[ProfessorClassStudentOut])
def get_my_classes(
    section_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    enrollment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    prof_ctx: tuple[User, Professor] = Depends(require_professor),
    db: Session = Depends(get_db),
):
    _user, professor = prof_ctx
    return attendance_service.get_professor_classes(
        db,
        professor.professor_id,
        section_id=section_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        enrollment_status=enrollment_status,
        search=search,
    )


@router.get("/offerings/{offering_id}/roster", response_model=OfferingRosterPreviewOut)
def get_offering_roster_preview(
    offering_id: int,
    lecture_date: date = Query(default_factory=date.today),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.get_offering_roster_preview(
        db,
        offering_id=offering_id,
        lecture_date=lecture_date,
        professor_id=prof_id,
    )


@router.get("/lectures", response_model=PaginatedResponse[LectureOut])
def list_lectures(
    offering_id: Optional[int] = Query(default=None, gt=0),
    subject_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    professor_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    lecture_status: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_prof_id = _resolve_professor_scope(current_user, db)
    effective_prof_id = scoped_prof_id if scoped_prof_id is not None else professor_id
    return attendance_service.list_lectures(
        db,
        professor_id=effective_prof_id,
        offering_id=offering_id,
        subject_id=subject_id,
        section_id=section_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        lecture_status=lecture_status,
        date_from=date_from,
        date_to=date_to,
        year=year,
        month=month,
        student_id=student_id,
        page=page,
        page_size=page_size,
    )


@router.post("/lectures", response_model=LectureOut, status_code=status.HTTP_201_CREATED)
def create_lecture(
    payload: LectureCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.create_lecture(db, current_user.user_id, prof_id, payload)


@router.get("/lectures/{lecture_id}/roster", response_model=LectureRosterOut)
def get_lecture_roster(
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.get_lecture_roster(db, lecture_id, professor_id=prof_id)


@router.post("/lectures/{lecture_id}/attendance", response_model=BulkAttendanceResponse)
def submit_lecture_attendance(
    lecture_id: int,
    payload: BulkAttendanceRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.save_lecture_attendance(
        db, lecture_id, current_user.user_id, prof_id, payload
    )


@router.post("/lectures/{lecture_id}/close", response_model=LectureOut)
def close_lecture(
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.close_lecture(db, lecture_id, current_user.user_id, prof_id)


@router.put("/attendance/{attendance_id}", response_model=AttendanceRecordOut)
def update_attendance_record(
    attendance_id: int,
    payload: AttendanceSingleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.update_single_attendance(
        db, attendance_id, current_user.user_id, prof_id, payload
    )


@router.get("/attendance/records", response_model=PaginatedResponse[AttendanceStudentRecordOut])
def list_attendance_records(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    attendance_status: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.list_attendance_records(
        db,
        professor_id=prof_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        student_id=student_id,
        attendance_status=attendance_status,
        year=year,
        month=month,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/attendance/history", response_model=PaginatedResponse[LectureOut])
def get_attendance_history(
    offering_id: Optional[int] = Query(default=None, gt=0),
    subject_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    professor_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    lecture_status: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_prof_id = _resolve_professor_scope(current_user, db)
    effective_prof_id = scoped_prof_id if scoped_prof_id is not None else professor_id
    return attendance_service.list_lectures(
        db,
        professor_id=effective_prof_id,
        offering_id=offering_id,
        subject_id=subject_id,
        section_id=section_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        lecture_status=lecture_status,
        date_from=date_from,
        date_to=date_to,
        year=year,
        month=month,
        student_id=student_id,
        page=page,
        page_size=page_size,
    )


@router.get("/attendance/audit", response_model=PaginatedResponse[GlobalAttendanceAuditOut])
def list_global_audit_logs(
    lecture_id: Optional[int] = Query(default=None, gt=0),
    subject_id: Optional[int] = Query(default=None, gt=0),
    section_id: Optional[int] = Query(default=None, gt=0),
    action_type: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.list_global_audit_logs(
        db,
        professor_id=prof_id,
        lecture_id=lecture_id,
        subject_id=subject_id,
        section_id=section_id,
        action_type=action_type,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/attendance/audit/{lecture_id}", response_model=list[AttendanceAuditOut])
def get_attendance_audit(
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _resolve_professor_scope(current_user, db)
    return attendance_service.get_lecture_audit(db, lecture_id, professor_id=prof_id)
