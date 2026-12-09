"""ORM models for academic_years, class_sections, subjects, and subject_offerings."""

from datetime import date, datetime

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, TIMESTAMP, UniqueConstraint, text
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AcademicYear(Base):
    """Academic calendar year (e.g. 2025-26)."""

    __tablename__ = "academic_years"

    academic_year_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    year_label: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("0"))
    is_active: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    sections: Mapped[list["ClassSection"]] = relationship(back_populates="academic_year")


class ClassSection(Base):
    """Semester and division within an academic year."""

    __tablename__ = "class_sections"
    __table_args__ = (
        UniqueConstraint("academic_year_id", "semester", "division", name="uq_section_year_sem_div"),
    )

    section_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    academic_year_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("academic_years.academic_year_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    semester: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False)
    division: Mapped[str] = mapped_column(String(10), nullable=False)
    program_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        server_default=text("'B.Tech Computer Science & Engineering'"),
    )
    is_active: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    academic_year: Mapped["AcademicYear"] = relationship(back_populates="sections")
    enrollments: Mapped[list["StudentSectionEnrollment"]] = relationship(back_populates="section")
    offerings: Mapped[list["SubjectOffering"]] = relationship(back_populates="section")


class Subject(Base):
    """Academic subject definition for a semester."""

    __tablename__ = "subjects"

    subject_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    subject_name: Mapped[str] = mapped_column(String(120), nullable=False)
    semester: Mapped[int] = mapped_column(TINYINT(unsigned=True), nullable=False)
    credits: Mapped[int] = mapped_column(
        TINYINT(unsigned=True), nullable=False, server_default=text("4")
    )
    subject_type: Mapped[str] = mapped_column(
        Enum("THEORY", "LAB", "ELECTIVE", name="subject_type_enum"),
        nullable=False,
        server_default=text("'THEORY'"),
    )
    is_active: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    offerings: Mapped[list["SubjectOffering"]] = relationship(back_populates="subject")


class SubjectOffering(Base):
    """Assignment of a subject and professor to a specific class section."""

    __tablename__ = "subject_offerings"
    __table_args__ = (
        UniqueConstraint("subject_id", "section_id", name="uq_offering_subject_section"),
    )

    offering_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("subjects.subject_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    professor_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("professors.professor_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    section_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("class_sections.section_id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    is_active: Mapped[int] = mapped_column(TINYINT(1), nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP, nullable=False, server_default=text("CURRENT_TIMESTAMP")
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
    )

    subject: Mapped["Subject"] = relationship(back_populates="offerings")
    professor: Mapped["Professor"] = relationship(back_populates="offerings")
    section: Mapped["ClassSection"] = relationship(back_populates="offerings")
    lectures: Mapped[list["Lecture"]] = relationship(back_populates="offering")
