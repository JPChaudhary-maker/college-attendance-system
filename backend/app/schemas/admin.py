"""Pydantic schemas for academic years, sections, subjects, offerings, professors, students, and enrollments."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


# --- Academic Years ---
class AcademicYearCreate(BaseModel):
    year_label: str = Field(..., min_length=4, max_length=20, examples=["2025-26"])
    start_date: date
    end_date: date
    is_current: bool = False
    is_active: bool = True

    @field_validator("year_label")
    @classmethod
    def strip_label(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def check_dates(self) -> "AcademicYearCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be strictly after start_date.")
        return self


class AcademicYearUpdate(BaseModel):
    is_current: Optional[bool] = None
    is_active: Optional[bool] = None


class AcademicYearOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    academic_year_id: int
    year_label: str
    start_date: date
    end_date: date
    is_current: bool
    is_active: bool
    created_at: datetime


# --- Class Sections (Semesters & Divisions) ---
class ClassSectionCreate(BaseModel):
    academic_year_id: int = Field(..., gt=0)
    semester: int = Field(..., ge=1, le=8)
    division: str = Field(..., min_length=1, max_length=10)
    program_name: str = Field(
        default="B.Tech Computer Science & Engineering",
        min_length=2,
        max_length=100,
    )
    is_active: bool = True

    @field_validator("division")
    @classmethod
    def normalize_division(cls, v: str) -> str:
        cleaned = v.strip().upper()
        if not cleaned:
            raise ValueError("Division cannot be empty.")
        return cleaned


class ClassSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    section_id: int
    academic_year_id: int
    year_label: Optional[str] = None
    semester: int
    division: str
    program_name: str
    is_active: bool
    student_count: int = 0


class ClassSectionUpdate(BaseModel):
    program_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    is_active: Optional[bool] = None


# --- Subjects ---
class SubjectCreate(BaseModel):
    subject_code: str = Field(..., min_length=2, max_length=20)
    subject_name: str = Field(..., min_length=2, max_length=120)
    semester: int = Field(..., ge=1, le=8)
    credits: int = Field(default=4, ge=1, le=10)
    subject_type: Literal["THEORY", "LAB", "ELECTIVE"] = "THEORY"
    is_active: bool = True

    @field_validator("subject_code")
    @classmethod
    def normalize_code(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("subject_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        return v.strip()


class SubjectUpdate(BaseModel):
    subject_code: Optional[str] = Field(default=None, min_length=2, max_length=20)
    subject_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    semester: Optional[int] = Field(default=None, ge=1, le=8)
    credits: Optional[int] = Field(default=None, ge=1, le=10)
    subject_type: Optional[Literal["THEORY", "LAB", "ELECTIVE"]] = None
    is_active: Optional[bool] = None

    @field_validator("subject_code")
    @classmethod
    def normalize_code(cls, v: Optional[str]) -> Optional[str]:
        return v.strip().upper() if v is not None else None


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subject_id: int
    subject_code: str
    subject_name: str
    semester: int
    credits: int
    subject_type: str
    is_active: bool


# --- Professors ---
class AssignedSubjectBrief(BaseModel):
    offering_id: int
    subject_code: str
    subject_name: str
    semester: int
    division: str
    year_label: str
    is_active: bool


class ProfessorCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    employee_code: str = Field(..., min_length=2, max_length=30)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    designation: str = Field(default="Assistant Professor", min_length=2, max_length=80)
    department_name: str = Field(
        default="Computer Science & Engineering", min_length=2, max_length=100
    )
    password: str = Field(..., min_length=8, max_length=128)
    is_active: bool = True

    @field_validator("username", "employee_code", "full_name")
    @classmethod
    def strip_fields(cls, v: str) -> str:
        return v.strip()


class ProfessorUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    designation: Optional[str] = Field(default=None, min_length=2, max_length=80)
    department_name: Optional[str] = Field(default=None, min_length=2, max_length=100)
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class ProfessorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    professor_id: int
    user_id: int
    username: Optional[str] = None
    employee_code: str
    full_name: str
    email: str
    phone: Optional[str] = None
    designation: str
    department_name: str
    is_active: bool
    assigned_subjects: list[AssignedSubjectBrief] = []


# --- Subject Offerings ---
class SubjectOfferingCreate(BaseModel):
    subject_id: int = Field(..., gt=0)
    professor_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    is_active: bool = True


class SubjectOfferingUpdate(BaseModel):
    professor_id: Optional[int] = Field(default=None, gt=0)
    is_active: Optional[bool] = None


class SubjectOfferingOut(BaseModel):
    offering_id: int
    subject_id: int
    subject_code: str
    subject_name: str
    professor_id: int
    professor_name: str
    employee_code: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    is_active: bool
    total_lectures: int = 0


# --- Students & Enrollments ---
class StudentCreate(BaseModel):
    enrollment_no: str = Field(..., min_length=3, max_length=40)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=20)
    admission_year: int = Field(..., ge=2000, le=2100)
    is_active: bool = True

    @field_validator("enrollment_no", "full_name")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class StudentUpdate(BaseModel):
    enrollment_no: Optional[str] = Field(default=None, min_length=3, max_length=40)
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=20)
    admission_year: Optional[int] = Field(default=None, ge=2000, le=2100)


class StudentStatusUpdate(BaseModel):
    is_active: bool


class EnrollmentSummary(BaseModel):
    enrollment_id: int
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    roll_number: Optional[str] = None
    enrolled_from: date
    enrolled_to: Optional[date] = None
    enrollment_status: str


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    student_id: int
    enrollment_no: str
    full_name: str
    email: str
    phone: Optional[str] = None
    admission_year: int
    is_active: bool
    current_section: Optional[str] = None
    current_section_id: Optional[int] = None
    current_semester: Optional[int] = None
    current_division: Optional[str] = None
    current_year_label: Optional[str] = None
    roll_number: Optional[str] = None
    overall_attendance_percentage: float = 0.0
    total_lectures: int = 0
    present_lectures: int = 0


class StudentDetailOut(StudentOut):
    enrollments: list[EnrollmentSummary] = []
    total_lectures: int = 0
    present_lectures: int = 0
    absent_lectures: int = 0
    attendance_percentage: float = 0.0


class EnrollmentCreate(BaseModel):
    student_id: int = Field(..., gt=0)
    section_id: int = Field(..., gt=0)
    roll_number: Optional[str] = Field(default=None, max_length=20)
    enrolled_from: date
    enrolled_to: Optional[date] = None
    enrollment_status: Literal["ACTIVE", "TRANSFERRED", "COMPLETED", "DROPPED"] = "ACTIVE"

    @model_validator(mode="after")
    def check_dates(self) -> "EnrollmentCreate":
        if self.enrolled_to is not None and self.enrolled_to < self.enrolled_from:
            raise ValueError("enrolled_to cannot be earlier than enrolled_from.")
        return self


class EnrollmentUpdate(BaseModel):
    roll_number: Optional[str] = Field(default=None, max_length=20)
    enrolled_to: Optional[date] = None
    enrollment_status: Optional[Literal["ACTIVE", "TRANSFERRED", "COMPLETED", "DROPPED"]] = None


class EnrollmentOut(BaseModel):
    enrollment_id: int
    student_id: int
    enrollment_no: str
    student_name: str
    section_id: int
    academic_year_id: int
    year_label: str
    semester: int
    division: str
    roll_number: Optional[str] = None
    enrolled_from: date
    enrolled_to: Optional[date] = None
    enrollment_status: str
