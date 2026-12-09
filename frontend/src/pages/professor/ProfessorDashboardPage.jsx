import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  DashboardCharts,
  RecentAttendanceTable,
  StudentsBelowThresholdTable,
} from '../../components/dashboard/DashboardOverviewWidgets';
import { ClipboardCheckIcon, RefreshIcon } from '../../components/common/Icons';
import {
  AlertBanner,
  LoadingSpinner,
  PageHeader,
  StatCard,
} from '../../components/common/UIPrimitives';
import { getApiErrorMessage } from '../../services/api';
import { professorApi } from '../../services/attendanceApi';
import { formatPercent } from '../../utils/formatters';

export default function ProfessorDashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await professorApi.getDashboard();
      setData(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load dashboard.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle="Department of Computer Science & Engineering — attendance summary, monthly trends, and student alerts."
        actions={
          <div className="table-actions">
            <button
              type="button"
              className="btn btn-secondary btn-with-icon"
              onClick={loadDashboard}
              disabled={loading}
            >
              <RefreshIcon size={15} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              className="btn btn-primary btn-with-icon"
              onClick={() => navigate('/professor/mark-attendance')}
            >
              <ClipboardCheckIcon size={15} />
              <span>Mark Attendance</span>
            </button>
          </div>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      {loading && !data ? (
        <LoadingSpinner label="Loading faculty dashboard..." />
      ) : data ? (
        <>
          <div className="stats-grid-4">
            <StatCard
              label="Total Students"
              value={data.total_students}
              sub={`${data.assigned_sections_count} assigned division(s)`}
            />
            <StatCard
              label="Total Faculty"
              value={data.active_professors}
              sub={`${data.assigned_subjects_count} assigned subject(s)`}
            />
            <StatCard
              label="Today's Attendance"
              value={formatPercent(data.today_attendance_percentage)}
              sub={
                data.today_lectures_count > 0
                  ? `${data.today_lectures_count} session(s) today`
                  : `0 sessions today · Avg ${formatPercent(data.average_attendance)}`
              }
              variant={
                data.today_lectures_count === 0
                  ? 'neutral'
                  : data.today_attendance_percentage >= 75
                  ? 'success'
                  : 'warning'
              }
            />
            <StatCard
              label="Students Below 75%"
              value={data.students_below_75_count}
              sub="Requires attendance improvement"
              variant={data.students_below_75_count > 0 ? 'warning' : 'success'}
            />
          </div>

          <DashboardCharts
            monthlyTrend={data.monthly_trend || []}
            presentCount={data.present_students}
            absentCount={data.absent_students}
            averageAttendance={data.average_attendance}
          />

          <StudentsBelowThresholdTable
            students={data.below_75_students || []}
            onOpenStudentReport={(studentId) =>
              navigate(`/professor/student-reports?studentId=${studentId}`)
            }
          />

          <RecentAttendanceTable
            lectures={data.recent_sessions || []}
            onSelectLecture={(lec) =>
              navigate(`/professor/mark-attendance?lectureId=${lec.lecture_id}`)
            }
          />
        </>
      ) : null}
    </div>
  );
}
