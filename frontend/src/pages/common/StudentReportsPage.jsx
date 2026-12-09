import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import DataTable from '../../components/common/DataTable';
import {
  DownloadIcon,
  FileTextIcon,
  PrinterIcon,
  RefreshIcon,
} from '../../components/common/Icons';
import {
  AcademicPrintHeader,
  AlertBanner,
  AttendanceProgressCell,
  EmptyState,
  LoadingSpinner,
  MonoText,
  PageHeader,
  ReportStatusBadge,
  StatCard,
  StatusBadge,
} from '../../components/common/UIPrimitives';
import { useChartTheme } from '../../context/ThemeContext';
import { getApiErrorMessage } from '../../services/api';
import { reportsApi } from '../../services/attendanceApi';
import {
  formatPercent,
  formatShortDate,
  getReportStatusInfo,
  triggerBlobDownload,
} from '../../utils/formatters';

const MONTH_NAMES = [
  { value: 1, label: 'January' },
  { value: 2, label: 'February' },
  { value: 3, label: 'March' },
  { value: 4, label: 'April' },
  { value: 5, label: 'May' },
  { value: 6, label: 'June' },
  { value: 7, label: 'July' },
  { value: 8, label: 'August' },
  { value: 9, label: 'September' },
  { value: 10, label: 'October' },
  { value: 11, label: 'November' },
  { value: 12, label: 'December' },
];

const HISTORY_PAGE_SIZE = 10;

export default function StudentReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialStudentId = searchParams.get('studentId') || '';
  const chartTheme = useChartTheme();

  const [ctx, setCtx] = useState(null);
  const [nameSearch, setNameSearch] = useState('');
  const [enrollmentSearch, setEnrollmentSearch] = useState('');
  const [semesterFilter, setSemesterFilter] = useState('');
  const [divisionFilter, setDivisionFilter] = useState('');
  const [selectedStudentId, setSelectedStudentId] = useState(initialStudentId);
  const [academicYearId, setAcademicYearId] = useState('');
  const [selectedYear, setSelectedYear] = useState('');
  const [selectedMonth, setSelectedMonth] = useState('');

  const [historyStatusFilter, setHistoryStatusFilter] = useState('');
  const [historySubjectFilter, setHistorySubjectFilter] = useState('');
  const [historyPage, setHistoryPage] = useState(1);

  const [report, setReport] = useState(null);
  const [loadingCtx, setLoadingCtx] = useState(true);
  const [loadingReport, setLoadingReport] = useState(false);
  const [exportingCsv, setExportingCsv] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoadingCtx(true);
    reportsApi
      .getFilterContext()
      .then((res) => {
        if (cancelled) return;
        const data = res.data;
        setCtx(data);
        if (!initialStudentId && data?.students?.length > 0) {
          setSelectedStudentId(String(data.students[0].student_id));
        }
      })
      .catch((err) => {
        if (!cancelled) setError(getApiErrorMessage(err, 'Failed to load student filter options.'));
      })
      .finally(() => {
        if (!cancelled) setLoadingCtx(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialStudentId]);

  const semesterOptions = useMemo(() => {
    const secs = ctx?.sections || [];
    const filtered = academicYearId
      ? secs.filter((s) => String(s.academic_year_id) === String(academicYearId))
      : secs;
    return Array.from(new Set(filtered.map((s) => s.semester))).sort((a, b) => a - b);
  }, [ctx, academicYearId]);

  const divisionOptions = useMemo(() => {
    const secs = ctx?.sections || [];
    const filtered = secs.filter((s) => {
      if (academicYearId && String(s.academic_year_id) !== String(academicYearId)) return false;
      if (semesterFilter && String(s.semester) !== String(semesterFilter)) return false;
      return true;
    });
    return Array.from(new Set(filtered.map((s) => s.division))).sort();
  }, [ctx, academicYearId, semesterFilter]);

  const filteredStudents = useMemo(() => {
    const list = ctx?.students || [];
    const nameTerm = nameSearch.trim().toLowerCase();
    const enrTerm = enrollmentSearch.trim().toLowerCase();
    return list.filter((s) => {
      if (academicYearId && String(s.academic_year_id || '') !== String(academicYearId)) {
        return false;
      }
      if (semesterFilter && String(s.semester || '') !== String(semesterFilter)) return false;
      if (divisionFilter && String(s.division || '').toUpperCase() !== divisionFilter.toUpperCase()) {
        return false;
      }
      if (nameTerm && !s.full_name.toLowerCase().includes(nameTerm)) return false;
      if (enrTerm && !s.enrollment_no.toLowerCase().includes(enrTerm)) return false;
      return true;
    });
  }, [ctx, academicYearId, semesterFilter, divisionFilter, nameSearch, enrollmentSearch]);

  useEffect(() => {
    if (loadingCtx) return;
    const hasFilter =
      Boolean(nameSearch.trim()) ||
      Boolean(enrollmentSearch.trim()) ||
      Boolean(semesterFilter) ||
      Boolean(divisionFilter) ||
      Boolean(academicYearId);
    if (!hasFilter) return;

    if (filteredStudents.length === 0) {
      if (selectedStudentId) setSelectedStudentId('');
      return;
    }

    const stillVisible = filteredStudents.some(
      (s) => String(s.student_id) === String(selectedStudentId)
    );
    if (!stillVisible) {
      const nextId = String(filteredStudents[0].student_id);
      setSelectedStudentId(nextId);
      setSearchParams({ studentId: nextId });
    }
  }, [
    loadingCtx,
    nameSearch,
    enrollmentSearch,
    semesterFilter,
    divisionFilter,
    academicYearId,
    filteredStudents,
    selectedStudentId,
    setSearchParams,
  ]);

  const yearOptions = useMemo(() => {
    const yrs = new Set((ctx?.available_months || []).map((m) => m.year));
    yrs.add(new Date().getFullYear());
    return Array.from(yrs).sort((a, b) => b - a);
  }, [ctx]);

  const buildReportParams = useCallback(() => {
    const params = {};
    if (academicYearId) params.academic_year_id = Number(academicYearId);
    if (selectedYear) params.year = Number(selectedYear);
    if (selectedMonth) params.month = Number(selectedMonth);
    return params;
  }, [academicYearId, selectedYear, selectedMonth]);

  const loadReport = useCallback(async () => {
    if (!selectedStudentId) {
      setReport(null);
      return;
    }
    setLoadingReport(true);
    setError('');
    try {
      const res = await reportsApi.getStudentIndividualReport(
        Number(selectedStudentId),
        buildReportParams()
      );
      setReport(res.data);
      setHistoryPage(1);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load individual student attendance report.'));
      setReport(null);
    } finally {
      setLoadingReport(false);
    }
  }, [selectedStudentId, buildReportParams]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleStudentChange = (nextId) => {
    setSelectedStudentId(nextId);
    if (nextId) {
      setSearchParams({ studentId: nextId });
    } else {
      setSearchParams({});
    }
  };

  const handleExportCsv = async () => {
    if (!selectedStudentId) return;
    setExportingCsv(true);
    setError('');
    try {
      const res = await reportsApi.exportUnifiedCsv({
        report_type: 'student',
        student_id: Number(selectedStudentId),
        ...buildReportParams(),
      });
      triggerBlobDownload(
        res.data,
        `student_attendance_${report?.student?.enrollment_no || selectedStudentId}.csv`,
        'text/csv'
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to export student report CSV.'));
    } finally {
      setExportingCsv(false);
    }
  };

  const handleExportPdf = async () => {
    if (!selectedStudentId) return;
    setExportingPdf(true);
    setError('');
    try {
      const res = await reportsApi.exportPdf({
        report_type: 'student',
        student_id: Number(selectedStudentId),
        ...buildReportParams(),
      });
      triggerBlobDownload(
        res.data,
        `student_attendance_${report?.student?.enrollment_no || selectedStudentId}.pdf`,
        'application/pdf'
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to generate student attendance PDF.'));
    } finally {
      setExportingPdf(false);
    }
  };

  const handleResetFilters = () => {
    setNameSearch('');
    setEnrollmentSearch('');
    setSemesterFilter('');
    setDivisionFilter('');
    setAcademicYearId('');
    setSelectedYear('');
    setSelectedMonth('');
    setHistoryStatusFilter('');
    setHistorySubjectFilter('');
    if (ctx?.students?.length > 0) {
      const firstId = String(ctx.students[0].student_id);
      setSelectedStudentId(firstId);
      setSearchParams({ studentId: firstId });
    }
  };

  const filteredHistory = useMemo(() => {
    const rows = report?.history || [];
    return rows.filter((item) => {
      if (historyStatusFilter && item.status !== historyStatusFilter) return false;
      if (historySubjectFilter && item.subject_code !== historySubjectFilter) return false;
      return true;
    });
  }, [report, historyStatusFilter, historySubjectFilter]);

  const totalHistoryPages = Math.max(1, Math.ceil(filteredHistory.length / HISTORY_PAGE_SIZE));
  const pagedHistory = useMemo(() => {
    const start = (historyPage - 1) * HISTORY_PAGE_SIZE;
    return filteredHistory.slice(start, start + HISTORY_PAGE_SIZE);
  }, [filteredHistory, historyPage]);

  const tooltipStyle = {
    backgroundColor: chartTheme.tooltipBg,
    border: `1px solid ${chartTheme.tooltipBorder}`,
    borderRadius: 6,
    color: chartTheme.tooltipText,
    fontSize: 12,
  };

  const subjectCols = [
    {
      key: 'subject_code',
      label: 'Subject Code',
      sortable: true,
      render: (r) => <span className="code-tag">{r.subject_code}</span>,
    },
    { key: 'subject_name', label: 'Subject Name', sortable: true },
    {
      key: 'total_lectures',
      label: 'Total Lectures',
      sortable: true,
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_count',
      label: 'Present',
      sortable: true,
      render: (r) => <MonoText>{r.present_count}</MonoText>,
    },
    {
      key: 'absent_count',
      label: 'Absent',
      sortable: true,
      render: (r) => <MonoText>{r.absent_count}</MonoText>,
    },
    {
      key: 'attendance_percentage',
      label: 'Attendance Percentage',
      sortable: true,
      render: (r) => (
        <AttendanceProgressCell
          percentage={r.attendance_percentage}
          totalLectures={r.total_lectures}
        />
      ),
    },
    {
      key: 'status',
      label: 'Attendance Status',
      sortable: true,
      sortValue: (r) =>
        getReportStatusInfo(r.attendance_percentage, r.total_lectures).label,
      render: (r) => (
        <ReportStatusBadge
          percentage={r.attendance_percentage}
          totalLectures={r.total_lectures}
        />
      ),
    },
  ];

  const monthlyCols = [
    { key: 'month_label', label: 'Month', sortable: true, sortValue: (r) => r.month_key },
    {
      key: 'total_lectures',
      label: 'Total Lectures',
      sortable: true,
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_count',
      label: 'Present',
      sortable: true,
      render: (r) => <MonoText>{r.present_count}</MonoText>,
    },
    {
      key: 'absent_count',
      label: 'Absent',
      sortable: true,
      render: (r) => <MonoText>{r.absent_count}</MonoText>,
    },
    {
      key: 'attendance_percentage',
      label: 'Attendance Percentage',
      sortable: true,
      render: (r) => (
        <AttendanceProgressCell
          percentage={r.attendance_percentage}
          totalLectures={r.total_lectures}
        />
      ),
    },
    {
      key: 'status',
      label: 'Status',
      render: (r) => (
        <ReportStatusBadge
          percentage={r.attendance_percentage}
          totalLectures={r.total_lectures}
        />
      ),
    },
  ];

  const historyCols = [
    {
      key: 'lecture_date',
      label: 'Date',
      sortable: true,
      render: (r) => <MonoText>{formatShortDate(r.lecture_date)}</MonoText>,
    },
    {
      key: 'subject_code',
      label: 'Subject',
      sortable: true,
      render: (r) => (
        <span>
          <span className="code-tag">{r.subject_code}</span> {r.subject_name}
        </span>
      ),
    },
    {
      key: 'lecture_number',
      label: 'Lecture Number',
      sortable: true,
      render: (r) => <MonoText>Lecture #{r.lecture_number}</MonoText>,
    },
    { key: 'topic', label: 'Topic' },
    { key: 'professor_name', label: 'Faculty' },
    {
      key: 'status',
      label: 'Attendance Status',
      sortable: true,
      render: (r) => (
        <StatusBadge
          label={r.status}
          variant={r.status === 'PRESENT' ? 'success' : 'danger'}
          dot
        />
      ),
    },
  ];

  const selectedMonthLabel = selectedMonth
    ? MONTH_NAMES.find((m) => String(m.value) === String(selectedMonth))?.label
    : null;

  return (
    <div>
      <PageHeader
        title="Student Reports"
        subtitle="Individual attendance metrics, subject-wise performance, monthly trend, and daily lecture history."
        actions={
          <div className="table-actions no-print">
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={loadReport}
              disabled={loadingReport || !selectedStudentId}
            >
              <RefreshIcon size={15} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={() => window.print()}
              disabled={!report}
            >
              <PrinterIcon size={15} />
              <span>Print Report</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={handleExportCsv}
              disabled={exportingCsv || !report}
            >
              <DownloadIcon size={15} />
              <span>{exportingCsv ? 'Exporting...' : 'Export CSV'}</span>
            </button>
            <button
              type="button"
              className="btn btn-primary btn-with-icon"
              onClick={handleExportPdf}
              disabled={exportingPdf || !report}
            >
              <FileTextIcon size={15} />
              <span>{exportingPdf ? 'Generating PDF...' : 'Download PDF'}</span>
            </button>
          </div>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar no-print">
        <div className="form-group" style={{ minWidth: 165 }}>
          <label className="form-label" htmlFor="sr-name-search">
            Search by Name
          </label>
          <input
            id="sr-name-search"
            type="text"
            className="form-control"
            placeholder="Student name..."
            value={nameSearch}
            onChange={(e) => setNameSearch(e.target.value)}
          />
        </div>

        <div className="form-group" style={{ minWidth: 165 }}>
          <label className="form-label" htmlFor="sr-enr-search">
            Search Enrollment No.
          </label>
          <input
            id="sr-enr-search"
            type="text"
            className="form-control"
            placeholder="e.g. CS2024001"
            value={enrollmentSearch}
            onChange={(e) => setEnrollmentSearch(e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sr-ay-filter">
            Academic Year
          </label>
          <select
            id="sr-ay-filter"
            className="form-control"
            value={academicYearId}
            onChange={(e) => {
              setAcademicYearId(e.target.value);
              setDivisionFilter('');
            }}
          >
            <option value="">All Academic Years</option>
            {(ctx?.academic_years || []).map((y) => (
              <option key={y.academic_year_id} value={y.academic_year_id}>
                {y.year_label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sr-sem-filter">
            Semester
          </label>
          <select
            id="sr-sem-filter"
            className="form-control"
            value={semesterFilter}
            onChange={(e) => {
              setSemesterFilter(e.target.value);
              setDivisionFilter('');
            }}
          >
            <option value="">All Semesters</option>
            {semesterOptions.map((sem) => (
              <option key={sem} value={sem}>
                Semester {sem}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sr-div-filter">
            Division
          </label>
          <select
            id="sr-div-filter"
            className="form-control"
            value={divisionFilter}
            onChange={(e) => setDivisionFilter(e.target.value)}
          >
            <option value="">All Divisions</option>
            {divisionOptions.map((div) => (
              <option key={div} value={div}>
                Division {div}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group" style={{ minWidth: 250, flex: '1 1 250px' }}>
          <label className="form-label" htmlFor="sr-student-select">
            Select Student ({filteredStudents.length})
          </label>
          <select
            id="sr-student-select"
            className="form-control"
            value={selectedStudentId}
            onChange={(e) => handleStudentChange(e.target.value)}
            disabled={loadingCtx}
          >
            <option value="">Choose a student...</option>
            {filteredStudents.map((s) => (
              <option key={s.student_id} value={s.student_id}>
                {s.enrollment_no} — {s.full_name}
                {s.semester ? ` (Sem ${s.semester} Div ${s.division})` : ''}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sr-month-filter">
            Month Scope
          </label>
          <select
            id="sr-month-filter"
            className="form-control"
            value={selectedMonth}
            onChange={(e) => setSelectedMonth(e.target.value)}
          >
            <option value="">All Months</option>
            {MONTH_NAMES.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="sr-year-filter">
            Calendar Year
          </label>
          <select
            id="sr-year-filter"
            className="form-control"
            value={selectedYear}
            onChange={(e) => setSelectedYear(e.target.value)}
          >
            <option value="">All Years</option>
            {yearOptions.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        <button type="button" className="btn btn-secondary" onClick={handleResetFilters}>
          Reset Filters
        </button>
      </div>

      {loadingCtx || loadingReport ? (
        <LoadingSpinner label="Generating individual student report..." />
      ) : !report ? (
        <div className="card">
          <EmptyState
            title="Select a student to generate their attendance report"
            description={
              filteredStudents.length === 0
                ? 'No students matched your current search/semester/division filters.'
                : 'Choose any enrolled student above to inspect subject-wise, monthly, and daily attendance records.'
            }
          />
        </div>
      ) : (
        <>
          <AcademicPrintHeader
            reportTitle="Individual Student Attendance Report"
            departmentName={report.department_name}
            metaRows={[
              { label: 'Student Name', value: report.student.full_name },
              { label: 'Enrollment No.', value: report.student.enrollment_no },
              {
                label: 'Semester & Division',
                value: report.student.semester
                  ? `Semester ${report.student.semester} · Division ${report.student.division}`
                  : 'Not Enrolled',
              },
              { label: 'Academic Year', value: report.year_label || 'All Academic Years' },
              {
                label: 'Selected Month',
                value: selectedMonthLabel
                  ? `${selectedMonthLabel}${selectedYear ? ` ${selectedYear}` : ''}`
                  : selectedYear || 'All Recorded Months',
              },
            ]}
          />

          <div className="card" style={{ marginBottom: 20 }}>
            <div className="card-header">
              <div>
                <div className="card-title">
                  {report.student.full_name} ({report.student.enrollment_no})
                </div>
                <div className="card-subtitle">Department of {report.student.department_name}</div>
              </div>
              <div className="table-actions">
                <StatusBadge
                  label={report.student.is_active ? 'Active Student' : 'Inactive'}
                  variant={report.student.is_active ? 'success' : 'danger'}
                  dot
                />
                <ReportStatusBadge
                  percentage={report.overall_attendance_percentage}
                  totalLectures={report.total_lectures_conducted}
                />
              </div>
            </div>

            <div className="detail-list">
              <div>
                <div className="detail-item-label">Student Name</div>
                <div className="detail-item-value">{report.student.full_name}</div>
              </div>
              <div>
                <div className="detail-item-label">Enrollment Number</div>
                <div className="detail-item-value mono-cell">{report.student.enrollment_no}</div>
              </div>
              <div>
                <div className="detail-item-label">Department</div>
                <div className="detail-item-value">{report.student.department_name}</div>
              </div>
              <div>
                <div className="detail-item-label">Semester</div>
                <div className="detail-item-value">
                  {report.student.semester ? `Semester ${report.student.semester}` : '—'}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Division</div>
                <div className="detail-item-value">
                  {report.student.division ? `Division ${report.student.division}` : '—'}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Academic Year</div>
                <div className="detail-item-value mono-cell">
                  {report.year_label || 'All Years'}
                </div>
              </div>
            </div>
          </div>

          {report.has_shortage ? (
            <AlertBanner
              type="warning"
              message={`Attendance Shortage Warning: ${report.student.full_name} is at ${formatPercent(
                report.overall_attendance_percentage
              )}, which is ${(75 - report.overall_attendance_percentage).toFixed(
                2
              )}% below the 75.00% minimum threshold.`}
            />
          ) : null}

          {report.has_no_records ? (
            <AlertBanner
              type="info"
              message="No closed lecture attendance records were found for this student in the selected filter scope."
            />
          ) : null}

          <div className="stats-grid-4" style={{ marginBottom: 24 }}>
            <StatCard
              label="Total Lectures Conducted"
              value={report.total_lectures_conducted}
              hint="Closed sessions in scope"
            />
            <StatCard
              label="Total Present"
              value={report.total_present}
              hint="Present marks recorded"
              variant="success"
            />
            <StatCard
              label="Total Absent"
              value={report.total_absent}
              hint="Absent / missed sessions"
              variant={report.total_absent > 0 ? 'danger' : 'default'}
            />
            <StatCard
              label="Overall Attendance Percentage"
              value={formatPercent(report.overall_attendance_percentage)}
              hint={
                report.has_no_records
                  ? 'No closed lectures yet'
                  : report.has_shortage
                  ? 'Shortage (<75%)'
                  : 'Meets 75% requirement'
              }
              variant={
                report.has_no_records
                  ? 'default'
                  : report.overall_attendance_percentage >= 75
                  ? 'success'
                  : 'warning'
              }
            />
          </div>

          <div className="grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">Subject-wise Attendance %</div>
                  <div className="card-subtitle">Subject performance across closed sessions</div>
                </div>
              </div>
              {report.subject_wise.length === 0 ? (
                <EmptyState title="No subject records available" />
              ) : (
                <div style={{ width: '100%', height: 240 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={report.subject_wise}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="subject_code"
                        tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                        axisLine={{ stroke: chartTheme.axisLine }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        unit="%"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                        axisLine={{ stroke: chartTheme.axisLine }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Attendance %']}
                      />
                      <Bar
                        dataKey="attendance_percentage"
                        fill={chartTheme.primary}
                        radius={[4, 4, 0, 0]}
                        maxBarSize={56}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">Monthly Attendance Percentage Trend</div>
                  <div className="card-subtitle">Month-by-month attendance trajectory</div>
                </div>
              </div>
              {report.monthly_breakdown.length === 0 ? (
                <EmptyState title="No monthly data available" />
              ) : (
                <div style={{ width: '100%', height: 240 }}>
                  <ResponsiveContainer>
                    <LineChart
                      data={report.monthly_breakdown}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="month_label"
                        tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                        axisLine={{ stroke: chartTheme.axisLine }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        unit="%"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                        axisLine={{ stroke: chartTheme.axisLine }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Attendance %']}
                      />
                      <Line
                        type="monotone"
                        dataKey="attendance_percentage"
                        stroke={chartTheme.primary}
                        strokeWidth={2}
                        dot={{ r: 4, fill: chartTheme.primary }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <div>
                <div className="card-title">Subject-wise Attendance Table</div>
                <div className="card-subtitle">
                  Excellent (&ge;90%), Good (75%–89.99%), Shortage (&lt;75%)
                </div>
              </div>
            </div>
            <DataTable
              columns={subjectCols}
              rows={report.subject_wise}
              rowKey={(r) => r.subject_id}
              emptyTitle="No subject breakdown available"
            />
          </div>

          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <div>
                <div className="card-title">Monthly Attendance Breakdown</div>
                <div className="card-subtitle">
                  Month-by-month totals calculated strictly from closed lectures in each month
                </div>
              </div>
            </div>
            <DataTable
              columns={monthlyCols}
              rows={report.monthly_breakdown}
              rowKey={(r) => r.month_key}
              emptyTitle="No monthly breakdown recorded"
            />
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <div className="card-title">Daily Attendance History</div>
                <div className="card-subtitle">
                  {filteredHistory.length} session record(s) matching selected scope
                </div>
              </div>

              <div className="table-actions no-print">
                <select
                  aria-label="Filter history by subject"
                  className="form-control"
                  value={historySubjectFilter}
                  onChange={(e) => {
                    setHistorySubjectFilter(e.target.value);
                    setHistoryPage(1);
                  }}
                >
                  <option value="">All Subjects</option>
                  {report.subject_wise.map((s) => (
                    <option key={s.subject_id} value={s.subject_code}>
                      {s.subject_code} · {s.subject_name}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Filter history by status"
                  className="form-control"
                  value={historyStatusFilter}
                  onChange={(e) => {
                    setHistoryStatusFilter(e.target.value);
                    setHistoryPage(1);
                  }}
                >
                  <option value="">All Statuses</option>
                  <option value="PRESENT">Present Only</option>
                  <option value="ABSENT">Absent Only</option>
                </select>
              </div>
            </div>

            <DataTable
              columns={historyCols}
              rows={pagedHistory}
              rowKey={(r) => r.lecture_id}
              page={historyPage}
              totalPages={totalHistoryPages}
              totalItems={filteredHistory.length}
              onPageChange={setHistoryPage}
              emptyTitle="No daily attendance history entries"
              emptyDescription="Adjust filters above if a specific subject or month has zero closed lectures."
            />
          </div>
        </>
      )}
    </div>
  );
}
