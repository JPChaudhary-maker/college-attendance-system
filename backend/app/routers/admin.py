"""Admin API routes for academic records, faculty, students, and enrollments."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AcademicYearCreate,
    AcademicYearOut,
    AcademicYearUpdate,
    ClassSectionCreate,
    ClassSectionOut,
    ClassSectionUpdate,
    EnrollmentCreate,
    EnrollmentOut,
    EnrollmentUpdate,
    ProfessorCreate,
    ProfessorOut,
    ProfessorUpdate,
    StudentCreate,
    StudentDetailOut,
    StudentOut,
    StudentStatusUpdate,
    StudentUpdate,
    SubjectCreate,
    SubjectOfferingCreate,
    SubjectOfferingOut,
    SubjectOfferingUpdate,
    SubjectOut,
    SubjectUpdate,
)
from app.schemas.attendance import ProfessorMarkingHistoryOut
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services import admin_service, extended_reports_service

router = APIRouter(prefix="/api", tags=["Admin Management"])


# --- Students ---
@router.get("/students", response_model=PaginatedResponse[StudentOut])
def list_students(
    search: Optional[str] = Query(default=None),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    is_active: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_students(
        db,
        search=search,
        semester=semester,
        division=division,
        academic_year_id=academic_year_id,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )


@router.post("/students", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
def create_student(
    payload: StudentCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_student(db, payload)


@router.get("/students/{student_id}", response_model=StudentDetailOut)
def get_student(
    student_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.get_student_detail(db, student_id)


@router.put("/students/{student_id}", response_model=StudentOut)
def update_student(
    student_id: int,
    payload: StudentUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_student(db, student_id, payload)


@router.patch("/students/{student_id}/status", response_model=StudentOut)
def update_student_status(
    student_id: int,
    payload: StudentStatusUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_student_status(db, student_id, payload.is_active)


@router.delete("/students/{student_id}", response_model=MessageResponse)
def delete_student(
    student_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin_service.delete_student(db, student_id)
    return MessageResponse(message="Student deleted successfully.")


# --- Professors ---
@router.get("/professors", response_model=PaginatedResponse[ProfessorOut])
def list_professors(
    search: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_professors(
        db, search=search, is_active=is_active, page=page, page_size=page_size
    )


@router.post("/professors", response_model=ProfessorOut, status_code=status.HTTP_201_CREATED)
def create_professor(
    payload: ProfessorCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_professor(db, payload)


@router.put("/professors/{professor_id}", response_model=ProfessorOut)
def update_professor(
    professor_id: int,
    payload: ProfessorUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_professor(db, professor_id, payload)


@router.delete("/professors/{professor_id}", response_model=MessageResponse)
def delete_professor(
    professor_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin_service.delete_professor(db, professor_id)
    return MessageResponse(message="Professor deleted successfully.")


@router.get("/professors/{professor_id}/marking-history", response_model=ProfessorMarkingHistoryOut)
def get_professor_marking_history(
    professor_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return extended_reports_service.get_professor_marking_history(db, professor_id)


# --- Academic Years ---
@router.get("/academic-years", response_model=list[AcademicYearOut])
def list_academic_years(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_academic_years(db)


@router.post("/academic-years", response_model=AcademicYearOut, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    payload: AcademicYearCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_academic_year(db, payload)


@router.patch("/academic-years/{academic_year_id}", response_model=AcademicYearOut)
def update_academic_year(
    academic_year_id: int,
    payload: AcademicYearUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_academic_year(db, academic_year_id, payload)


# --- Semesters & Divisions (Class Sections) ---
@router.get("/sections", response_model=list[ClassSectionOut])
def list_sections(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    is_active: Optional[bool] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_sections(
        db, academic_year_id=academic_year_id, semester=semester, is_active=is_active
    )


@router.post("/sections", response_model=ClassSectionOut, status_code=status.HTTP_201_CREATED)
def create_section(
    payload: ClassSectionCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_section(db, payload)


@router.patch("/sections/{section_id}", response_model=ClassSectionOut)
def update_section(
    section_id: int,
    payload: ClassSectionUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_section(db, section_id, payload)


@router.delete("/sections/{section_id}", response_model=MessageResponse)
def delete_section(
    section_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin_service.delete_section(db, section_id)
    return MessageResponse(message="Class section deleted successfully.")


# --- Subjects ---
@router.get("/subjects", response_model=list[SubjectOut])
def list_subjects(
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    is_active: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_subjects(
        db, semester=semester, is_active=is_active, search=search
    )


@router.post("/subjects", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_subject(db, payload)


@router.put("/subjects/{subject_id}", response_model=SubjectOut)
def update_subject(
    subject_id: int,
    payload: SubjectUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_subject(db, subject_id, payload)


@router.delete("/subjects/{subject_id}", response_model=MessageResponse)
def delete_subject(
    subject_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin_service.delete_subject(db, subject_id)
    return MessageResponse(message="Subject deleted successfully.")


# --- Subject Assignments (Offerings) ---
@router.get("/subject-offerings", response_model=list[SubjectOfferingOut])
def list_subject_offerings(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    professor_id: Optional[int] = Query(default=None, gt=0),
    subject_id: Optional[int] = Query(default=None, gt=0),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_offerings(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        professor_id=professor_id,
        subject_id=subject_id,
    )


@router.post("/subject-offerings", response_model=SubjectOfferingOut, status_code=status.HTTP_201_CREATED)
def create_subject_offering(
    payload: SubjectOfferingCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_offering(db, payload)


@router.patch("/subject-offerings/{offering_id}", response_model=SubjectOfferingOut)
def update_subject_offering(
    offering_id: int,
    payload: SubjectOfferingUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_offering(db, offering_id, payload)


@router.delete("/subject-offerings/{offering_id}", response_model=MessageResponse)
def delete_subject_offering(
    offering_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    admin_service.delete_offering(db, offering_id)
    return MessageResponse(message="Subject offering deleted successfully.")


# --- Student Section Enrollments ---
@router.get("/enrollments", response_model=PaginatedResponse[EnrollmentOut])
def list_enrollments(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    enrollment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.list_enrollments(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        student_id=student_id,
        enrollment_status=enrollment_status,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/enrollments", response_model=EnrollmentOut, status_code=status.HTTP_201_CREATED)
def create_enrollment(
    payload: EnrollmentCreate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.create_enrollment(db, payload)


@router.patch("/enrollments/{enrollment_id}", response_model=EnrollmentOut)
def update_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdate,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return admin_service.update_enrollment(db, enrollment_id, payload)
