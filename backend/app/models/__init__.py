"""SQLAlchemy ORM models matching the existing college_attendance_db schema."""

from app.models.academic import AcademicYear, ClassSection, Subject, SubjectOffering
from app.models.attendance import Attendance, AttendanceAudit, Lecture
from app.models.student import Student, StudentSectionEnrollment
from app.models.user import Professor, User

__all__ = [
    "AcademicYear",
    "Attendance",
    "AttendanceAudit",
    "ClassSection",
    "Lecture",
    "Professor",
    "Student",
    "StudentSectionEnrollment",
    "Subject",
    "SubjectOffering",
    "User",
]
