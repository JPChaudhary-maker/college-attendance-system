"""ORM models for lectures, attendance, and attendance_audit."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, TIMESTAMP, UniqueConstraint, text
from sqlalchemy.dialects.mysql import INTEGER as MYSQL_INTEGER
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Lecture(Base):
    """Individual lecture session for a subject offering."""

    __tablename__ = "lectures"
    __table_args__ = (
        UniqueConstraint("offering_id", "lecture_number", name="uq_lecture_offering_number"),
    )

    lecture_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    offering_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("subject_offerings.offering_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    lecture_number: Mapped[int] = mapped_column(MYSQL_INTEGER(unsigned=True), nullable=False)
    lecture_date: Mapped[date] = mapped_column(Date, nullable=False)
    topic: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum("OPEN", "CLOSED", name="lecture_status_enum"),
        nullable=False,
        server_default=text("'OPEN'"),
    )
    created_by_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    closed_by_user_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    offering: Mapped["SubjectOffering"] = relationship(back_populates="lectures")
    attendance_records: Mapped[list["Attendance"]] = relationship(back_populates="lecture")


class Attendance(Base):
    """Per-student attendance mark for an individual lecture."""

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("lecture_id", "student_id", name="uq_attendance_lecture_student"),
    )

    attendance_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lecture_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("lectures.lecture_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.student_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        Enum("PRESENT", "ABSENT", name="attendance_status_enum"),
        nullable=False,
    )
    remarks: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    marked_by_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    marked_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    lecture: Mapped["Lecture"] = relationship(back_populates="attendance_records")
    student: Mapped["Student"] = relationship(back_populates="attendance_records")
    audit_entries: Mapped[list["AttendanceAudit"]] = relationship(back_populates="attendance")


class AttendanceAudit(Base):
    """Immutable audit log of attendance inserts and status changes."""

    __tablename__ = "attendance_audit"

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attendance_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("attendance.attendance_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    lecture_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("lectures.lecture_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.student_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    action_type: Mapped[str] = mapped_column(
        Enum("INSERT", "UPDATE", name="audit_action_enum"),
        nullable=False,
    )
    old_status: Mapped[Optional[str]] = mapped_column(
        Enum("PRESENT", "ABSENT", name="audit_old_status_enum"),
        nullable=True,
    )
    new_status: Mapped[str] = mapped_column(
        Enum("PRESENT", "ABSENT", name="audit_new_status_enum"),
        nullable=False,
    )
    changed_by_user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.user_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    change_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )

    attendance: Mapped["Attendance"] = relationship(back_populates="audit_entries")
