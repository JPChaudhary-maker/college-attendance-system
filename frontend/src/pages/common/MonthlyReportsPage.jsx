import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import DataTable from '../../components/common/DataTable';
import {
  BarChartIcon,
  BookOpenIcon,
  DownloadIcon,
  FileTextIcon,
  PrinterIcon,
  RefreshIcon,
  SearchIcon,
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
} from '../../components/common/UIPrimitives';
import { useAuth } from '../../context/AuthContext';
import { useChartTheme } from '../../context/ThemeContext';
import { getApiErrorMessage } from '../../services/api';
import { reportsApi } from '../../services/attendanceApi';
import {
  formatPercent,
  formatShortDate,
  triggerBlobDownload,
} from '../../utils/formatters';

const MONTH_OPTIONS = [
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

const TABLE_PAGE_SIZE = 10;

function distributionColor(key, chartTheme) {
  if (key === 'EXCELLENT') return chartTheme.primary;
  if (key === 'GOOD') return '#2563eb';
  if (key === 'SHORTAGE') return chartTheme.error;
  return chartTheme.axisText;
}

export default function MonthlyReportsPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const chartTheme = useChartTheme();
  const isProf = user?.role === 'PROFESSOR';

  const [reportMode, setReportMode] = useState('monthly'); // 'monthly' | 'subject'
  const [ctx, setCtx] = useState(null);
  const [filters, setFilters] = useState({
    academic_year_id: '',
    year: new Date().getFullYear(),
    month: new Date().getMonth() + 1,
    semester: '',
    division: '',
    subject_id: '',
  });
  const [subjectMonthScope, setSubjectMonthScope] = useState('all'); // 'all' | 'selected'
  const [initializedPeriod, setInitializedPeriod] = useState(false);

  const [monthlyReport, setMonthlyReport] = useState(null);
  const [subjectReport, setSubjectReport] = useState(null);
  const [tableSearch, setTableSearch] = useState('');
  const [tablePage, setTablePage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [exportingCsv, setExportingCsv] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    reportsApi
      .getFilterContext()
      .then((res) => {
        if (cancelled) return;
        const data = res.data;
        setCtx(data);
        const curAy = (data?.academic_years || []).find((y) => y.is_current);
        const latestMonth = (data?.available_months || [])[0];
        setFilters((prev) => ({
          ...prev,
          academic_year_id: curAy ? String(curAy.academic_year_id) : prev.academic_year_id,
          year: latestMonth ? latestMonth.year : prev.year,
          month: latestMonth ? latestMonth.month : prev.month,
        }));
        setInitializedPeriod(true);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(getApiErrorMessage(err, 'Failed to load monthly report filters.'));
          setInitializedPeriod(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const divisions = useMemo(() => {
    const secs = (ctx?.sections || []).filter((s) => {
      if (filters.academic_year_id && String(s.academic_year_id) !== String(filters.academic_year_id)) {
        return false;
      }
      if (filters.semester && String(s.semester) !== String(filters.semester)) {
        return false;
      }
      return true;
    });
    return Array.from(new Set(secs.map((s) => s.division))).sort();
  }, [ctx, filters.academic_year_id, filters.semester]);

  const filteredSubjects = useMemo(() => {
    const subs = ctx?.subjects || [];
    return filters.semester
      ? subs.filter((s) => String(s.semester) === String(filters.semester))
      : subs;
  }, [ctx, filters.semester]);

  const yearChoices = useMemo(() => {
    const set = new Set((ctx?.available_months || []).map((m) => m.year));
    set.add(new Date().getFullYear());
    set.add(Number(filters.year));
    return Array.from(set).sort((a, b) => b - a);
  }, [ctx, filters.year]);

  const activeSubjectIdForSubjectMode = useMemo(() => {
    if (filters.subject_id) return Number(filters.subject_id);
    if (filteredSubjects.length > 0) return Number(filteredSubjects[0].subject_id);
    return undefined;
  }, [filters.subject_id, filteredSubjects]);

  const buildMonthlyParams = useCallback(
    () => ({
      year: Number(filters.year),
      month: Number(filters.month),
      ...(filters.academic_year_id ? { academic_year_id: Number(filters.academic_year_id) } : {}),
      ...(filters.semester ? { semester: Number(filters.semester) } : {}),
      ...(filters.division ? { division: filters.division } : {}),
      ...(filters.subject_id ? { subject_id: Number(filters.subject_id) } : {}),
    }),
    [filters]
  );

  const buildSubjectParams = useCallback(() => {
    const params = {};
    if (activeSubjectIdForSubjectMode) params.subject_id = activeSubjectIdForSubjectMode;
    if (filters.academic_year_id) params.academic_year_id = Number(filters.academic_year_id);
    if (filters.semester) params.semester = Number(filters.semester);
    if (filters.division) params.division = filters.division;
    if (subjectMonthScope === 'selected') {
      params.year = Number(filters.year);
      params.month = Number(filters.month);
    }
    return params;
  }, [activeSubjectIdForSubjectMode, filters, subjectMonthScope]);

  const loadActiveReport = useCallback(async () => {
    if (!initializedPeriod) return;
    setLoading(true);
    setError('');
    try {
      if (reportMode === 'monthly') {
        const res = await reportsApi.getMonthlyReport(buildMonthlyParams());
        setMonthlyReport(res.data);
      } else {
        const res = await reportsApi.getSubjectReport(buildSubjectParams());
        setSubjectReport(res.data);
      }
      setTablePage(1);
    } catch (err) {
      setError(
        getApiErrorMessage(
          err,
          reportMode === 'monthly'
            ? 'Failed to load monthly attendance report.'
            : 'Failed to load subject-wise attendance report.'
        )
      );
    } finally {
      setLoading(false);
    }
  }, [initializedPeriod, reportMode, buildMonthlyParams, buildSubjectParams]);

  useEffect(() => {
    loadActiveReport();
  }, [loadActiveReport]);

  const handleExportCsv = async () => {
    setExportingCsv(true);
    setError('');
    try {
      const params =
        reportMode === 'monthly'
          ? { report_type: 'monthly', ...buildMonthlyParams() }
          : { report_type: 'subject', ...buildSubjectParams() };
      const res = await reportsApi.exportUnifiedCsv(params);
      const filename =
        reportMode === 'monthly'
          ? `monthly_attendance_${filters.year}_${String(filters.month).padStart(2, '0')}.csv`
          : `subject_attendance_${subjectReport?.subject_code || 'report'}.csv`;
      triggerBlobDownload(res.data, filename, 'text/csv');
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to export CSV report.'));
    } finally {
      setExportingCsv(false);
    }
  };

  const handleExportPdf = async () => {
    setExportingPdf(true);
    setError('');
    try {
      const params =
        reportMode === 'monthly'
          ? { report_type: 'monthly', ...buildMonthlyParams() }
          : { report_type: 'subject', ...buildSubjectParams() };
      const res = await reportsApi.exportPdf(params);
      const filename =
        reportMode === 'monthly'
          ? `monthly_attendance_${filters.year}_${String(filters.month).padStart(2, '0')}.pdf`
          : `subject_attendance_${subjectReport?.subject_code || 'report'}.pdf`;
      triggerBlobDownload(res.data, filename, 'application/pdf');
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to generate PDF report.'));
    } finally {
      setExportingPdf(false);
    }
  };

  const activeReport = reportMode === 'monthly' ? monthlyReport : subjectReport;

  const filteredStudentRows = useMemo(() => {
    const rows = activeReport?.student_rows || [];
    const term = tableSearch.trim().toLowerCase();
    if (!term) return rows;
    return rows.filter(
      (r) =>
        r.enrollment_no.toLowerCase().includes(term) ||
        r.student_name.toLowerCase().includes(term)
    );
  }, [activeReport, tableSearch]);

  const totalTablePages = Math.max(1, Math.ceil(filteredStudentRows.length / TABLE_PAGE_SIZE));
  const pagedStudentRows = useMemo(() => {
    const start = (tablePage - 1) * TABLE_PAGE_SIZE;
    return filteredStudentRows.slice(start, start + TABLE_PAGE_SIZE);
  }, [filteredStudentRows, tablePage]);

  const tooltipStyle = {
    backgroundColor: chartTheme.tooltipBg,
    border: `1px solid ${chartTheme.tooltipBorder}`,
    borderRadius: 6,
    color: chartTheme.tooltipText,
    fontSize: 12,
  };

  const dailyData = useMemo(
    () =>
      (activeReport?.daily_trend || []).map((d) => ({
        ...d,
        dateLabel: formatShortDate(d.lecture_date),
      })),
    [activeReport]
  );

  const presentAbsentData = useMemo(
    () => [
      {
        label: 'Present',
        count: activeReport?.present_count || 0,
        color: chartTheme.primary,
      },
      {
        label: 'Absent',
        count: activeReport?.absent_count || 0,
        color: chartTheme.error,
      },
    ],
    [activeReport, chartTheme.primary, chartTheme.error]
  );

  const studentColumns = [
    {
      key: 'enrollment_no',
      label: 'Enrollment Number',
      sortable: true,
      render: (r) => <MonoText>{r.enrollment_no}</MonoText>,
    },
    {
      key: 'student_name',
      label: 'Student Name',
      sortable: true,
      render: (r) => (
        <div>
          <div style={{ fontWeight: 500 }}>{r.student_name}</div>
          <div style={{ fontSize: 12, color: 'var(--on-surface-variant)' }}>
            Sem {r.semester} · Div {r.division}
          </div>
        </div>
      ),
    },
    {
      key: 'total_lectures',
      label: 'Total Lectures',
      sortable: true,
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_lectures',
      label: 'Present',
      sortable: true,
      render: (r) => <MonoText>{r.present_lectures}</MonoText>,
    },
    {
      key: 'absent_lectures',
      label: 'Absent',
      sortable: true,
      render: (r) => <MonoText>{r.absent_lectures}</MonoText>,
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
      sortable: true,
      render: (r) => (
        <ReportStatusBadge
          percentage={r.attendance_percentage}
          totalLectures={r.total_lectures}
        />
      ),
    },
  ];

  const handleOpenStudentReport = (row) => {
    navigate(
      isProf
        ? `/professor/student-reports?studentId=${row.student_id}`
        : `/admin/student-reports?studentId=${row.student_id}`
    );
  };

  const selectedAyLabel =
    (ctx?.academic_years || []).find(
      (y) => String(y.academic_year_id) === String(filters.academic_year_id)
    )?.year_label || 'All Academic Years';

  const selectedSubjectLabel = filters.subject_id
    ? (() => {
        const sub = (ctx?.subjects || []).find(
          (s) => String(s.subject_id) === String(filters.subject_id)
        );
        return sub ? `${sub.subject_code} · ${sub.subject_name}` : 'Selected Subject';
      })()
    : 'All Subjects';

  return (
    <div>
      <PageHeader
        title="Monthly & Subject Reports"
        subtitle="Strict month-filtered attendance reports, dynamic charts, shortage analysis, and subject-wise performance."
        actions={
          <div className="table-actions no-print">
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={loadActiveReport}
              disabled={loading}
            >
              <RefreshIcon size={15} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={() => window.print()}
              disabled={!activeReport}
            >
              <PrinterIcon size={15} />
              <span>Print Report</span>
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={handleExportCsv}
              disabled={exportingCsv || !activeReport}
            >
              <DownloadIcon size={15} />
              <span>{exportingCsv ? 'Exporting...' : 'Export CSV'}</span>
            </button>
            <button
              type="button"
              className="btn btn-primary btn-with-icon"
              onClick={handleExportPdf}
              disabled={exportingPdf || !activeReport}
            >
              <FileTextIcon size={15} />
              <span>{exportingPdf ? 'Generating PDF...' : 'Download PDF'}</span>
            </button>
          </div>
        }
      />

      <div className="tabs-header-row no-print">
        <div className="tabs-bar" role="tablist" aria-label="Report type tabs">
          <button
            type="button"
            role="tab"
            aria-selected={reportMode === 'monthly'}
            className={`tab-btn ${reportMode === 'monthly' ? 'active' : ''}`}
            onClick={() => setReportMode('monthly')}
          >
            <BarChartIcon size={15} />
            <span>Monthly Class Report</span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={reportMode === 'subject'}
            className={`tab-btn ${reportMode === 'subject' ? 'active' : ''}`}
            onClick={() => setReportMode('subject')}
          >
            <BookOpenIcon size={15} />
            <span>Subject-wise Report</span>
          </button>
        </div>
      </div>

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar no-print">
        <div className="form-group">
          <label className="form-label" htmlFor="mr-ay-filter">
            Academic Year
          </label>
          <select
            id="mr-ay-filter"
            className="form-control"
            value={filters.academic_year_id}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                academic_year_id: e.target.value,
                division: '',
              }))
            }
          >
            <option value="">All Academic Years</option>
            {(ctx?.academic_years || []).map((y) => (
              <option key={y.academic_year_id} value={y.academic_year_id}>
                {y.year_label}
              </option>
            ))}
          </select>
        </div>

        {reportMode === 'subject' ? (
          <div className="form-group">
            <label className="form-label" htmlFor="mr-period-scope">
              Period Scope
            </label>
            <select
              id="mr-period-scope"
              className="form-control"
              value={subjectMonthScope}
              onChange={(e) => setSubjectMonthScope(e.target.value)}
            >
              <option value="all">All Recorded Months</option>
              <option value="selected">Filter by Month</option>
            </select>
          </div>
        ) : null}

        {reportMode === 'monthly' || subjectMonthScope === 'selected' ? (
          <>
            <div className="form-group">
              <label className="form-label" htmlFor="mr-month-filter">
                Month *
              </label>
              <select
                id="mr-month-filter"
                className="form-control"
                value={filters.month}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, month: Number(e.target.value) }))
                }
              >
                {MONTH_OPTIONS.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="mr-year-filter">
                Year *
              </label>
              <select
                id="mr-year-filter"
                className="form-control"
                value={filters.year}
                onChange={(e) =>
                  setFilters((f) => ({ ...f, year: Number(e.target.value) }))
                }
              >
                {yearChoices.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </div>
          </>
        ) : null}

        <div className="form-group">
          <label className="form-label" htmlFor="mr-sem-filter">
            Semester
          </label>
          <select
            id="mr-sem-filter"
            className="form-control"
            value={filters.semester}
            onChange={(e) =>
              setFilters((f) => ({
                ...f,
                semester: e.target.value,
                division: '',
                subject_id: '',
              }))
            }
          >
            <option value="">All Semesters</option>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
              <option key={s} value={s}>
                Semester {s}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="mr-div-filter">
            Division
          </label>
          <select
            id="mr-div-filter"
            className="form-control"
            value={filters.division}
            onChange={(e) =>
              setFilters((f) => ({ ...f, division: e.target.value }))
            }
          >
            <option value="">All Divisions</option>
            {divisions.map((div) => (
              <option key={div} value={div}>
                Division {div}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group" style={{ minWidth: 210 }}>
          <label className="form-label" htmlFor="mr-sub-filter">
            {reportMode === 'monthly' ? 'Subject (Optional)' : 'Subject *'}
          </label>
          <select
            id="mr-sub-filter"
            className="form-control"
            value={
              reportMode === 'subject'
                ? activeSubjectIdForSubjectMode || ''
                : filters.subject_id
            }
            onChange={(e) =>
              setFilters((f) => ({ ...f, subject_id: e.target.value }))
            }
          >
            {reportMode === 'monthly' ? (
              <option value="">All Subjects</option>
            ) : filteredSubjects.length === 0 ? (
              <option value="">No subjects available</option>
            ) : null}
            {filteredSubjects.map((s) => (
              <option key={s.subject_id} value={s.subject_id}>
                {s.subject_code} · {s.subject_name}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => {
            const latestMonth = (ctx?.available_months || [])[0];
            const curAy = (ctx?.academic_years || []).find((y) => y.is_current);
            setFilters({
              academic_year_id: curAy ? String(curAy.academic_year_id) : '',
              year: latestMonth ? latestMonth.year : new Date().getFullYear(),
              month: latestMonth ? latestMonth.month : new Date().getMonth() + 1,
              semester: '',
              division: '',
              subject_id: '',
            });
            setSubjectMonthScope('all');
            setTableSearch('');
          }}
        >
          Reset
        </button>
      </div>

      {loading && !activeReport ? (
        <LoadingSpinner
          label={
            reportMode === 'monthly'
              ? 'Calculating monthly attendance report...'
              : 'Generating subject-wise report...'
          }
        />
      ) : reportMode === 'monthly' && monthlyReport ? (
        <>
          <AcademicPrintHeader
            reportTitle={`Monthly Class Attendance Report — ${monthlyReport.month_label}`}
            metaRows={[
              { label: 'Academic Year', value: selectedAyLabel },
              { label: 'Selected Month', value: monthlyReport.month_label },
              {
                label: 'Semester & Division',
                value: `${
                  monthlyReport.semester
                    ? `Semester ${monthlyReport.semester}`
                    : 'All Semesters'
                } · ${
                  monthlyReport.division
                    ? `Division ${monthlyReport.division}`
                    : 'All Divisions'
                }`,
              },
              { label: 'Subject Scope', value: selectedSubjectLabel },
            ]}
          />

          <div className="stats-grid-6">
            <StatCard
              label="Total Students"
              value={monthlyReport.total_students}
              hint="Enrolled in scope"
            />
            <StatCard
              label="Lectures Conducted"
              value={monthlyReport.total_working_lectures}
              hint={monthlyReport.month_label}
            />
            <StatCard
              label="Present Count"
              value={monthlyReport.present_count}
              hint="Marked present"
              variant="success"
            />
            <StatCard
              label="Absent Count"
              value={monthlyReport.absent_count}
              hint="Marked absent"
              variant={monthlyReport.absent_count > 0 ? 'danger' : 'default'}
            />
            <StatCard
              label="Average Attendance"
              value={formatPercent(monthlyReport.average_attendance_percentage)}
              hint={`${monthlyReport.total_attendance_entries} total entries`}
              variant={
                monthlyReport.average_attendance_percentage >= 75
                  ? 'success'
                  : 'warning'
              }
            />
            <StatCard
              label="Students Below 75%"
              value={monthlyReport.students_below_75_count}
              hint="Shortage flagged"
              variant={
                monthlyReport.students_below_75_count > 0 ? 'warning' : 'success'
              }
            />
          </div>

          <div className="grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">1. Daily Attendance Trend</div>
                  <div className="card-subtitle">
                    Session-by-session percentage across {monthlyReport.month_label}
                  </div>
                </div>
              </div>
              {dailyData.length === 0 ? (
                <EmptyState title="No closed sessions in this month" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <LineChart
                      data={dailyData}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="dateLabel"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        unit="%"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Attendance %']}
                      />
                      <Line
                        type="monotone"
                        dataKey="attendance_percentage"
                        name="Attendance %"
                        stroke={chartTheme.primary}
                        strokeWidth={2}
                        dot={{ r: 3, fill: chartTheme.primary }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">2. Present vs Absent Comparison</div>
                  <div className="card-subtitle">
                    Total marks recorded in {monthlyReport.month_label}
                  </div>
                </div>
              </div>
              {monthlyReport.present_count + monthlyReport.absent_count === 0 ? (
                <EmptyState title="No attendance records in this month" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={presentAbsentData}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                      />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Count" radius={[4, 4, 0, 0]} maxBarSize={72}>
                        {presentAbsentData.map((entry) => (
                          <Cell key={entry.label} fill={entry.color} />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">3. Subject-wise Attendance Percentage</div>
                  <div className="card-subtitle">
                    Subject comparison during {monthlyReport.month_label}
                  </div>
                </div>
              </div>
              {monthlyReport.subject_comparison.length === 0 ? (
                <EmptyState title="No subject comparison data in this month" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={monthlyReport.subject_comparison}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="subject_code"
                        tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        unit="%"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Attendance %']}
                      />
                      <Bar
                        dataKey="attendance_percentage"
                        name="Attendance %"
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
                  <div className="card-title">4. Student Attendance Distribution</div>
                  <div className="card-subtitle">
                    Students grouped by Excellent (&ge;90%), Good (75–89.9%), Shortage (&lt;75%)
                  </div>
                </div>
              </div>
              {monthlyReport.distribution.length === 0 ||
              monthlyReport.student_rows.length === 0 ? (
                <EmptyState title="No student distribution in this filter" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={monthlyReport.distribution}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value, _name, item) => [
                          `${value} students (${item?.payload?.percentage ?? 0}%)`,
                          'Count',
                        ]}
                      />
                      <Bar dataKey="count" name="Students" radius={[4, 4, 0, 0]} maxBarSize={64}>
                        {monthlyReport.distribution.map((entry) => (
                          <Cell
                            key={entry.key}
                            fill={distributionColor(entry.key, chartTheme)}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <div>
                <div className="card-title">5. Monthly Attendance Overview</div>
                <div className="card-subtitle">
                  Chronological monthly rate comparison for selected Academic Year, Class &amp; Subject filters
                </div>
              </div>
            </div>
            {(monthlyReport.monthly_overview || []).length === 0 ? (
              <EmptyState title="No monthly overview data for current filters" />
            ) : (
              <div style={{ width: '100%', height: 220 }}>
                <ResponsiveContainer>
                  <BarChart
                    data={monthlyReport.monthly_overview}
                    margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                    <XAxis
                      dataKey="month_label"
                      tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                    />
                    <YAxis
                      domain={[0, 100]}
                      unit="%"
                      tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Monthly Average %']}
                    />
                    <Bar
                      dataKey="attendance_percentage"
                      name="Monthly Avg %"
                      fill={chartTheme.primary}
                      radius={[4, 4, 0, 0]}
                      maxBarSize={60}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {monthlyReport.shortage_students && monthlyReport.shortage_students.length > 0 ? (
            <div className="card" style={{ marginBottom: 24 }}>
              <div className="card-header">
                <div>
                  <div className="card-title">
                    Attendance Shortage List (&lt;75%) — {monthlyReport.month_label}
                  </div>
                  <div className="card-subtitle">
                    {monthlyReport.shortage_students.length} student(s) below the 75% monthly threshold
                  </div>
                </div>
              </div>
              <DataTable
                columns={studentColumns}
                rows={monthlyReport.shortage_students}
                rowKey={(r) => `shortage-${r.student_id}-${r.semester}-${r.division}`}
                selectable
                onRowSelect={handleOpenStudentReport}
              />
            </div>
          ) : null}

          <div className="card">
            <div className="card-header">
              <div>
                <div className="card-title">
                  Monthly Student Attendance Table — {monthlyReport.month_label}
                </div>
                <div className="card-subtitle">
                  Showing {filteredStudentRows.length} student(s) · Click column headers to sort or click a row for Individual Report
                </div>
              </div>

              <div className="search-input-wrap no-print">
                <span className="search-icon-prefix">
                  <SearchIcon size={15} />
                </span>
                <input
                  type="text"
                  aria-label="Search students in monthly table"
                  className="form-control"
                  placeholder="Search enrollment or name..."
                  value={tableSearch}
                  onChange={(e) => {
                    setTableSearch(e.target.value);
                    setTablePage(1);
                  }}
                />
              </div>
            </div>

            <DataTable
              columns={studentColumns}
              rows={pagedStudentRows}
              rowKey={(r) => `${r.student_id}-${r.semester}-${r.division}`}
              page={tablePage}
              totalPages={totalTablePages}
              totalItems={filteredStudentRows.length}
              onPageChange={setTablePage}
              selectable
              onRowSelect={handleOpenStudentReport}
              emptyTitle={`No attendance records for ${monthlyReport.month_label}`}
              emptyDescription="Adjust filters above or mark & close lectures for this month."
            />
          </div>
        </>
      ) : reportMode === 'subject' && subjectReport ? (
        <>
          <AcademicPrintHeader
            reportTitle={`Subject-Wise Attendance Report — ${subjectReport.subject_code}`}
            metaRows={[
              {
                label: 'Subject',
                value: `${subjectReport.subject_code} · ${subjectReport.subject_name}`,
              },
              {
                label: 'Faculty',
                value:
                  subjectReport.faculty_names.join(', ') || 'Assigned CSE Faculty',
              },
              {
                label: 'Class Scope',
                value: `Semester ${subjectReport.semester} · ${
                  subjectReport.division ? `Division ${subjectReport.division}` : 'All Divisions'
                }`,
              },
              { label: 'Academic Year', value: subjectReport.year_label || 'All Academic Years' },
              {
                label: 'Period Scope',
                value: subjectReport.month_label || 'All Recorded Months',
              },
            ]}
          />

          <div className="card" style={{ marginBottom: 20 }}>
            <div className="card-header">
              <div>
                <div className="card-title">
                  {subjectReport.subject_code} · {subjectReport.subject_name}
                </div>
                <div className="card-subtitle">
                  Semester {subjectReport.semester}
                  {subjectReport.division ? ` · Division ${subjectReport.division}` : ''}
                  {subjectReport.faculty_names.length > 0
                    ? ` · Faculty: ${subjectReport.faculty_names.join(', ')}`
                    : ''}
                </div>
              </div>
              <ReportStatusBadge
                percentage={subjectReport.average_attendance_percentage}
                totalLectures={subjectReport.total_lectures}
              />
            </div>
          </div>

          <div className="stats-grid-6">
            <StatCard
              label="Total Students"
              value={subjectReport.total_students}
              hint="Enrolled in subject"
            />
            <StatCard
              label="Lectures Conducted"
              value={subjectReport.total_lectures}
              hint={subjectReport.month_label || 'All recorded months'}
            />
            <StatCard
              label="Present Count"
              value={subjectReport.present_count}
              hint="Total present marks"
              variant="success"
            />
            <StatCard
              label="Absent Count"
              value={subjectReport.absent_count}
              hint="Total absent marks"
              variant={subjectReport.absent_count > 0 ? 'danger' : 'default'}
            />
            <StatCard
              label="Subject Average %"
              value={formatPercent(subjectReport.average_attendance_percentage)}
              hint="Calculated across closed lectures"
              variant={
                subjectReport.average_attendance_percentage >= 75
                  ? 'success'
                  : 'warning'
              }
            />
            <StatCard
              label="Students Below 75%"
              value={subjectReport.students_below_75_count}
              hint="Shortage in subject"
              variant={
                subjectReport.students_below_75_count > 0 ? 'warning' : 'success'
              }
            />
          </div>

          <div className="grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">Subject Daily Attendance Trend</div>
                  <div className="card-subtitle">
                    Session trend for {subjectReport.subject_code}
                  </div>
                </div>
              </div>
              {dailyData.length === 0 ? (
                <EmptyState title="No closed lectures found for this subject filter" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <LineChart
                      data={dailyData}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="dateLabel"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <YAxis
                        domain={[0, 100]}
                        unit="%"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        formatter={(value) => [`${Number(value).toFixed(2)}%`, 'Attendance %']}
                      />
                      <Line
                        type="monotone"
                        dataKey="attendance_percentage"
                        name="Attendance %"
                        stroke={chartTheme.primary}
                        strokeWidth={2}
                        dot={{ r: 3, fill: chartTheme.primary }}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>

            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">Subject Student Distribution</div>
                  <div className="card-subtitle">
                    Breakdown by Excellent, Good, and Shortage standing
                  </div>
                </div>
              </div>
              {subjectReport.distribution.length === 0 ||
              subjectReport.student_rows.length === 0 ? (
                <EmptyState title="No student records in this subject" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart
                      data={subjectReport.distribution}
                      margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fill: chartTheme.axisText, fontSize: 11 }}
                      />
                      <Tooltip contentStyle={tooltipStyle} />
                      <Bar dataKey="count" name="Students" radius={[4, 4, 0, 0]} maxBarSize={64}>
                        {subjectReport.distribution.map((entry) => (
                          <Cell
                            key={entry.key}
                            fill={distributionColor(entry.key, chartTheme)}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <div>
                <div className="card-title">
                  Student-wise Attendance — {subjectReport.subject_code}
                </div>
                <div className="card-subtitle">
                  Showing {filteredStudentRows.length} enrolled student(s) · Click column headers to sort or click row for Student Report
                </div>
              </div>

              <div className="search-input-wrap no-print">
                <span className="search-icon-prefix">
                  <SearchIcon size={15} />
                </span>
                <input
                  type="text"
                  aria-label="Search students in subject report"
                  className="form-control"
                  placeholder="Search enrollment or name..."
                  value={tableSearch}
                  onChange={(e) => {
                    setTableSearch(e.target.value);
                    setTablePage(1);
                  }}
                />
              </div>
            </div>

            <DataTable
              columns={studentColumns}
              rows={pagedStudentRows}
              rowKey={(r) => `sub-${r.student_id}-${r.semester}-${r.division}`}
              page={tablePage}
              totalPages={totalTablePages}
              totalItems={filteredStudentRows.length}
              onPageChange={setTablePage}
              selectable
              onRowSelect={handleOpenStudentReport}
              emptyTitle="No student attendance entries for this subject"
              emptyDescription="Select another semester, division, or period filter above."
            />
          </div>
        </>
      ) : (
        <div className="card">
          <EmptyState
            title="Select filters to generate a report"
            description="Choose an Academic Year, Month, Semester, Division, or Subject above."
          />
        </div>
      )}
    </div>
  );
}
