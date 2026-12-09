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
import { DownloadIcon, PrinterIcon, RefreshIcon } from '../../components/common/Icons';
import {
  AlertBanner,
  AttendanceRateText,
  EmptyState,
  LoadingSpinner,
  MonoText,
  PageHeader,
  StandingBadge,
  StatCard,
  StatusBadge,
} from '../../components/common/UIPrimitives';
import { useChartTheme } from '../../context/ThemeContext';
import { getApiErrorMessage } from '../../services/api';
import { reportsApi } from '../../services/attendanceApi';
import { formatPercent, formatShortDate } from '../../utils/formatters';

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

export default function StudentReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialStudentId = searchParams.get('studentId') || '';
  const chartTheme = useChartTheme();

  const [ctx, setCtx] = useState(null);
  const [studentSearch, setStudentSearch] = useState('');
  const [selectedStudentId, setSelectedStudentId] = useState(initialStudentId);
  const [academicYearId, setAcademicYearId] = useState('');
  const [selectedYear, setSelectedYear] = useState('');
  const [selectedMonth, setSelectedMonth] = useState('');

  const [report, setReport] = useState(null);
  const [loadingCtx, setLoadingCtx] = useState(true);
  const [loadingReport, setLoadingReport] = useState(false);
  const [exporting, setExporting] = useState(false);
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

  const filteredStudents = useMemo(() => {
    const list = ctx?.students || [];
    const term = studentSearch.trim().toLowerCase();
    if (!term) return list;
    return list.filter(
      (s) =>
        s.enrollment_no.toLowerCase().includes(term) ||
        s.full_name.toLowerCase().includes(term)
    );
  }, [ctx, studentSearch]);

  useEffect(() => {
    if (!studentSearch.trim() || filteredStudents.length === 0) return;
    const stillVisible = filteredStudents.some(
      (s) => String(s.student_id) === String(selectedStudentId)
    );
    if (!stillVisible) {
      const nextId = String(filteredStudents[0].student_id);
      setSelectedStudentId(nextId);
      setSearchParams({ studentId: nextId });
    }
  }, [studentSearch, filteredStudents, selectedStudentId, setSearchParams]);

  const yearOptions = useMemo(() => {
    const yrs = new Set((ctx?.available_months || []).map((m) => m.year));
    const currentYear = new Date().getFullYear();
    yrs.add(currentYear);
    return Array.from(yrs).sort((a, b) => b - a);
  }, [ctx]);

  const loadReport = useCallback(async () => {
    if (!selectedStudentId) {
      setReport(null);
      return;
    }
    setLoadingReport(true);
    setError('');
    try {
      const params = {};
      if (academicYearId) params.academic_year_id = Number(academicYearId);
      if (selectedYear) params.year = Number(selectedYear);
      if (selectedMonth) params.month = Number(selectedMonth);
      const res = await reportsApi.getStudentIndividualReport(Number(selectedStudentId), params);
      setReport(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load individual student attendance report.'));
      setReport(null);
    } finally {
      setLoadingReport(false);
    }
  }, [selectedStudentId, academicYearId, selectedYear, selectedMonth]);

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
    setExporting(true);
    setError('');
    try {
      const params = {};
      if (academicYearId) params.academic_year_id = Number(academicYearId);
      if (selectedYear) params.year = Number(selectedYear);
      if (selectedMonth) params.month = Number(selectedMonth);
      const res = await reportsApi.exportStudentIndividualCsv(Number(selectedStudentId), params);
      const blob = new Blob([res.data], { type: 'text/csv' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute(
        'download',
        `student_attendance_${report?.student?.enrollment_no || selectedStudentId}.csv`
      );
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to export student report CSV.'));
    } finally {
      setExporting(false);
    }
  };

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
      label: 'Code',
      render: (r) => <span className="code-tag">{r.subject_code}</span>,
    },
    { key: 'subject_name', label: 'Subject' },
    {
      key: 'total_lectures',
      label: 'Total Lectures',
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_count',
      label: 'Present',
      render: (r) => <MonoText>{r.present_count}</MonoText>,
    },
    {
      key: 'absent_count',
      label: 'Absent',
      render: (r) => <MonoText>{r.absent_count}</MonoText>,
    },
    {
      key: 'attendance_percentage',
      label: 'Attendance %',
      render: (r) => (
        <div className="table-actions">
          <AttendanceRateText percentage={r.attendance_percentage} />
          <StandingBadge percentage={r.attendance_percentage} />
        </div>
      ),
    },
  ];

  const monthlyCols = [
    { key: 'month_label', label: 'Month' },
    {
      key: 'total_lectures',
      label: 'Total Lectures',
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_count',
      label: 'Present',
      render: (r) => <MonoText>{r.present_count}</MonoText>,
    },
    {
      key: 'absent_count',
      label: 'Absent',
      render: (r) => <MonoText>{r.absent_count}</MonoText>,
    },
    {
      key: 'attendance_percentage',
      label: 'Attendance %',
      render: (r) => (
        <div className="table-actions">
          <AttendanceRateText percentage={r.attendance_percentage} />
          <StandingBadge percentage={r.attendance_percentage} />
        </div>
      ),
    },
  ];

  const historyCols = [
    {
      key: 'lecture_date',
      label: 'Date',
      render: (r) => <MonoText>{formatShortDate(r.lecture_date)}</MonoText>,
    },
    {
      key: 'lecture_number',
      label: 'Lec #',
      render: (r) => <MonoText>#{r.lecture_number}</MonoText>,
    },
    {
      key: 'subject_code',
      label: 'Subject',
      render: (r) => (
        <span>
          <span className="code-tag">{r.subject_code}</span> {r.subject_name}
        </span>
      ),
    },
    { key: 'topic', label: 'Topic' },
    { key: 'professor_name', label: 'Faculty' },
    {
      key: 'status',
      label: 'Status',
      render: (r) => (
        <StatusBadge
          label={r.status}
          variant={r.status === 'PRESENT' ? 'success' : 'danger'}
          dot
        />
      ),
    },
    {
      key: 'remarks',
      label: 'Remarks',
      render: (r) => <span style={{ fontSize: 12 }}>{r.remarks || '—'}</span>,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Student Individual Attendance Report"
        subtitle="Inspect subject-wise breakdown, monthly trend, and session-level history for a student."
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
              className="btn btn-primary btn-with-icon"
              onClick={handleExportCsv}
              disabled={exporting || !report}
            >
              <DownloadIcon size={15} />
              <span>{exporting ? 'Exporting...' : 'Download CSV'}</span>
            </button>
          </div>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar no-print">
        <div className="form-group" style={{ minWidth: 180 }}>
          <label className="form-label">Filter Student List</label>
          <input
            type="text"
            className="form-control"
            placeholder="Name or CS2024..."
            value={studentSearch}
            onChange={(e) => setStudentSearch(e.target.value)}
          />
        </div>

        <div className="form-group" style={{ minWidth: 260 }}>
          <label className="form-label">Select Student *</label>
          <select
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
          <label className="form-label">Academic Year</label>
          <select
            className="form-control"
            value={academicYearId}
            onChange={(e) => setAcademicYearId(e.target.value)}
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
          <label className="form-label">Month</label>
          <select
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
          <label className="form-label">Calendar Year</label>
          <select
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

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => {
            setAcademicYearId('');
            setSelectedYear('');
            setSelectedMonth('');
            setStudentSearch('');
          }}
        >
          Reset Filters
        </button>
      </div>

      {loadingCtx || loadingReport ? (
        <LoadingSpinner label="Generating individual student report..." />
      ) : !report ? (
        <div className="card">
          <EmptyState
            title="Select a student to view their attendance report"
            description="Choose any enrolled student above to inspect subject-wise and monthly attendance metrics."
          />
        </div>
      ) : (
        <>
          <div className="card" style={{ marginBottom: 20 }}>
            <div className="card-header">
              <div>
                <div className="card-title">
                  {report.student.full_name} ({report.student.enrollment_no})
                </div>
                <div className="card-subtitle">
                  Department: {report.student.department_name}
                </div>
              </div>
              <div className="table-actions">
                <StatusBadge
                  label={report.student.is_active ? 'Active Student' : 'Inactive'}
                  variant={report.student.is_active ? 'success' : 'danger'}
                  dot
                />
                {!report.has_no_records ? (
                  <StandingBadge percentage={report.overall_attendance_percentage} />
                ) : null}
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
                <div className="detail-item-label">Semester &amp; Division</div>
                <div className="detail-item-value">
                  {report.student.semester
                    ? `Semester ${report.student.semester} · Division ${report.student.division}`
                    : 'Not Currently Enrolled'}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Roll Number</div>
                <div className="detail-item-value mono-cell">
                  {report.student.roll_number || '—'}
                </div>
              </div>
              <div>
                <div className="detail-item-label">Academic Year Scope</div>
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
              )}% below the 75.00% minimum requirement.`}
            />
          ) : null}

          {report.has_no_records ? (
            <AlertBanner
              type="info"
              message="No closed lecture attendance records were found for this student in the selected filter range."
            />
          ) : null}

          <div className="stats-grid-4" style={{ marginBottom: 24 }}>
            <StatCard
              label="Total Lectures"
              value={report.total_lectures_conducted}
              sub="Closed sessions in scope"
            />
            <StatCard
              label="Present Lectures"
              value={report.total_present}
              sub="Marked present"
              variant="success"
            />
            <StatCard
              label="Absent Lectures"
              value={report.total_absent}
              sub="Marked absent / missed"
              variant={report.total_absent > 0 ? 'danger' : 'neutral'}
            />
            <StatCard
              label="Overall Attendance %"
              value={formatPercent(report.overall_attendance_percentage)}
              sub={report.has_shortage ? 'Below 75% requirement' : 'Policy compliant'}
              variant={
                report.has_no_records
                  ? 'neutral'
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
                  <div className="card-subtitle">Comparison across enrolled subjects</div>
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
                  <div className="card-title">Monthly Attendance Trend</div>
                  <div className="card-subtitle">Month-by-month performance across academic year</div>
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
                <div className="card-title">Subject-wise Attendance Breakdown</div>
                <div className="card-subtitle">Computed from closed lectures on active enrollment dates</div>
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
                <div className="card-subtitle">Chronological monthly totals within selected academic year</div>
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
                <div className="card-title">Present &amp; Absent Lecture History</div>
                <div className="card-subtitle">Session-by-session ledger matching selected filters</div>
              </div>
            </div>
            <DataTable
              columns={historyCols}
              rows={report.history}
              rowKey={(r) => r.lecture_id}
              emptyTitle="No lecture history entries"
            />
          </div>
        </>
      )}
    </div>
  );
}
