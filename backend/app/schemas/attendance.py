"""Pydantic schemas for professor views, lectures, attendance recording, and reports."""

from datetime import date, datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ProfessorSubjectOut(BaseModel):
    offering_id: int
    subject_id: int
    subject_code: str
    subject_name: str
    credits: int
    subject_type: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    total_lectures: int
    closed_lectures: int
    open_lectures: int


class ProfessorClassStudentOut(BaseModel):
    student_id: int
    enrollment_no: str
    full_name: str
    email: str
    phone: Optional[str] = None
    roll_number: Optional[str] = None
    section_id: int
    year_label: str
    semester: int
    division: str
    enrolled_from: date
    enrolled_to: Optional[date] = None
    enrollment_status: str
    student_is_active: bool
    overall_attendance_percentage: float = 0.0
    total_lectures: int = 0
    present_lectures: int = 0


class LectureCreate(BaseModel):
    offering_id: int = Field(..., gt=0)
    lecture_number: int = Field(..., ge=1, le=500)
    lecture_date: date
    topic: str = Field(..., min_length=2, max_length=200)


class LectureOut(BaseModel):
    lecture_id: int
    offering_id: int
    subject_id: int
    subject_code: str
    subject_name: str
    professor_id: int
    professor_name: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    lecture_number: int
    lecture_date: date
    topic: str
    status: str
    closed_at: Optional[datetime] = None
    expected_students: int = 0
    present_count: int = 0
    absent_count: int = 0
    attendance_percentage: float = 0.0


class RosterStudentItem(BaseModel):
    student_id: int
    enrollment_no: str
    full_name: str
    email: str
    phone: Optional[str] = None
    roll_number: Optional[str] = None
    enrollment_status: str
    attendance_id: Optional[int] = None
    status: Optional[Literal["PRESENT", "ABSENT"]] = None
    remarks: Optional[str] = None
    marked_at: Optional[datetime] = None


class LectureRosterOut(BaseModel):
    lecture: LectureOut
    students: list[RosterStudentItem]


class AttendanceMarkItem(BaseModel):
    student_id: int = Field(..., gt=0)
    status: Literal["PRESENT", "ABSENT"]
    remarks: Optional[str] = Field(default=None, max_length=255)


class BulkAttendanceRequest(BaseModel):
    records: list[AttendanceMarkItem] = Field(..., min_length=1)
    close_lecture: bool = False


class BulkAttendanceResponse(BaseModel):
    lecture_id: int
    lecture_status: str
    saved_count: int
    present_count: int
    absent_count: int
    attendance_percentage: float
    message: str


class AttendanceSingleUpdate(BaseModel):
    status: Literal["PRESENT", "ABSENT"]
    remarks: Optional[str] = Field(default=None, max_length=255)


class AttendanceRecordOut(BaseModel):
    attendance_id: int
    lecture_id: int
    student_id: int
    status: str
    remarks: Optional[str] = None
    marked_by_user_id: int
    marked_at: datetime


class AttendanceAuditOut(BaseModel):
    audit_id: int
    attendance_id: int
    lecture_id: int
    student_id: int
    enrollment_no: str
    student_name: str
    action_type: str
    old_status: Optional[str] = None
    new_status: str
    changed_by_name: str
    change_reason: Optional[str] = None
    changed_at: datetime


class GlobalAttendanceAuditOut(AttendanceAuditOut):
    subject_code: str
    subject_name: str
    semester: int
    division: str
    year_label: str
    lecture_number: int
    lecture_date: date
    changed_by_role: str


# --- Dashboard & Reports ---
class AttendanceTrendPoint(BaseModel):
    lecture_date: date
    total_lectures: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class SemesterStatItem(BaseModel):
    semester: int
    total_students: int
    total_lectures: int
    attendance_percentage: float


class DivisionCountItem(BaseModel):
    section_id: int
    year_label: str
    semester: int
    division: str
    student_count: int


class StudentAttendanceReportRow(BaseModel):
    student_id: int
    enrollment_no: str
    student_name: str
    year_label: str
    semester: int
    division: str
    total_lectures: int
    present_lectures: int
    absent_lectures: int
    attendance_percentage: float
    below_threshold: bool


class SubjectAttendanceReportRow(BaseModel):
    subject_id: int
    subject_code: str
    subject_name: str
    semester: int
    total_lectures: int
    total_records: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class DivisionAttendanceReportRow(BaseModel):
    section_id: int
    year_label: str
    semester: int
    division: str
    total_students: int
    total_lectures: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class MonthlyOverviewPoint(BaseModel):
    month_key: str
    month_label: str
    present_count: int
    absent_count: int
    attendance_percentage: float


class StudentNoRecordAlert(BaseModel):
    student_id: int
    enrollment_no: str
    student_name: str
    semester: Optional[int] = None
    division: Optional[str] = None
    roll_number: Optional[str] = None


class IncompleteClassAlert(BaseModel):
    lecture_id: int
    lecture_number: int
    lecture_date: date
    subject_code: str
    subject_name: str
    semester: int
    division: str
    professor_name: str
    expected_students: int
    marked_students: int
    status: str


class AdminDashboardResponse(BaseModel):
    total_students: int
    active_professors: int
    total_subjects: int
    total_classes: int = 0
    total_lectures: int
    closed_lectures: int
    present_students: int
    absent_students: int
    average_attendance: float
    today_attendance_percentage: float = 0.0
    today_lectures_count: int = 0
    students_below_75: int
    attendance_trend: list[AttendanceTrendPoint]
    semester_stats: list[SemesterStatItem]
    division_counts: list[DivisionCountItem]
    monthly_trend: list[MonthlyOverviewPoint] = []
    recent_lectures: list[LectureOut]
    below_75_students: list[StudentAttendanceReportRow] = []
    students_no_records: list[StudentNoRecordAlert] = []
    incomplete_classes: list[IncompleteClassAlert] = []


class ProfessorDashboardResponse(BaseModel):
    assigned_subjects_count: int
    assigned_sections_count: int
    active_professors: int = 0
    total_students: int = 0
    total_classes: int = 0
    total_lectures: int
    closed_lectures: int
    average_attendance: float
    today_attendance_percentage: float = 0.0
    today_lectures_count: int = 0
    present_students: int = 0
    absent_students: int = 0
    students_below_75_count: int
    assigned_offerings: list[ProfessorSubjectOut]
    recent_sessions: list[LectureOut]
    attendance_trend: list[AttendanceTrendPoint] = []
    monthly_trend: list[MonthlyOverviewPoint] = []
    semester_stats: list[SemesterStatItem] = []
    below_75_students: list[StudentAttendanceReportRow]
    students_no_records: list[StudentNoRecordAlert] = []
    incomplete_classes: list[IncompleteClassAlert] = []


class AttendanceReportsResponse(BaseModel):
    student_wise: list[StudentAttendanceReportRow]
    subject_wise: list[SubjectAttendanceReportRow]
    semester_wise: list[SemesterStatItem]
    division_wise: list[DivisionAttendanceReportRow]
    date_wise: list[AttendanceTrendPoint]
    below_75: list[StudentAttendanceReportRow]
    lecture_wise: list[LectureOut]


class StudentReportInfo(BaseModel):
    student_id: int
    enrollment_no: str
    full_name: str
    email: str
    phone: Optional[str] = None
    department_name: str
    year_label: Optional[str] = None
    semester: Optional[int] = None
    division: Optional[str] = None
    roll_number: Optional[str] = None
    is_active: bool


class StudentIndividualSubjectRow(BaseModel):
    subject_id: int
    subject_code: str
    subject_name: str
    total_lectures: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class StudentMonthlyBreakdownRow(BaseModel):
    year: int
    month: int
    month_key: str
    month_label: str
    total_lectures: int
    present_count: int
    absent_count: int
    attendance_percentage: float


class StudentAttendanceHistoryItem(BaseModel):
    attendance_id: Optional[int] = None
    lecture_id: int
    lecture_date: date
    lecture_number: int
    subject_code: str
    subject_name: str
    topic: str
    professor_name: str
    status: str
    remarks: Optional[str] = None
    marked_at: Optional[datetime] = None


class StudentIndividualReportResponse(BaseModel):
    student: StudentReportInfo
    department_name: str
    academic_year_id: Optional[int] = None
    year_label: Optional[str] = None
    selected_year: Optional[int] = None
    selected_month: Optional[int] = None
    total_lectures_conducted: int
    total_present: int
    total_absent: int
    overall_attendance_percentage: float
    has_shortage: bool
    has_no_records: bool
    subject_wise: list[StudentIndividualSubjectRow]
    monthly_breakdown: list[StudentMonthlyBreakdownRow]
    history: list[StudentAttendanceHistoryItem]
    available_months: list[dict[str, Any]] = []


class MonthlyStudentReportRow(BaseModel):
    student_id: int
    enrollment_no: str
    student_name: str
    semester: int
    division: str
    total_lectures: int
    present_lectures: int
    absent_lectures: int
    attendance_percentage: float
    status: str
    has_no_records: bool = False


class MonthlyDistributionBucket(BaseModel):
    label: str
    key: str
    count: int
    percentage: float


class MonthlyReportResponse(BaseModel):
    academic_year_id: Optional[int] = None
    year: int
    month: int
    month_label: str
    semester: Optional[int] = None
    division: Optional[str] = None
    subject_id: Optional[int] = None
    total_students: int = 0
    total_working_lectures: int
    open_lectures_count: int = 0
    total_attendance_entries: int
    present_count: int
    absent_count: int
    average_attendance_percentage: float
    students_below_75_count: int
    student_rows: list[MonthlyStudentReportRow]
    shortage_students: list[MonthlyStudentReportRow] = []
    daily_trend: list[AttendanceTrendPoint]
    subject_comparison: list[SubjectAttendanceReportRow]
    distribution: list[MonthlyDistributionBucket]
    monthly_overview: list[MonthlyOverviewPoint] = []
    available_months: list[dict[str, Any]] = []


class StudentMonthlyReportResponse(BaseModel):
    student: StudentReportInfo
    department_name: str
    academic_year_id: Optional[int] = None
    year_label: Optional[str] = None
    total_months: int
    overall_attendance_percentage: float
    monthly_breakdown: list[StudentMonthlyBreakdownRow]


class SubjectStudentReportRow(BaseModel):
    student_id: int
    enrollment_no: str
    student_name: str
    semester: int
    division: str
    total_lectures: int
    present_lectures: int
    absent_lectures: int
    attendance_percentage: float
    status: str
    has_no_records: bool = False


class SubjectDetailedReportResponse(BaseModel):
    subject_id: int
    subject_code: str
    subject_name: str
    semester: int
    academic_year_id: Optional[int] = None
    year_label: Optional[str] = None
    division: Optional[str] = None
    year: Optional[int] = None
    month: Optional[int] = None
    month_label: Optional[str] = None
    faculty_names: list[str] = []
    total_lectures: int
    total_students: int
    present_count: int
    absent_count: int
    average_attendance_percentage: float
    students_below_75_count: int
    student_rows: list[SubjectStudentReportRow]
    shortage_students: list[SubjectStudentReportRow] = []
    daily_trend: list[AttendanceTrendPoint]
    distribution: list[MonthlyDistributionBucket]


class AttendanceHistoryReportItem(BaseModel):
    lecture_id: int
    lecture_date: date
    lecture_number: int
    subject_id: int
    subject_code: str
    subject_name: str
    topic: str
    professor_name: str
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    student_id: int
    enrollment_no: str
    student_name: str
    status: str
    remarks: Optional[str] = None


class AttendanceHistoryReportResponse(BaseModel):
    total: int
    page: int
    page_size: int
    present_count: int
    absent_count: int
    items: list[AttendanceHistoryReportItem]


class AttendanceStudentRecordOut(BaseModel):
    attendance_id: int
    lecture_id: int
    lecture_number: int
    lecture_date: date
    lecture_status: str
    topic: str
    offering_id: int
    subject_id: int
    subject_code: str
    subject_name: str
    professor_id: int
    professor_name: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    student_id: int
    enrollment_no: str
    roll_number: Optional[str] = None
    student_name: str
    status: str
    remarks: Optional[str] = None
    marked_at: datetime


class FilterAcademicYear(BaseModel):
    academic_year_id: int
    year_label: str
    start_date: date
    end_date: date
    is_current: bool
    is_active: bool


class FilterOptionSection(BaseModel):
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    program_name: str


class FilterOptionSubject(BaseModel):
    subject_id: int
    subject_code: str
    subject_name: str
    semester: int


class FilterOptionStudent(BaseModel):
    student_id: int
    enrollment_no: str
    full_name: str
    academic_year_id: Optional[int] = None
    semester: Optional[int] = None
    division: Optional[str] = None
    year_label: Optional[str] = None
    is_active: bool


class FilterContextResponse(BaseModel):
    department_name: str
    academic_years: list[FilterAcademicYear]
    sections: list[FilterOptionSection]
    subjects: list[FilterOptionSubject]
    students: list[FilterOptionStudent]
    available_months: list[dict[str, Any]] = []


class DepartmentSettingsResponse(BaseModel):
    department_name: str
    department_code: str
    institution_type: str
    attendance_threshold: float
    current_academic_year: Optional[str] = None
    total_academic_years: int
    total_active_classes: int
    total_subjects: int
    total_faculty: int
    total_students: int


class ProfessorMarkingHistoryOut(BaseModel):
    professor_id: int
    employee_code: str
    full_name: str
    email: str
    designation: str
    department_name: str
    is_active: bool
    total_lectures_conducted: int
    closed_lectures_count: int
    open_lectures_count: int
    assigned_offerings: list[ProfessorSubjectOut]
    recent_lectures: list[LectureOut]
    recent_audit_actions: list[GlobalAttendanceAuditOut]


class OfferingRosterPreviewOut(BaseModel):
    offering_id: int
    subject_id: int
    subject_code: str
    subject_name: str
    professor_id: int
    professor_name: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    lecture_date: date
    suggested_lecture_number: int
    existing_lectures: list[LectureOut]
    students: list[RosterStudentItem]
