"""Dashboard analytics and attendance report routes."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin, require_professor
from app.database import get_db
from app.models.user import Professor, User
from app.schemas.attendance import (
    AdminDashboardResponse,
    AttendanceReportsResponse,
    DepartmentSettingsResponse,
    FilterContextResponse,
    MonthlyReportResponse,
    ProfessorDashboardResponse,
    StudentIndividualReportResponse,
)
from app.services import extended_reports_service, report_service

router = APIRouter(prefix="/api", tags=["Dashboard & Reports"])


def _professor_filter_for_user(current_user: User, db: Session) -> Optional[int]:
    if current_user.role == "ADMIN":
        return None
    prof = db.query(Professor).filter(Professor.user_id == current_user.user_id).first()
    if prof is None or not bool(prof.is_active):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Professor profile is missing or deactivated.",
        )
    return prof.professor_id


@router.get("/dashboard/admin", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return report_service.get_admin_dashboard(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
    )


@router.get("/dashboard/professor", response_model=ProfessorDashboardResponse)
def get_professor_dashboard(
    prof_ctx: tuple[User, Professor] = Depends(require_professor),
    db: Session = Depends(get_db),
):
    _user, professor = prof_ctx
    return report_service.get_professor_dashboard(db, professor.professor_id)


@router.get("/reports/attendance", response_model=AttendanceReportsResponse)
def get_attendance_reports(
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return report_service.build_attendance_reports(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
        professor_id=prof_id,
        student_id=student_id,
        date_from=date_from,
        date_to=date_to,
    )


@router.get("/reports/attendance/export", summary="Export attendance report as CSV")
def export_attendance_reports_csv(
    report_type: str = Query(
        default="student_wise",
        pattern="^(student_wise|subject_wise|semester_wise|division_wise|date_wise|below_75)$",
    ),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    student_id: Optional[int] = Query(default=None, gt=0),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    reports = report_service.build_attendance_reports(
        db,
        academic_year_id=academic_year_id,
        semester=semester,
        section_id=section_id,
        division=division,
        subject_id=subject_id,
        professor_id=prof_id,
        student_id=student_id,
        date_from=date_from,
        date_to=date_to,
    )
    csv_body = report_service.export_reports_csv(reports, report_type=report_type)
    filename = f"attendance_report_{report_type}.csv"
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/filters/context", response_model=FilterContextResponse)
def get_filter_context(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_filter_context(db, professor_id=prof_id)


@router.get("/settings/department", response_model=DepartmentSettingsResponse)
def get_department_settings(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return extended_reports_service.get_department_settings_summary(db)


@router.get("/reports/student/{student_id}", response_model=StudentIndividualReportResponse)
def get_student_individual_report(
    student_id: int,
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_student_individual_report(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        year=year,
        month=month,
        professor_id=prof_id,
    )


@router.get("/reports/student/{student_id}/export", summary="Export individual student attendance report CSV")
def export_student_individual_report_csv(
    student_id: int,
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    report = extended_reports_service.get_student_individual_report(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        year=year,
        month=month,
        professor_id=prof_id,
    )
    csv_body = extended_reports_service.export_student_individual_csv(report)
    filename = f"student_attendance_{report.student.enrollment_no}.csv"
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/monthly", response_model=MonthlyReportResponse)
def get_monthly_attendance_report(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_monthly_attendance_report(
        db,
        year=year,
        month=month,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        professor_id=prof_id,
    )


@router.get("/reports/monthly/export", summary="Export monthly attendance report CSV")
def export_monthly_attendance_report_csv(
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    report = extended_reports_service.get_monthly_attendance_report(
        db,
        year=year,
        month=month,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        professor_id=prof_id,
    )
    csv_body = extended_reports_service.export_monthly_report_csv(report)
    filename = f"monthly_attendance_{year}_{month:02d}.csv"
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
