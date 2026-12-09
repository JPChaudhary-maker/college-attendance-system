"""Dashboard analytics and attendance report routes."""

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin, require_professor
from app.database import get_db
from app.models.academic import AcademicYear, Subject
from app.models.user import Professor, User
from app.schemas.attendance import (
    AdminDashboardResponse,
    AttendanceHistoryReportResponse,
    AttendanceReportsResponse,
    DepartmentSettingsResponse,
    FilterContextResponse,
    MonthlyReportResponse,
    ProfessorDashboardResponse,
    StudentIndividualReportResponse,
    StudentMonthlyReportResponse,
    SubjectDetailedReportResponse,
)
from app.services import extended_reports_service, pdf_export_service, report_service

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


@router.get(
    "/reports/student/{student_id}/monthly",
    response_model=StudentMonthlyReportResponse,
)
def get_student_monthly_breakdown_report(
    student_id: int,
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_student_monthly_report(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        professor_id=prof_id,
    )


@router.get("/reports/subject", response_model=SubjectDetailedReportResponse)
def get_subject_detailed_attendance_report(
    subject_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_subject_detailed_report(
        db,
        subject_id=subject_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        year=year,
        month=month,
        date_from=date_from,
        date_to=date_to,
        professor_id=prof_id,
    )


@router.get(
    "/reports/attendance-history",
    response_model=AttendanceHistoryReportResponse,
)
def get_attendance_history_report_endpoint(
    student_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    attendance_status: Optional[str] = Query(default=None, pattern="^(PRESENT|ABSENT)$"),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)
    return extended_reports_service.get_attendance_history_report(
        db,
        student_id=student_id,
        academic_year_id=academic_year_id,
        semester=semester,
        division=division,
        subject_id=subject_id,
        year=year,
        month=month,
        date_from=date_from,
        date_to=date_to,
        attendance_status=attendance_status,
        search=search,
        professor_id=prof_id,
        page=page,
        page_size=page_size,
    )


@router.get("/reports/export/csv", summary="Unified CSV export for student, monthly, subject, or summary reports")
def export_unified_csv(
    report_type: str = Query(
        default="monthly",
        pattern="^(student|monthly|subject|attendance_history|student_wise|subject_wise|semester_wise|division_wise|date_wise|below_75)$",
    ),
    student_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    section_id: Optional[int] = Query(default=None, gt=0),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)

    if report_type == "student":
        if student_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="student_id is required when report_type=student.",
            )
        rep = extended_reports_service.get_student_individual_report(
            db,
            student_id=student_id,
            academic_year_id=academic_year_id,
            year=year,
            month=month,
            professor_id=prof_id,
        )
        csv_body = extended_reports_service.export_student_individual_csv(rep)
        filename = f"student_attendance_{rep.student.enrollment_no}.csv"
    elif report_type == "monthly":
        if year is None or month is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="year and month are required when report_type=monthly.",
            )
        rep = extended_reports_service.get_monthly_attendance_report(
            db,
            year=year,
            month=month,
            academic_year_id=academic_year_id,
            semester=semester,
            division=division,
            subject_id=subject_id,
            professor_id=prof_id,
        )
        csv_body = extended_reports_service.export_monthly_report_csv(rep)
        filename = f"monthly_attendance_{year}_{month:02d}.csv"
    elif report_type == "subject":
        rep = extended_reports_service.get_subject_detailed_report(
            db,
            subject_id=subject_id,
            academic_year_id=academic_year_id,
            semester=semester,
            division=division,
            year=year,
            month=month,
            date_from=date_from,
            date_to=date_to,
            professor_id=prof_id,
        )
        csv_body = extended_reports_service.export_subject_report_csv(rep)
        filename = f"subject_attendance_{rep.subject_code}.csv"
    elif report_type == "attendance_history":
        hist = extended_reports_service.get_attendance_history_report(
            db,
            student_id=student_id,
            academic_year_id=academic_year_id,
            semester=semester,
            division=division,
            subject_id=subject_id,
            year=year,
            month=month,
            date_from=date_from,
            date_to=date_to,
            professor_id=prof_id,
            page=1,
            page_size=500,
        )
        csv_body = extended_reports_service.export_attendance_history_csv(hist.items)
        filename = "attendance_history_report.csv"
    else:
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


@router.get("/reports/export/pdf", summary="Download formatted PDF report for student, monthly, or subject report")
def export_report_pdf(
    report_type: str = Query(default="monthly", pattern="^(student|monthly|subject)$"),
    student_id: Optional[int] = Query(default=None, gt=0),
    academic_year_id: Optional[int] = Query(default=None, gt=0),
    semester: Optional[int] = Query(default=None, ge=1, le=8),
    division: Optional[str] = Query(default=None),
    subject_id: Optional[int] = Query(default=None, gt=0),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prof_id = _professor_filter_for_user(current_user, db)

    if report_type == "student":
        if student_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="student_id is required when report_type=student.",
            )
        rep = extended_reports_service.get_student_individual_report(
            db,
            student_id=student_id,
            academic_year_id=academic_year_id,
            year=year,
            month=month,
            professor_id=prof_id,
        )
        pdf_bytes = pdf_export_service.generate_student_report_pdf(rep)
        filename = f"student_attendance_{rep.student.enrollment_no}.pdf"
    elif report_type == "monthly":
        if year is None or month is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="year and month are required when report_type=monthly.",
            )
        rep = extended_reports_service.get_monthly_attendance_report(
            db,
            year=year,
            month=month,
            academic_year_id=academic_year_id,
            semester=semester,
            division=division,
            subject_id=subject_id,
            professor_id=prof_id,
        )
        ay_obj = db.get(AcademicYear, academic_year_id) if academic_year_id is not None else None
        sub_obj = db.get(Subject, subject_id) if subject_id is not None else None
        sub_label = f"{sub_obj.subject_code} · {sub_obj.subject_name}" if sub_obj else None
        pdf_bytes = pdf_export_service.generate_monthly_report_pdf(
            rep,
            year_label=ay_obj.year_label if ay_obj else None,
            subject_label=sub_label,
        )
        filename = f"monthly_attendance_{year}_{month:02d}.pdf"
    else:
        rep = extended_reports_service.get_subject_detailed_report(
            db,
            subject_id=subject_id,
            academic_year_id=academic_year_id,
            semester=semester,
            division=division,
            year=year,
            month=month,
            date_from=date_from,
            date_to=date_to,
            professor_id=prof_id,
        )
        pdf_bytes = pdf_export_service.generate_subject_report_pdf(rep)
        filename = f"subject_attendance_{rep.subject_code}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
