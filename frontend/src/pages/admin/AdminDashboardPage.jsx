import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  DashboardCharts,
  RecentAttendanceTable,
  StudentsBelowThresholdTable,
} from '../../components/dashboard/DashboardOverviewWidgets';
import { RefreshIcon } from '../../components/common/Icons';
import {
  AlertBanner,
  LoadingSpinner,
  PageHeader,
  StatCard,
} from '../../components/common/UIPrimitives';
import { getApiErrorMessage } from '../../services/api';
import { adminApi } from '../../services/attendanceApi';
import { formatPercent } from '../../utils/formatters';

export default function AdminDashboardPage() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [years, setYears] = useState([]);
  const [sections, setSections] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [filters, setFilters] = useState({
    academic_year_id: '',
    semester: '',
    section_id: '',
    subject_id: '',
  });

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      adminApi.listAcademicYears(),
      adminApi.listSections(),
      adminApi.listSubjects(),
    ])
      .then(([yRes, secRes, subRes]) => {
        if (cancelled) return;
        setYears(yRes.data || []);
        setSections(secRes.data || []);
        setSubjects(subRes.data || []);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = {};
      if (filters.academic_year_id) params.academic_year_id = Number(filters.academic_year_id);
      if (filters.semester) params.semester = Number(filters.semester);
      if (filters.section_id) params.section_id = Number(filters.section_id);
      if (filters.subject_id) params.subject_id = Number(filters.subject_id);

      const res = await adminApi.getDashboard(params);
      setData(res.data);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load dashboard statistics.'));
    } finally {
      setLoading(false);
    }
  }, [filters]);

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
              className="btn btn-primary"
              onClick={() => navigate('/admin/mark-attendance')}
            >
              Mark Attendance
            </button>
          </div>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar">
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
            {years.map((y) => (
              <option key={y.academic_year_id} value={y.academic_year_id}>
                {y.year_label}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Semester</label>
          <select
            className="form-control"
            value={filters.semester}
            onChange={(e) => setFilters((f) => ({ ...f, semester: e.target.value }))}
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
            value={filters.section_id}
            onChange={(e) => setFilters((f) => ({ ...f, section_id: e.target.value }))}
          >
            <option value="">All Divisions</option>
            {sections.map((sec) => (
              <option key={sec.section_id} value={sec.section_id}>
                {sec.year_label} · Sem {sec.semester} Div {sec.division}
              </option>
            ))}
          </select>
        </div>

        <div className="form-group">
          <label className="form-label">Subject</label>
          <select
            className="form-control"
            value={filters.subject_id}
            onChange={(e) => setFilters((f) => ({ ...f, subject_id: e.target.value }))}
          >
            <option value="">All Subjects</option>
            {subjects.map((sub) => (
              <option key={sub.subject_id} value={sub.subject_id}>
                {sub.subject_code} · {sub.subject_name}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() =>
            setFilters({
              academic_year_id: '',
              semester: '',
              section_id: '',
              subject_id: '',
            })
          }
        >
          Reset
        </button>
      </div>

      {loading && !data ? (
        <LoadingSpinner label="Loading department dashboard..." />
      ) : data ? (
        <>
          <div className="stats-grid-4">
            <StatCard
              label="Total Students"
              value={data.total_students}
              sub={`${data.total_classes} active classes`}
            />
            <StatCard
              label="Total Faculty"
              value={data.active_professors}
              sub={`${data.total_subjects} department subjects`}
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
              value={data.students_below_75}
              sub="Requires attendance improvement"
              variant={data.students_below_75 > 0 ? 'warning' : 'success'}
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
              navigate(`/admin/student-reports?studentId=${studentId}`)
            }
          />

          <RecentAttendanceTable
            lectures={data.recent_lectures || []}
            onSelectLecture={(lec) =>
              navigate(`/admin/mark-attendance?lectureId=${lec.lecture_id}`)
            }
          />
        </>
      ) : null}
    </div>
  );
}
