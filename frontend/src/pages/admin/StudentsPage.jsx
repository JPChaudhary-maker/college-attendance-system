import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import DataTable from '../../components/common/DataTable';
import { PlusIcon, SearchIcon } from '../../components/common/Icons';
import { ConfirmDialog, Modal } from '../../components/common/Modal';
import {
  AlertBanner,
  AttendanceRateText,
  MonoText,
  PageHeader,
  StandingBadge,
} from '../../components/common/UIPrimitives';
import { getApiErrorMessage } from '../../services/api';
import { adminApi } from '../../services/attendanceApi';

const EMPTY_FORM = {
  enrollment_no: '',
  full_name: '',
  email: '',
  phone: '',
  admission_year: new Date().getFullYear(),
  section_id: '',
  roll_number: '',
};

export default function StudentsPage() {
  const navigate = useNavigate();
  const [students, setStudents] = useState([]);
  const [sections, setSections] = useState([]);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [filters, setFilters] = useState({
    search: '',
    semester: '',
    division: '',
  });

  // Add / Edit Student Dialog
  const [formOpen, setFormOpen] = useState(false);
  const [editingStudent, setEditingStudent] = useState(null);
  const [formData, setFormData] = useState(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);

  // Delete Confirmation Dialog
  const [confirmDelete, setConfirmDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    adminApi
      .listSections({ is_active: true })
      .then((res) => setSections(res.data || []))
      .catch(() => {});
  }, []);

  const loadStudents = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = { page, page_size: 15 };
      if (filters.search.trim()) params.search = filters.search.trim();
      if (filters.semester) params.semester = Number(filters.semester);
      if (filters.division.trim()) params.division = filters.division.trim().toUpperCase();

      const res = await adminApi.listStudents(params);
      setStudents(res.data.items || []);
      setTotalPages(res.data.total_pages || 1);
      setTotalItems(res.data.total || 0);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load students.'));
    } finally {
      setLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    loadStudents();
  }, [loadStudents]);

  const openAddModal = () => {
    setEditingStudent(null);
    setFormData(EMPTY_FORM);
    setFormOpen(true);
  };

  const openEditModal = (student) => {
    setEditingStudent(student);
    setFormData({
      enrollment_no: student.enrollment_no,
      full_name: student.full_name,
      email: student.email,
      phone: student.phone || '',
      admission_year: student.admission_year,
      section_id: student.current_section_id ? String(student.current_section_id) : '',
      roll_number: student.roll_number || '',
    });
    setFormOpen(true);
  };

  const handleSaveStudent = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setSubmitting(true);

    try {
      const basePayload = {
        enrollment_no: formData.enrollment_no.trim(),
        full_name: formData.full_name.trim(),
        email: formData.email.trim(),
        phone: formData.phone.trim() || null,
        admission_year: Number(formData.admission_year),
      };

      const todayStr = new Date().toISOString().slice(0, 10);

      if (editingStudent) {
        await adminApi.updateStudent(editingStudent.student_id, basePayload);
        const chosenSecId = formData.section_id ? Number(formData.section_id) : null;
        if (
          chosenSecId &&
          chosenSecId !== editingStudent.current_section_id
        ) {
          const detailRes = await adminApi.getStudent(editingStudent.student_id);
          const activeEnr = (detailRes.data?.enrollments || []).find(
            (en) => en.enrollment_status === 'ACTIVE'
          );
          if (activeEnr) {
            await adminApi.updateEnrollment(activeEnr.enrollment_id, {
              enrollment_status: 'TRANSFERRED',
              enrolled_to: todayStr,
            });
          }
          await adminApi.createEnrollment({
            student_id: editingStudent.student_id,
            section_id: chosenSecId,
            roll_number: formData.roll_number.trim() || null,
            enrolled_from: todayStr,
            enrollment_status: 'ACTIVE',
          });
        }
        setSuccess(`Updated student ${basePayload.full_name}.`);
      } else {
        const created = await adminApi.createStudent({ ...basePayload, is_active: true });
        const newStudentId = created.data.student_id;
        if (formData.section_id) {
          await adminApi.createEnrollment({
            student_id: newStudentId,
            section_id: Number(formData.section_id),
            roll_number: formData.roll_number.trim() || null,
            enrolled_from: todayStr,
            enrollment_status: 'ACTIVE',
          });
        }
        setSuccess(`Added student ${basePayload.full_name}.`);
      }

      setFormOpen(false);
      loadStudents();
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to save student record.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    setDeleting(true);
    setError('');
    setSuccess('');
    try {
      await adminApi.deleteStudent(confirmDelete.student_id);
      setSuccess(`Deleted student ${confirmDelete.full_name} (${confirmDelete.enrollment_no}).`);
      setConfirmDelete(null);
      loadStudents();
    } catch (err) {
      setConfirmDelete(null);
      setError(
        getApiErrorMessage(
          err,
          'Cannot delete student because enrollment or attendance records reference them.'
        )
      );
    } finally {
      setDeleting(false);
    }
  };

  const divisionOptions = Array.from(new Set(sections.map((s) => s.division))).sort();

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
      key: 'current_semester',
      label: 'Sem',
      render: (r) => (r.current_semester ? `Sem ${r.current_semester}` : '—'),
    },
    {
      key: 'current_division',
      label: 'Div',
      render: (r) => (r.current_division ? <MonoText>{r.current_division}</MonoText> : '—'),
    },
    {
      key: 'email',
      label: 'Email',
      render: (r) => (
        <span style={{ fontSize: 12, wordBreak: 'break-word' }}>{r.email}</span>
      ),
    },
    {
      key: 'overall_attendance_percentage',
      label: 'Attendance %',
      render: (r) =>
        r.total_lectures > 0 ? (
          <div className="table-actions" style={{ gap: 6 }}>
            <AttendanceRateText percentage={r.overall_attendance_percentage} />
            <StandingBadge percentage={r.overall_attendance_percentage} />
          </div>
        ) : (
          <span style={{ fontSize: 12, color: 'var(--on-surface-variant)' }}>No records</span>
        ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (r) => (
        <div className="table-actions" style={{ flexWrap: 'nowrap', gap: 6 }}>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => navigate(`/admin/student-reports?studentId=${r.student_id}`)}
          >
            Report
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => openEditModal(r)}
          >
            Edit
          </button>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={() => setConfirmDelete(r)}
          >
            Delete
          </button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Students"
        subtitle="Manage CSE department students, filter by semester and division, and view individual attendance reports."
        actions={
          <button
            type="button"
            className="btn btn-primary btn-with-icon"
            onClick={openAddModal}
          >
            <PlusIcon size={15} />
            <span>Add Student</span>
          </button>
        }
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />
      <AlertBanner type="success" message={success} onClose={() => setSuccess('')} />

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
              onChange={(e) => {
                setPage(1);
                setFilters((f) => ({ ...f, search: e.target.value }));
              }}
            />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label">Semester</label>
          <select
            className="form-control"
            value={filters.semester}
            onChange={(e) => {
              setPage(1);
              setFilters((f) => ({ ...f, semester: e.target.value }));
            }}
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
            onChange={(e) => {
              setPage(1);
              setFilters((f) => ({ ...f, division: e.target.value }));
            }}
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
          onClick={() => {
            setPage(1);
            setFilters({ search: '', semester: '', division: '' });
          }}
        >
          Reset
        </button>
      </div>

      <div className="card">
        <DataTable
          columns={columns}
          rows={students}
          rowKey={(r) => r.student_id}
          loading={loading}
          page={page}
          totalPages={totalPages}
          totalItems={totalItems}
          onPageChange={setPage}
          emptyTitle="No students found"
          emptyDescription="Try adjusting search filters or add a new student."
        />
      </div>

      <Modal
        isOpen={formOpen}
        title={editingStudent ? 'Edit Student' : 'Add Student'}
        onClose={() => setFormOpen(false)}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </button>
            <button type="submit" form="student-form" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Saving...' : 'Save Student'}
            </button>
          </>
        }
      >
        <form id="student-form" className="form-grid" onSubmit={handleSaveStudent}>
          <div className="form-group">
            <label className="form-label">Enrollment Number *</label>
            <input
              type="text"
              className="form-control"
              required
              minLength={3}
              value={formData.enrollment_no}
              onChange={(e) => setFormData((d) => ({ ...d, enrollment_no: e.target.value }))}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Student Name *</label>
            <input
              type="text"
              className="form-control"
              required
              minLength={2}
              value={formData.full_name}
              onChange={(e) => setFormData((d) => ({ ...d, full_name: e.target.value }))}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Email *</label>
            <input
              type="email"
              className="form-control"
              required
              value={formData.email}
              onChange={(e) => setFormData((d) => ({ ...d, email: e.target.value }))}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Admission Year *</label>
            <input
              type="number"
              className="form-control"
              required
              min={2000}
              max={2100}
              value={formData.admission_year}
              onChange={(e) => setFormData((d) => ({ ...d, admission_year: e.target.value }))}
            />
          </div>

          <div className="form-group">
            <label className="form-label">Semester &amp; Division</label>
            <select
              className="form-control"
              value={formData.section_id}
              onChange={(e) => setFormData((d) => ({ ...d, section_id: e.target.value }))}
            >
              <option value="">Not assigned / Unchanged</option>
              {sections.map((sec) => (
                <option key={sec.section_id} value={sec.section_id}>
                  {sec.year_label} · Sem {sec.semester} Div {sec.division}
                </option>
              ))}
            </select>
          </div>

          <div className="form-group">
            <label className="form-label">Roll Number</label>
            <input
              type="text"
              className="form-control"
              placeholder="e.g. 3A-09"
              value={formData.roll_number}
              onChange={(e) => setFormData((d) => ({ ...d, roll_number: e.target.value }))}
            />
          </div>

          <div className="form-group full-width">
            <label className="form-label">Phone Number</label>
            <input
              type="text"
              className="form-control"
              value={formData.phone}
              onChange={(e) => setFormData((d) => ({ ...d, phone: e.target.value }))}
            />
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        isOpen={Boolean(confirmDelete)}
        title="Delete Student"
        message={
          confirmDelete
            ? `Delete ${confirmDelete.full_name} (${confirmDelete.enrollment_no})? Note: Students with existing attendance history are protected by foreign key constraints.`
            : ''
        }
        confirmLabel="Delete Student"
        confirmVariant="danger"
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setConfirmDelete(null)}
      />
    </div>
  );
}
