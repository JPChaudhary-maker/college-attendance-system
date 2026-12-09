import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import DataTable from '../../components/common/DataTable';
import { SearchIcon } from '../../components/common/Icons';
import {
  AlertBanner,
  AttendanceRateText,
  MonoText,
  PageHeader,
  StandingBadge,
} from '../../components/common/UIPrimitives';
import { getApiErrorMessage } from '../../services/api';
import { professorApi } from '../../services/attendanceApi';

export default function MyClassesPage() {
  const navigate = useNavigate();
  const [students, setStudents] = useState([]);
  const [offerings, setOfferings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [filters, setFilters] = useState({
    semester: '',
    division: '',
    search: '',
  });

  useEffect(() => {
    professorApi
      .getMySubjects()
      .then((res) => setOfferings(res.data || []))
      .catch(() => {});
  }, []);

  const semesterOptions = useMemo(
    () => Array.from(new Set(offerings.map((o) => o.semester))).sort((a, b) => a - b),
    [offerings]
  );

  const divisionOptions = useMemo(() => {
    const list = filters.semester
      ? offerings.filter((o) => String(o.semester) === String(filters.semester))
      : offerings;
    return Array.from(new Set(list.map((o) => o.division))).sort();
  }, [offerings, filters.semester]);

  const loadStudents = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { enrollment_status: 'ACTIVE' };
      if (filters.semester) params.semester = Number(filters.semester);
      if (filters.division) params.division = filters.division;
      if (filters.search.trim()) params.search = filters.search.trim();

      const res = await professorApi.getMyClasses(params);
      setStudents(res.data || []);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load enrolled class students.'));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadStudents();
  }, [loadStudents]);

  const columns = [
    {
      key: 'enrollment_no',
      label: 'Enrollment No.',
      render: (r) => <MonoText>{r.enrollment_no}</MonoText>,
    },
    {
      key: 'full_name',
      label: 'Student Name',
      render: (r) => <span style={{ fontWeight: 500 }}>{r.full_name}</span>,
    },
    {
      key: 'semester',
      label: 'Semester',
      render: (r) => `Sem ${r.semester}`,
    },
    {
      key: 'division',
      label: 'Division',
      render: (r) => <MonoText>Div {r.division}</MonoText>,
    },
    {
      key: 'email',
      label: 'Email',
      render: (r) => <span style={{ fontSize: 13 }}>{r.email}</span>,
    },
    {
      key: 'overall_attendance_percentage',
      label: 'Attendance %',
      render: (r) =>
        r.total_lectures > 0 ? (
          <div className="table-actions">
            <AttendanceRateText percentage={r.overall_attendance_percentage} />
            <StandingBadge percentage={r.overall_attendance_percentage} />
          </div>
        ) : (
          <span style={{ fontSize: 12, color: 'var(--on-surface-variant)' }}>No records</span>
        ),
    },
    {
      key: 'actions',
      label: 'Report',
      render: (r) => (
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={() => navigate(`/professor/student-reports?studentId=${r.student_id}`)}
        >
          View Report
        </button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Students"
        subtitle="Students enrolled in your assigned CSE semester divisions."
      />
      <AlertBanner type="error" message={error} onClose={() => setError('')} />

      <div className="filter-bar">
        <div className="form-group" style={{ minWidth: 230 }}>
          <label className="form-label">Search Student</label>
          <div className="search-input-wrap">
            <SearchIcon size={15} />
            <input
              type="text"
              className="form-control"
              placeholder="Enrollment no. or name..."
              value={filters.search}
              onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value }))}
            />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Semester</label>
          <select
            className="form-control"
            value={filters.semester}
            onChange={(e) =>
              setFilters((f) => ({ ...f, semester: e.target.value, division: '' }))
            }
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
          <label className="form-label">Division</label>
          <select
            className="form-control"
            value={filters.division}
            onChange={(e) => setFilters((f) => ({ ...f, division: e.target.value }))}
          >
            <option value="">All Divisions</option>
            {divisionOptions.map((div) => (
              <option key={div} value={div}>
                Division {div}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => setFilters({ semester: '', division: '', search: '' })}
        >
          Reset
        </button>
      </div>

      <div className="card">
        <DataTable
          columns={columns}
          rows={students}
          rowKey={(r) => `${r.student_id}-${r.section_id}`}
          loading={loading}
          emptyTitle="No students found"
          emptyDescription="Adjust semester, division, or search query filters."
        />
      </div>
    </div>
  );
}
