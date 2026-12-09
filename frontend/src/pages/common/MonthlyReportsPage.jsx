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
import { DownloadIcon, PrinterIcon, RefreshIcon } from '../../components/common/Icons';
import {
  AlertBanner,
  AttendanceRateText,
  EmptyState,
  LoadingSpinner,
  MonoText,
  PageHeader,
  StatCard,
  StatusBadge,
} from '../../components/common/UIPrimitives';
import { useAuth } from '../../context/AuthContext';
import { useChartTheme } from '../../context/ThemeContext';
import { getApiErrorMessage } from '../../services/api';
import { reportsApi } from '../../services/attendanceApi';
import { formatPercent, formatShortDate } from '../../utils/formatters';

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

export default function MonthlyReportsPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const chartTheme = useChartTheme();
  const isProf = user?.role === 'PROFESSOR';

  const [ctx, setCtx] = useState(null);
  const [filters, setFilters] = useState({
    academic_year_id: '',
    year: new Date().getFullYear(),
    month: new Date().getMonth() + 1,
    semester: '',
    division: '',
    subject_id: '',
  });
  const [initializedPeriod, setInitializedPeriod] = useState(false);

  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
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

  const loadReport = useCallback(async () => {
    if (!initializedPeriod) return;
    setLoading(true);
    setError('');
    try {
      const params = {
        year: Number(filters.year),
        month: Number(filters.month),
      };
      if (filters.academic_year_id) params.academic_year_id = Number(filters.academic_year_id);
      if (filters.semester) params.semester = Number(filters.semester);
      if (filters.division) params.division = filters.division;
      if (filters.subject_id) params.subject_id = Number(filters.subject_id);

      const res = await reportsApi.getMonthlyReport(params);
      setReport(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load monthly attendance report.'));
    } finally {
      setLoading(false);
    }
  }, [filters, initializedPeriod]);

  useEffect(() => {
    loadReport();
  }, [loadReport]);

  const handleExportCsv = async () => {
    setExporting(true);
    setError('');
    try {
      const params = {
        year: Number(filters.year),
        month: Number(filters.month),
      };
      if (filters.academic_year_id) params.academic_year_id = Number(filters.academic_year_id);
      if (filters.semester) params.semester = Number(filters.semester);
      if (filters.division) params.division = filters.division;
      if (filters.subject_id) params.subject_id = Number(filters.subject_id);

      const res = await reportsApi.exportMonthlyCsv(params);
      const blob = new Blob([res.data], { type: 'text/csv' });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.setAttribute(
        'download',
        `monthly_attendance_${filters.year}_${String(filters.month).padStart(2, '0')}.csv`
      );
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to export monthly CSV report.'));
    } finally {
      setExporting(false);
    }
  };

  const divisions = useMemo(() => {
    const secs = (ctx?.sections || []).filter((s) =>
      filters.semester ? String(s.semester) === String(filters.semester) : true
    );
    return Array.from(new Set(secs.map((s) => s.division))).sort();
  }, [ctx, filters.semester]);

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

  const tooltipStyle = {
    backgroundColor: chartTheme.tooltipBg,
    border: `1px solid ${chartTheme.tooltipBorder}`,
    borderRadius: 6,
    color: chartTheme.tooltipText,
    fontSize: 12,
  };

  const dailyData = useMemo(
    () =>
      (report?.daily_trend || []).map((d) => ({
        ...d,
        dateLabel: formatShortDate(d.lecture_date),
      })),
    [report]
  );

  const presentAbsentData = useMemo(
    () => [
      { label: 'Present', count: report?.present_count || 0, color: chartTheme.primary },
      { label: 'Absent', count: report?.absent_count || 0, color: chartTheme.error },
    ],
    [report, chartTheme.primary, chartTheme.error]
  );

  const statusVariant = (statusLabel) => {
    if (statusLabel === 'Excellent') return 'success';
    if (statusLabel === 'Good') return 'info';
    return 'danger';
  };

  const studentColumns = [
    {
      key: 'enrollment_no',
      label: 'Enrollment Number',
      render: (r) => <MonoText>{r.enrollment_no}</MonoText>,
    },
    {
      key: 'student_name',
      label: 'Student Name',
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
      render: (r) => <MonoText>{r.total_lectures}</MonoText>,
    },
    {
      key: 'present_lectures',
      label: 'Present',
      render: (r) => <MonoText>{r.present_lectures}</MonoText>,
    },
    {
      key: 'absent_lectures',
      label: 'Absent',
      render: (r) => <MonoText>{r.absent_lectures}</MonoText>,
    },
    {
      key: 'attendance_percentage',
      label: 'Attendance %',
      render: (r) => <AttendanceRateText percentage={r.attendance_percentage} />,
    },
    {
      key: 'status',
      label: 'Attendance Status',
      render: (r) => <StatusBadge label={r.status} variant={statusVariant(r.status)} pill dot />,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Monthly Reports"
        subtitle="Monthly attendance calculated strictly from sessions conducted in the selected month."
        actions={
          <div className="table-actions no-print">
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={loadReport}
              disabled={loading}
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
              <span>{exporting ? 'Exporting...' : 'CSV Export'}</span>
            </button>
          </div>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar no-print">
        <div className="form-group">
          <label className="form-label">Academic Year</label>
          <select
            className="form-control"
            value={filters.academic_year_id}
            onChange={(e) =>
              setFilters((f) => ({ ...f, academic_year_id: e.target.value }))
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

        <div className="form-group">
          <label className="form-label">Month *</label>
          <select
            className="form-control"
            value={filters.month}
            onChange={(e) => setFilters((f) => ({ ...f, month: Number(e.target.value) }))}
          >
            {MONTH_OPTIONS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Year *</label>
          <select
            className="form-control"
            value={filters.year}
            onChange={(e) => setFilters((f) => ({ ...f, year: Number(e.target.value) }))}
          >
            {yearChoices.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Semester</label>
          <select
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
          <label className="form-label">Division</label>
          <select
            className="form-control"
            value={filters.division}
            onChange={(e) => setFilters((f) => ({ ...f, division: e.target.value }))}
          >
            <option value="">All Divisions</option>
            {divisions.map((div) => (
              <option key={div} value={div}>
                Division {div}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Subject (Optional)</label>
          <select
            className="form-control"
            value={filters.subject_id}
            onChange={(e) => setFilters((f) => ({ ...f, subject_id: e.target.value }))}
          >
            <option value="">All Subjects</option>
            {filteredSubjects.map((s) => (
              <option key={s.subject_id} value={s.subject_id}>
                {s.subject_code} · {s.subject_name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && !report ? (
        <LoadingSpinner label="Calculating monthly attendance report..." />
      ) : report ? (
        <>
          <div className="stats-grid-5">
            <StatCard
              label="Total Lectures Conducted"
              value={report.total_working_lectures}
              sub={report.month_label}
            />
            <StatCard label="Present Count" value={report.present_count} variant="success" />
            <StatCard
              label="Absent Count"
              value={report.absent_count}
              variant={report.absent_count > 0 ? 'danger' : 'neutral'}
            />
            <StatCard
              label="Average Attendance %"
              value={formatPercent(report.average_attendance_percentage)}
              variant={report.average_attendance_percentage >= 75 ? 'success' : 'warning'}
            />
            <StatCard
              label="Students Below 75%"
              value={report.students_below_75_count}
              variant={report.students_below_75_count > 0 ? 'warning' : 'success'}
            />
          </div>

          <div className="grid-2" style={{ marginBottom: 24 }}>
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">Monthly Attendance Chart</div>
                  <div className="card-subtitle">Daily trend across {report.month_label}</div>
                </div>
              </div>
              {dailyData.length === 0 ? (
                <EmptyState title="No closed sessions in this month" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <LineChart data={dailyData} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis dataKey="dateLabel" tick={{ fill: chartTheme.axisText, fontSize: 11 }} />
                      <YAxis domain={[0, 100]} unit="%" tick={{ fill: chartTheme.axisText, fontSize: 11 }} />
                      <Tooltip contentStyle={tooltipStyle} />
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
                  <div className="card-title">Present vs Absent Chart</div>
                  <div className="card-subtitle">Total marks in {report.month_label}</div>
                </div>
              </div>
              {report.present_count + report.absent_count === 0 ? (
                <EmptyState title="No attendance records in this month" />
              ) : (
                <div style={{ width: '100%', height: 220 }}>
                  <ResponsiveContainer>
                    <BarChart data={presentAbsentData} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                      <XAxis dataKey="label" tick={{ fill: chartTheme.axisText, fontSize: 12 }} />
                      <YAxis allowDecimals={false} tick={{ fill: chartTheme.axisText, fontSize: 12 }} />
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

          <div className="card" style={{ marginBottom: 24 }}>
            <div className="card-header">
              <div>
                <div className="card-title">Subject-wise Attendance Comparison</div>
                <div className="card-subtitle">
                  Attendance % per subject during {report.month_label}
                </div>
              </div>
            </div>
            {report.subject_comparison.length === 0 ? (
              <EmptyState title="No subject comparison data in this month" />
            ) : (
              <div style={{ width: '100%', height: 220 }}>
                <ResponsiveContainer>
                  <BarChart
                    data={report.subject_comparison}
                    margin={{ top: 10, right: 16, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                    <XAxis dataKey="subject_code" tick={{ fill: chartTheme.axisText, fontSize: 12 }} />
                    <YAxis domain={[0, 100]} unit="%" tick={{ fill: chartTheme.axisText, fontSize: 11 }} />
                    <Tooltip contentStyle={tooltipStyle} />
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
                <div className="card-title">Monthly Student Attendance Table — {report.month_label}</div>
                <div className="card-subtitle">
                  Click any student row to view their individual attendance report
                </div>
              </div>
            </div>
            <DataTable
              columns={studentColumns}
              rows={report.student_rows}
              rowKey={(r) => `${r.student_id}-${r.semester}-${r.division}`}
              selectable
              onRowSelect={(row) =>
                navigate(
                  isProf
                    ? `/professor/student-reports?studentId=${row.student_id}`
                    : `/admin/student-reports?studentId=${row.student_id}`
                )
              }
              emptyTitle={`No attendance records for ${report.month_label}`}
              emptyDescription="Adjust filters above to inspect another month or class."
            />
          </div>
        </>
      ) : null}
    </div>
  );
}
