import React, { useMemo } from 'react';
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
import DataTable from '../common/DataTable';
import { AnalyticsIcon, BarChartIcon } from '../common/Icons';
import {
  AttendanceRateText,
  EmptyState,
  MonoText,
  StandingBadge,
  StatusBadge,
} from '../common/UIPrimitives';
import { useChartTheme } from '../../context/ThemeContext';
import { formatPercent, formatShortDate } from '../../utils/formatters';

export function DashboardCharts({
  monthlyTrend = [],
  presentCount = 0,
  absentCount = 0,
  averageAttendance = 0,
}) {
  const chartTheme = useChartTheme();

  const presentAbsentData = useMemo(
    () => [
      { label: 'Present', count: presentCount, color: chartTheme.primary },
      { label: 'Absent', count: absentCount, color: chartTheme.error },
    ],
    [presentCount, absentCount, chartTheme.primary, chartTheme.error]
  );

  const tooltipStyle = {
    backgroundColor: chartTheme.tooltipBg,
    border: `1px solid ${chartTheme.tooltipBorder}`,
    borderRadius: 6,
    color: chartTheme.tooltipText,
    fontSize: 12,
  };

  return (
    <div className="grid-2" style={{ marginBottom: 24 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <AnalyticsIcon size={15} />
                Monthly Attendance Chart
              </span>
            </div>
            <div className="card-subtitle">
              Month-by-month attendance percentage from closed lectures
            </div>
          </div>
        </div>

        {monthlyTrend.length === 0 ? (
          <EmptyState
            title="No monthly attendance data yet"
            description="Conduct and close lecture sessions to see monthly attendance trends."
          />
        ) : (
          <div style={{ width: '100%', height: 240 }}>
            <ResponsiveContainer>
              <LineChart data={monthlyTrend} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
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
                  name="Attendance %"
                  stroke={chartTheme.primary}
                  strokeWidth={2}
                  dot={{ r: 4, fill: chartTheme.primary }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <div className="card-title">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <BarChartIcon size={15} />
                Present vs Absent Statistics
              </span>
            </div>
            <div className="card-subtitle">
              Overall attendance rate <strong className="mono-cell">{formatPercent(averageAttendance)}</strong> across{' '}
              {presentCount + absentCount} records
            </div>
          </div>
          <StandingBadge percentage={averageAttendance} />
        </div>

        {presentCount + absentCount === 0 ? (
          <EmptyState
            title="No attendance statistics yet"
            description="Complete lectures to generate present vs absent counts."
          />
        ) : (
          <div style={{ width: '100%', height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={presentAbsentData} margin={{ top: 10, right: 16, left: -12, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chartTheme.grid} />
                <XAxis
                  dataKey="label"
                  tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                  axisLine={{ stroke: chartTheme.axisLine }}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: chartTheme.axisText, fontSize: 12 }}
                  axisLine={{ stroke: chartTheme.axisLine }}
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
  );
}

export function StudentsBelowThresholdTable({ students = [], onOpenStudentReport }) {
  const columns = [
    {
      key: 'enrollment_no',
      label: 'Enrollment No.',
      render: (r) => <MonoText>{r.enrollment_no}</MonoText>,
    },
    { key: 'student_name', label: 'Student Name' },
    {
      key: 'class',
      label: 'Semester & Division',
      render: (r) => `Sem ${r.semester} · Div ${r.division}`,
    },
    {
      key: 'present_total',
      label: 'Present / Total',
      render: (r) => (
        <MonoText>
          {r.present_lectures} / {r.total_lectures}
        </MonoText>
      ),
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
    {
      key: 'action',
      label: 'Report',
      render: (r) => (
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => onOpenStudentReport?.(r.student_id)}
        >
          View Report
        </button>
      ),
    },
  ];

  return (
    <div className="card" style={{ marginBottom: 24 }}>
      <div className="card-header">
        <div>
          <div className="card-title">Students Requiring Attendance Improvement (&lt;75%)</div>
          <div className="card-subtitle">
            Students below the 75% department attendance threshold
          </div>
        </div>
      </div>

      <DataTable
        columns={columns}
        rows={students}
        rowKey={(r) => `${r.student_id}-${r.semester}-${r.division}`}
        emptyTitle="No students below 75%"
        emptyDescription="All active students meet the minimum 75% attendance requirement."
      />
    </div>
  );
}

export function RecentAttendanceTable({ lectures = [], onSelectLecture }) {
  const columns = [
    {
      key: 'lecture_date',
      label: 'Date',
      render: (r) => <MonoText>{formatShortDate(r.lecture_date)}</MonoText>,
    },
    {
      key: 'semester',
      label: 'Semester',
      render: (r) => `Sem ${r.semester}`,
    },
    {
      key: 'division',
      label: 'Division',
      render: (r) => <MonoText>{r.division}</MonoText>,
    },
    {
      key: 'subject',
      label: 'Subject',
      render: (r) => (
        <div>
          <span className="code-tag">{r.subject_code}</span>{' '}
          <span style={{ fontWeight: 500 }}>{r.subject_name}</span>
        </div>
      ),
    },
    { key: 'professor_name', label: 'Faculty' },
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
          <StatusBadge
            label={r.status}
            variant={r.status === 'CLOSED' ? 'success' : 'warning'}
            pill
          />
        </div>
      ),
    },
  ];

  return (
    <div className="card">
      <div className="card-header">
        <div>
          <div className="card-title">Recent Attendance Summary</div>
          <div className="card-subtitle">
            Latest lecture sessions conducted across the department
          </div>
        </div>
      </div>

      <DataTable
        columns={columns}
        rows={lectures}
        rowKey={(r) => r.lecture_id}
        selectable={Boolean(onSelectLecture)}
        onRowSelect={onSelectLecture}
        emptyTitle="No attendance sessions recorded yet"
        emptyDescription="Use Mark Attendance to record a lecture roll call."
      />
    </div>
  );
}
