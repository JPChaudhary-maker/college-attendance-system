"""Academic PDF report generator using ReportLab with clean white print styling."""

from datetime import datetime
import io
from typing import Any, Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.attendance import (
    MonthlyReportResponse,
    StudentIndividualReportResponse,
    SubjectDetailedReportResponse,
)

EMERALD_PRIMARY = colors.HexColor("#005235")
EMERALD_SOFT = colors.HexColor("#F1F5EF")
SLATE_DARK = colors.HexColor("#181D1A")
SLATE_MUTED = colors.HexColor("#3F4943")
BORDER_GRAY = colors.HexColor("#BFC9C0")
GRID_LIGHT = colors.HexColor("#E0E3DE")
STATUS_SUCCESS = colors.HexColor("#005235")
STATUS_GOOD = colors.HexColor("#1D4ED8")
STATUS_DANGER = colors.HexColor("#BA1A1A")


def _classify_status(pct: float, total_lectures: int = 1) -> str:
    if total_lectures <= 0:
        return "No Records"
    if pct >= 90.0:
        return "Excellent"
    if pct >= 75.0:
        return "Good"
    return "Shortage"


def _status_color(status_label: str) -> colors.Color:
    if status_label in {"Excellent", "PRESENT"}:
        return STATUS_SUCCESS
    if status_label == "Good":
        return STATUS_GOOD
    if status_label in {"Shortage", "ABSENT"}:
        return STATUS_DANGER
    return SLATE_MUTED


def _create_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "college": ParagraphStyle(
            "AttendCollege",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=SLATE_DARK,
        ),
        "department": ParagraphStyle(
            "AttendDepartment",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=EMERALD_PRIMARY,
        ),
        "title": ParagraphStyle(
            "AttendTitle",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            spaceBefore=6,
            spaceAfter=2,
            textColor=SLATE_DARK,
        ),
        "section": ParagraphStyle(
            "AttendSection",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=14,
            spaceBefore=10,
            spaceAfter=4,
            textColor=EMERALD_PRIMARY,
        ),
        "cell": ParagraphStyle(
            "AttendCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=SLATE_DARK,
        ),
        "cell_bold": ParagraphStyle(
            "AttendCellBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=SLATE_DARK,
        ),
        "kpi_label": ParagraphStyle(
            "AttendKpiLabel",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.5,
            leading=10,
            textColor=SLATE_MUTED,
        ),
        "kpi_value": ParagraphStyle(
            "AttendKpiValue",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=15,
            textColor=SLATE_DARK,
        ),
    }


def _safe_p(text_val: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(text_val if text_val is not None else "—")), style)


def _draw_footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setStrokeColor(BORDER_GRAY)
    canvas.setLineWidth(0.5)
    canvas.line(doc.leftMargin, 24, A4[0] - doc.rightMargin, 24)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(SLATE_MUTED)
    canvas.drawString(
        doc.leftMargin,
        13,
        "AttendDB · Department of Computer Science & Engineering",
    )
    canvas.drawRightString(A4[0] - doc.rightMargin, 13, f"Page {doc.page}")
    canvas.restoreState()


def _build_header_story(
    styles: dict[str, ParagraphStyle],
    report_title: str,
    department_name: str,
    meta_rows: list[tuple[str, str, str, str]],
) -> list[Any]:
    generated_on = datetime.now().strftime("%d %b %Y, %I:%M %p")
    elements: list[Any] = [
        _safe_p("INSTITUTE OF ENGINEERING & TECHNOLOGY", styles["college"]),
        _safe_p(f"Department of {department_name}", styles["department"]),
        _safe_p(report_title, styles["title"]),
    ]

    rule = Table([[""]], colWidths=[520])
    rule.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, -1), 1.5, EMERALD_PRIMARY),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(rule)

    rows_with_gen = list(meta_rows) + [
        ("Report Generated", generated_on, "Minimum Policy", "75.0% Required Attendance")
    ]
    formatted_meta = [
        [
            _safe_p(k1, styles["cell_bold"]),
            _safe_p(v1, styles["cell"]),
            _safe_p(k2, styles["cell_bold"]),
            _safe_p(v2, styles["cell"]),
        ]
        for k1, v1, k2, v2 in rows_with_gen
    ]
    meta_table = Table(formatted_meta, colWidths=[95, 165, 95, 165])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), EMERALD_SOFT),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 8))
    return elements


def _build_kpi_strip(
    styles: dict[str, ParagraphStyle],
    items: list[tuple[str, str]],
) -> Table:
    col_w = 520.0 / max(1, len(items))
    cells = [
        [
            _safe_p(label, styles["kpi_label"]),
            Spacer(1, 2),
            _safe_p(value, styles["kpi_value"]),
        ]
        for label, value in items
    ]
    tbl = Table([cells], colWidths=[col_w] * len(items))
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tbl


def _build_data_table(
    styles: dict[str, ParagraphStyle],
    headers: list[str],
    data_rows: list[list[Any]],
    col_widths: list[float],
    status_col_index: Optional[int] = None,
) -> Table:
    table_data: list[list[Any]] = [[_safe_p(h, styles["cell_bold"]) for h in headers]]
    for row in data_rows:
        rendered_row = []
        for idx, cell in enumerate(row):
            if status_col_index is not None and idx == status_col_index:
                st_style = ParagraphStyle(
                    f"StatusCell{idx}",
                    parent=styles["cell_bold"],
                    textColor=_status_color(str(cell)),
                )
                rendered_row.append(_safe_p(cell, st_style))
            else:
                rendered_row.append(_safe_p(cell, styles["cell"]))
        table_data.append(rendered_row)

    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), EMERALD_SOFT),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FAFBF9")]),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_GRAY),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, GRID_LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def _render_pdf(story: list[Any]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
    )
    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()


def generate_student_report_pdf(report: StudentIndividualReportResponse) -> bytes:
    """Build printable academic PDF for an individual student attendance report."""
    styles = _create_styles()
    sem_div = (
        f"Semester {report.student.semester} · Division {report.student.division}"
        if report.student.semester
        else "Not Assigned"
    )
    period_label = (
        f"{report.selected_month:02d}/{report.selected_year}"
        if report.selected_month and report.selected_year
        else (str(report.selected_year) if report.selected_year else "All Months")
    )

    story = _build_header_story(
        styles,
        "Individual Student Attendance Report",
        report.department_name,
        [
            ("Student Name", report.student.full_name, "Enrollment No", report.student.enrollment_no),
            ("Semester & Division", sem_div, "Roll Number", report.student.roll_number or "—"),
            ("Academic Year", report.year_label or "All Years", "Month Scope", period_label),
        ],
    )

    overall_status = _classify_status(
        report.overall_attendance_percentage, report.total_lectures_conducted
    )
    story.append(
        _build_kpi_strip(
            styles,
            [
                ("TOTAL LECTURES", str(report.total_lectures_conducted)),
                ("TOTAL PRESENT", str(report.total_present)),
                ("TOTAL ABSENT", str(report.total_absent)),
                ("OVERALL %", f"{report.overall_attendance_percentage:.2f}%"),
                ("ATTENDANCE STATUS", overall_status),
            ],
        )
    )

    story.append(_safe_p("Subject-wise Attendance Breakdown", styles["section"]))
    if report.subject_wise:
        sub_rows = [
            [
                r.subject_code,
                r.subject_name,
                str(r.total_lectures),
                str(r.present_count),
                str(r.absent_count),
                f"{r.attendance_percentage:.2f}%",
                _classify_status(r.attendance_percentage, r.total_lectures),
            ]
            for r in report.subject_wise
        ]
        story.append(
            _build_data_table(
                styles,
                ["Code", "Subject Name", "Total", "Present", "Absent", "Attendance %", "Status"],
                sub_rows,
                [60, 195, 45, 50, 48, 65, 57],
                status_col_index=6,
            )
        )
    else:
        story.append(_safe_p("No subject attendance records in this filter scope.", styles["cell"]))

    story.append(_safe_p("Monthly Attendance Breakdown", styles["section"]))
    if report.monthly_breakdown:
        m_rows = [
            [
                m.month_label,
                str(m.total_lectures),
                str(m.present_count),
                str(m.absent_count),
                f"{m.attendance_percentage:.2f}%",
                _classify_status(m.attendance_percentage, m.total_lectures),
            ]
            for m in report.monthly_breakdown
        ]
        story.append(
            _build_data_table(
                styles,
                ["Month", "Total Lectures", "Present", "Absent", "Attendance %", "Status"],
                m_rows,
                [140, 80, 70, 70, 85, 75],
                status_col_index=5,
            )
        )
    else:
        story.append(_safe_p("No monthly breakdown recorded.", styles["cell"]))

    story.append(_safe_p("Daily Attendance History", styles["section"]))
    if report.history:
        h_rows = [
            [
                item.lecture_date.strftime("%d %b %Y"),
                f"#{item.lecture_number}",
                f"{item.subject_code} - {item.subject_name}",
                item.topic or "—",
                item.professor_name,
                item.status,
            ]
            for item in report.history
        ]
        story.append(
            _build_data_table(
                styles,
                ["Date", "Lec", "Subject", "Topic", "Faculty", "Status"],
                h_rows,
                [66, 32, 145, 130, 92, 55],
                status_col_index=5,
            )
        )
    else:
        story.append(_safe_p("No closed lecture history entries found.", styles["cell"]))

    return _render_pdf(story)


def generate_monthly_report_pdf(
    report: MonthlyReportResponse,
    year_label: Optional[str] = None,
    subject_label: Optional[str] = None,
) -> bytes:
    """Build printable academic PDF for Monthly Class Attendance Report."""
    styles = _create_styles()
    sem_label = f"Semester {report.semester}" if report.semester else "All Semesters"
    div_label = f"Division {report.division}" if report.division else "All Divisions"

    story = _build_header_story(
        styles,
        f"Monthly Attendance Report — {report.month_label}",
        "Computer Science & Engineering",
        [
            ("Academic Year", year_label or "All Academic Years", "Selected Month", report.month_label),
            ("Class Scope", f"{sem_label} · {div_label}", "Subject Filter", subject_label or "All Subjects"),
        ],
    )

    story.append(
        _build_kpi_strip(
            styles,
            [
                ("TOTAL STUDENTS", str(report.total_students)),
                ("CONDUCTED LECTURES", str(report.total_working_lectures)),
                ("PRESENT COUNT", str(report.present_count)),
                ("ABSENT COUNT", str(report.absent_count)),
                ("AVG ATTENDANCE %", f"{report.average_attendance_percentage:.2f}%"),
                ("BELOW 75%", str(report.students_below_75_count)),
            ],
        )
    )

    if report.shortage_students:
        story.append(_safe_p("Attendance Shortage List (<75%)", styles["section"]))
        shortage_rows = [
            [
                r.enrollment_no,
                r.student_name,
                f"Sem {r.semester} · {r.division}",
                str(r.total_lectures),
                str(r.present_lectures),
                str(r.absent_lectures),
                f"{r.attendance_percentage:.2f}%",
                r.status,
            ]
            for r in report.shortage_students
        ]
        story.append(
            _build_data_table(
                styles,
                ["Enrollment No", "Student Name", "Class", "Total", "Present", "Absent", "Rate %", "Status"],
                shortage_rows,
                [80, 145, 58, 38, 45, 45, 54, 55],
                status_col_index=7,
            )
        )

    story.append(_safe_p(f"Monthly Student Report ({report.month_label})", styles["section"]))
    if report.student_rows:
        s_rows = [
            [
                r.enrollment_no,
                r.student_name,
                f"Sem {r.semester} · {r.division}",
                str(r.total_lectures),
                str(r.present_lectures),
                str(r.absent_lectures),
                f"{r.attendance_percentage:.2f}%",
                r.status,
            ]
            for r in report.student_rows
        ]
        story.append(
            _build_data_table(
                styles,
                ["Enrollment No", "Student Name", "Class", "Total", "Present", "Absent", "Rate %", "Status"],
                s_rows,
                [80, 145, 58, 38, 45, 45, 54, 55],
                status_col_index=7,
            )
        )
    else:
        story.append(_safe_p("No student records in this monthly selection.", styles["cell"]))

    if report.subject_comparison:
        story.append(_safe_p("Subject-wise Summary in Selected Month", styles["section"]))
        sub_rows = [
            [
                s.subject_code,
                s.subject_name,
                str(s.total_lectures),
                str(s.present_count),
                str(s.absent_count),
                f"{s.attendance_percentage:.2f}%",
            ]
            for s in report.subject_comparison
        ]
        story.append(
            _build_data_table(
                styles,
                ["Code", "Subject Name", "Lectures", "Present", "Absent", "Attendance %"],
                sub_rows,
                [70, 225, 55, 55, 50, 65],
            )
        )

    return _render_pdf(story)


def generate_subject_report_pdf(report: SubjectDetailedReportResponse) -> bytes:
    """Build printable academic PDF for Subject-Wise Attendance Report."""
    styles = _create_styles()
    fac_text = ", ".join(report.faculty_names) if report.faculty_names else "Assigned Department Faculty"
    div_text = f"Division {report.division}" if report.division else "All Divisions"

    story = _build_header_story(
        styles,
        f"Subject-Wise Attendance Report — {report.subject_code}",
        "Computer Science & Engineering",
        [
            ("Subject", f"{report.subject_code} · {report.subject_name}", "Faculty", fac_text),
            ("Academic Year", report.year_label or "All Years", "Class Scope", f"Semester {report.semester} · {div_text}"),
            ("Selected Period", report.month_label or "All Recorded Months", "Report Type", "Subject-Wise Analysis"),
        ],
    )

    story.append(
        _build_kpi_strip(
            styles,
            [
                ("TOTAL STUDENTS", str(report.total_students)),
                ("TOTAL LECTURES", str(report.total_lectures)),
                ("PRESENT COUNT", str(report.present_count)),
                ("ABSENT COUNT", str(report.absent_count)),
                ("AVERAGE %", f"{report.average_attendance_percentage:.2f}%"),
                ("BELOW 75%", str(report.students_below_75_count)),
            ],
        )
    )

    story.append(_safe_p("Student-wise Attendance Breakdown", styles["section"]))
    if report.student_rows:
        rows = [
            [
                r.enrollment_no,
                r.student_name,
                f"Sem {r.semester} · {r.division}",
                str(r.total_lectures),
                str(r.present_lectures),
                str(r.absent_lectures),
                f"{r.attendance_percentage:.2f}%",
                r.status,
            ]
            for r in report.student_rows
        ]
        story.append(
            _build_data_table(
                styles,
                ["Enrollment No", "Student Name", "Class", "Total", "Present", "Absent", "Rate %", "Status"],
                rows,
                [80, 145, 58, 38, 45, 45, 54, 55],
                status_col_index=7,
            )
        )
    else:
        story.append(_safe_p("No student records found for this subject filter.", styles["cell"]))

    return _render_pdf(story)
