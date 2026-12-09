"""ORM models for students and student_section_enrollments."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, TIMESTAMP, UniqueConstraint, text
from sqlalchemy.dialects.mysql import SMALLINT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Student(Base):
    """Department student master record."""

    __tablename__ = "students"

    student_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    enrollment_no: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    admission_year: Mapped[int] = mapped_column(SMALLINT(unsigned=True), nullable=False)
    is_active: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    enrollments: Mapped[list["StudentSectionEnrollment"]] = relationship(back_populates="student")
    attendance_records: Mapped[list["Attendance"]] = relationship(back_populates="student")


class StudentSectionEnrollment(Base):
    """Date-bounded enrollment of a student in a semester/division section."""

    __tablename__ = "student_section_enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "section_id", "enrolled_from", name="uq_student_section_from"),
    )

    enrollment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.student_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    section_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("class_sections.section_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    roll_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    enrolled_from: Mapped[date] = mapped_column(Date, nullable=False)
    enrolled_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    enrollment_status: Mapped[str] = mapped_column(
        Enum("ACTIVE", "TRANSFERRED", "COMPLETED", "DROPPED", name="enrollment_status_enum"),
        nullable=False,
        server_default=text("'ACTIVE'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    student: Mapped["Student"] = relationship(back_populates="enrollments")
    section: Mapped["ClassSection"] = relationship(back_populates="enrollments")
