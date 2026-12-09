import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SearchIcon } from '../../components/common/Icons';
import { ConfirmDialog, Modal } from '../../components/common/Modal';
import {
  AlertBanner,
  EmptyState,
  LoadingSpinner,
  PageHeader,
  StatusBadge,
} from '../../components/common/UIPrimitives';
import { getApiErrorMessage } from '../../services/api';
import { adminApi, professorApi } from '../../services/attendanceApi';
import { formatPercent, formatShortDate } from '../../utils/formatters';

export default function TakeAttendancePage({ isProfessor = true }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialOfferingId = searchParams.get('offeringId') || '';
  const initialLectureId = searchParams.get('lectureId') || '';

  const [offerings, setOfferings] = useState([]);
  const [openLectures, setOpenLectures] = useState([]);
  const [offeringLectures, setOfferingLectures] = useState([]);
  const [loadingInit, setLoadingInit] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Workflow: 1. Semester -> 2. Division -> 3. Subject -> 4. Date & Lecture
  const [selectedSemester, setSelectedSemester] = useState('');
  const [selectedDivision, setSelectedDivision] = useState('');
  const [selectedOfferingId, setSelectedOfferingId] = useState(initialOfferingId);
  const [lectureDate, setLectureDate] = useState(new Date().toISOString().slice(0, 10));
  const [selectedLectureMode, setSelectedLectureMode] = useState('NEW'); // 'NEW' or lecture_id string
  const [lectureNumber, setLectureNumber] = useState('1');
  const [topic, setTopic] = useState('');

  // Roster & Attendance State
  const [activeLecture, setActiveLecture] = useState(null);
  const [previewInfo, setPreviewInfo] = useState(null);
  const [roster, setRoster] = useState([]);
  const [marks, setMarks] = useState({});
  const [remarksMap, setRemarksMap] = useState({});
  const [studentSearch, setStudentSearch] = useState('');
  const [loadingRoster, setLoadingRoster] = useState(false);

  // Authorized single-record edit dialog (prevents duplicate inserts & keeps audit trail)
  const [editingStudent, setEditingStudent] = useState(null);
  const [editStatus, setEditStatus] = useState('PRESENT');
  const [editRemarks, setEditRemarks] = useState('');

  const [confirmSaveMode, setConfirmSaveMode] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadLectureRoster = useCallback(async (lectureId) => {
    setLoadingRoster(true);
    setError('');
    try {
      const res = await professorApi.getLectureRoster(lectureId);
      const { lecture, students } = res.data;
      setActiveLecture(lecture);
      setPreviewInfo(null);
      setSelectedSemester(String(lecture.semester));
      setSelectedDivision(lecture.division);
      setSelectedOfferingId(String(lecture.offering_id));
      setLectureDate(lecture.lecture_date);
      setSelectedLectureMode(String(lecture.lecture_id));
      setLectureNumber(String(lecture.lecture_number));
      setTopic(lecture.topic);
      setRoster(students || []);

      const nextMarks = {};
      const nextRemarks = {};
      (students || []).forEach((s) => {
        if (s.status === 'PRESENT' || s.status === 'ABSENT') {
          nextMarks[s.student_id] = s.status;
        }
        if (s.remarks) nextRemarks[s.student_id] = s.remarks;
      });
      setMarks(nextMarks);
      setRemarksMap(nextRemarks);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to load lecture roster.'));
    } finally {
      setLoadingRoster(false);
    }
  }, []);

  const refreshOpenLectures = useCallback(async () => {
    try {
      const openRes = await professorApi.listLectures({
        lecture_status: 'OPEN',
        page: 1,
        page_size: 50,
      });
      setOpenLectures(openRes.data?.items || []);
    } catch {
      // Non-fatal
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoadingInit(true);
    setError('');

    const offLoader = isProfessor
      ? professorApi.getMySubjects()
      : adminApi.listOfferings();

    Promise.all([
      offLoader,
      professorApi.listLectures({ lecture_status: 'OPEN', page: 1, page_size: 50 }),
    ])
      .then(([offRes, openRes]) => {
        if (cancelled) return;
        const offs = (offRes.data || []).filter((o) => o.is_active !== false);
        setOfferings(offs);
        setOpenLectures(openRes.data?.items || []);

        if (initialOfferingId) {
          const match = offs.find(
            (o) => String(o.offering_id) === String(initialOfferingId)
          );
          if (match) {
            setSelectedSemester(String(match.semester));
            setSelectedDivision(match.division);
            setSelectedOfferingId(String(match.offering_id));
            setLectureNumber(String((match.total_lectures || 0) + 1));
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(getApiErrorMessage(err, 'Failed to load assigned subjects.'));
        }
      })
      .finally(() => {
        if (!cancelled) setLoadingInit(false);
      });

    return () => {
      cancelled = true;
    };
  }, [isProfessor, initialOfferingId]);

  useEffect(() => {
    if (initialLectureId) {
      loadLectureRoster(Number(initialLectureId));
    }
  }, [initialLectureId, loadLectureRoster]);

  // Load existing lectures whenever selected subject offering changes
  useEffect(() => {
    if (!selectedOfferingId) {
      setOfferingLectures([]);
      return;
    }
    professorApi
      .listLectures({ offering_id: Number(selectedOfferingId), page: 1, page_size: 50 })
      .then((res) => setOfferingLectures(res.data?.items || []))
      .catch(() => setOfferingLectures([]));
  }, [selectedOfferingId]);

  const semesterOptions = useMemo(
    () => Array.from(new Set(offerings.map((o) => o.semester))).sort((a, b) => a - b),
    [offerings]
  );

  const divisionOptions = useMemo(() => {
    const list = selectedSemester
      ? offerings.filter((o) => String(o.semester) === String(selectedSemester))
      : offerings;
    return Array.from(new Set(list.map((o) => o.division))).sort();
  }, [offerings, selectedSemester]);

  const subjectOfferings = useMemo(
    () =>
      offerings.filter((o) => {
        if (selectedSemester && String(o.semester) !== String(selectedSemester)) return false;
        if (selectedDivision && o.division !== selectedDivision) return false;
        return true;
      }),
    [offerings, selectedSemester, selectedDivision]
  );

  const handleLoadStudents = async (e) => {
    e?.preventDefault();
    if (!selectedOfferingId || !lectureDate) {
      setError('Select semester, division, subject, and date first.');
      return;
    }

    if (selectedLectureMode !== 'NEW') {
      const existingLecId = Number(selectedLectureMode);
      setSearchParams({ lectureId: String(existingLecId) });
      await loadLectureRoster(existingLecId);
      return;
    }

    setLoadingRoster(true);
    setError('');
    setSuccess('');
    setActiveLecture(null);
    setSearchParams({});

    try {
      const res = await professorApi.getOfferingRoster(Number(selectedOfferingId), {
        lecture_date: lectureDate,
      });
      const data = res.data;
      setPreviewInfo(data);
      setLectureNumber(String(data.suggested_lecture_number || 1));
      setRoster(data.students || []);
      setMarks({});
      setRemarksMap({});
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to load enrolled students for this class.'));
    } finally {
      setLoadingRoster(false);
    }
  };

  const isClosed = activeLecture?.status === 'CLOSED';

  const savedStudentIds = useMemo(
    () => new Set(roster.filter((s) => s.attendance_id !== null).map((s) => s.student_id)),
    [roster]
  );

  const unsavedStudents = useMemo(
    () => roster.filter((s) => !savedStudentIds.has(s.student_id)),
    [roster, savedStudentIds]
  );

  const visibleRoster = useMemo(() => {
    const q = studentSearch.trim().toLowerCase();
    if (!q) return roster;
    return roster.filter(
      (s) =>
        s.enrollment_no.toLowerCase().includes(q) ||
        s.full_name.toLowerCase().includes(q) ||
        (s.roll_number || '').toLowerCase().includes(q)
    );
  }, [roster, studentSearch]);

  const setStudentMark = (studentId, nextStatus) => {
    if (isClosed || savedStudentIds.has(studentId)) return;
    setMarks((prev) => ({ ...prev, [studentId]: nextStatus }));
  };

  const markAllPresent = () => {
    if (isClosed) return;
    setMarks((prev) => {
      const next = { ...prev };
      unsavedStudents.forEach((s) => {
        next[s.student_id] = 'PRESENT';
      });
      return next;
    });
  };

  const summaryStats = useMemo(() => {
    let present = 0;
    let absent = 0;
    let unmarked = 0;
    roster.forEach((s) => {
      const st = marks[s.student_id];
      if (st === 'PRESENT') present += 1;
      else if (st === 'ABSENT') absent += 1;
      else unmarked += 1;
    });
    return {
      total: roster.length,
      present,
      absent,
      unmarked,
      toSaveCount: unsavedStudents.filter((s) => marks[s.student_id]).length,
    };
  }, [roster, marks, unsavedStudents]);

  const initiateSave = (closeAfterSave) => {
    setError('');
    setSuccess('');

    if (!activeLecture && !topic.trim()) {
      setError('Enter a lecture topic before saving a new lecture session.');
      return;
    }

    const recordsToSubmit = unsavedStudents
      .filter((s) => marks[s.student_id] === 'PRESENT' || marks[s.student_id] === 'ABSENT')
      .map((s) => ({
        student_id: s.student_id,
        status: marks[s.student_id],
        remarks: remarksMap[s.student_id] || undefined,
      }));

    if (!closeAfterSave && recordsToSubmit.length === 0) {
      setError('Mark at least one unmarked student as Present or Absent before saving.');
      return;
    }

    if (closeAfterSave && summaryStats.unmarked > 0) {
      setError(
        `Mark all ${summaryStats.total} enrolled students before finalizing (${summaryStats.unmarked} unmarked).`
      );
      return;
    }

    setConfirmSaveMode(closeAfterSave ? 'CLOSE' : 'OPEN');
  };

  const handleConfirmCommit = async () => {
    if (!confirmSaveMode) return;
    const closeAfterSave = confirmSaveMode === 'CLOSE';
    setSaving(true);
    setError('');
    setSuccess('');

    try {
      let targetLectureId = activeLecture?.lecture_id;
      if (!targetLectureId) {
        const createdRes = await professorApi.createLecture({
          offering_id: Number(selectedOfferingId),
          lecture_number: Number(lectureNumber),
          lecture_date: lectureDate,
          topic: topic.trim(),
        });
        targetLectureId = createdRes.data.lecture_id;
      }

      const records = unsavedStudents
        .filter((s) => marks[s.student_id] === 'PRESENT' || marks[s.student_id] === 'ABSENT')
        .map((s) => ({
          student_id: s.student_id,
          status: marks[s.student_id],
          remarks: remarksMap[s.student_id] || undefined,
        }));

      let resMsg = '';
      if (records.length > 0) {
        const res = await professorApi.submitLectureAttendance(targetLectureId, {
          records,
          close_lecture: closeAfterSave,
        });
        resMsg = res.data.message;
      } else if (closeAfterSave) {
        await professorApi.closeLecture(targetLectureId);
        resMsg = 'Attendance saved and lecture finalized successfully.';
      }

      setSuccess(resMsg || 'Attendance saved successfully.');
      setConfirmSaveMode(null);
      setSearchParams({ lectureId: String(targetLectureId) });
      await Promise.all([loadLectureRoster(targetLectureId), refreshOpenLectures()]);
    } catch (err) {
      setConfirmSaveMode(null);
      setError(getApiErrorMessage(err, 'Failed to save attendance.'));
    } finally {
      setSaving(false);
    }
  };

  const openEditModal = (student) => {
    setEditingStudent(student);
    setEditStatus(student.status || 'PRESENT');
    setEditRemarks(student.remarks || '');
  };

  const handleUpdateSingle = async (e) => {
    e.preventDefault();
    if (!editingStudent?.attendance_id) return;
    if (!editRemarks.trim()) {
      setError('Enter a reason when changing an existing attendance record.');
      return;
    }
    setSaving(true);
    setError('');
    setSuccess('');
    try {
      await professorApi.updateSingleAttendance(editingStudent.attendance_id, {
        status: editStatus,
        remarks: editRemarks.trim(),
      });
      setSuccess(
        `Changed attendance for ${editingStudent.full_name} to ${editStatus} (recorded in audit log).`
      );
      setEditingStudent(null);
      await loadLectureRoster(activeLecture.lecture_id);
    } catch (err) {
      setError(getApiErrorMessage(err, 'Failed to change individual attendance.'));
    } finally {
      setSaving(false);
    }
  };

  const currentContext = activeLecture || previewInfo;

  return (
    <div>
      <PageHeader
        title="Mark Attendance"
        subtitle="Select semester, division, subject, date, and lecture to mark and save student attendance."
      />

      <AlertBanner type="error" message={error} onClose={() => setError('')} />
      <AlertBanner type="success" message={success} onClose={() => setSuccess('')} />

      {loadingInit ? (
        <LoadingSpinner label="Loading classes and subjects..." />
      ) : (
        <>
          {openLectures.length > 0 ? (
            <div className="card" style={{ marginBottom: 20 }}>
              <div className="card-header">
                <div>
                  <div className="card-title">Open Lectures Awaiting Completion</div>
                  <div className="card-subtitle">Click a session below to continue marking</div>
                </div>
              </div>
              <div className="course-chip-row">
                {openLectures.map((lec) => (
                  <button
                    key={lec.lecture_id}
                    type="button"
                    className={`course-chip ${
                      String(activeLecture?.lecture_id) === String(lec.lecture_id) ? 'active' : ''
                    }`}
                    onClick={() => {
                      setSearchParams({ lectureId: String(lec.lecture_id) });
                      loadLectureRoster(lec.lecture_id);
                    }}
                  >
                    {lec.subject_code} · Sem {lec.semester} Div {lec.division} · Lec #{lec.lecture_number} (
                    {formatShortDate(lec.lecture_date)}) — {lec.present_count + lec.absent_count}/
                    {lec.expected_students}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          <div className="card" style={{ marginBottom: 20 }}>
            <div className="card-header">
              <div>
                <div className="card-title">Select Class &amp; Lecture</div>
                <div className="card-subtitle">
                  1. Semester -&gt; 2. Division -&gt; 3. Subject -&gt; 4. Date &amp; Lecture
                </div>
              </div>
            </div>

            <form className="form-grid" onSubmit={handleLoadStudents}>
              <div className="form-group">
                <label className="form-label">1. Semester *</label>
                <select
                  className="form-control"
                  value={selectedSemester}
                  onChange={(e) => {
                    setSelectedSemester(e.target.value);
                    setSelectedDivision('');
                    setSelectedOfferingId('');
                    setSelectedLectureMode('NEW');
                  }}
                >
                  <option value="">All / Select Semester...</option>
                  {semesterOptions.map((s) => (
                    <option key={s} value={s}>
                      Semester {s}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">2. Division *</label>
                <select
                  className="form-control"
                  value={selectedDivision}
                  onChange={(e) => {
                    setSelectedDivision(e.target.value);
                    setSelectedOfferingId('');
                    setSelectedLectureMode('NEW');
                  }}
                >
                  <option value="">All / Select Division...</option>
                  {divisionOptions.map((d) => (
                    <option key={d} value={d}>
                      Division {d}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">3. Subject *</label>
                <select
                  className="form-control"
                  required
                  value={selectedOfferingId}
                  onChange={(e) => {
                    setSelectedOfferingId(e.target.value);
                    setSelectedLectureMode('NEW');
                  }}
                >
                  <option value="">Choose subject...</option>
                  {subjectOfferings.map((o) => (
                    <option key={o.offering_id} value={o.offering_id}>
                      {o.subject_code} · {o.subject_name} (Sem {o.semester} Div {o.division})
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-group">
                <label className="form-label">4. Date *</label>
                <input
                  type="date"
                  className="form-control"
                  required
                  value={lectureDate}
                  onChange={(e) => setLectureDate(e.target.value)}
                />
              </div>

              <div className="form-group">
                <label className="form-label">4b. Lecture Session *</label>
                <select
                  className="form-control"
                  value={selectedLectureMode}
                  onChange={(e) => {
                    const val = e.target.value;
                    setSelectedLectureMode(val);
                    if (val !== 'NEW') {
                      setSearchParams({ lectureId: val });
                      loadLectureRoster(Number(val));
                    } else {
                      setActiveLecture(null);
                      setSearchParams({});
                    }
                  }}
                >
                  <option value="NEW">Create New Lecture Session</option>
                  {offeringLectures.map((l) => (
                    <option key={l.lecture_id} value={l.lecture_id}>
                      Lecture #{l.lecture_number} ({formatShortDate(l.lecture_date)}) — {l.topic} [{l.status}]
                    </option>
                  ))}
                </select>
              </div>

              {selectedLectureMode === 'NEW' ? (
                <>
                  <div className="form-group">
                    <label className="form-label">Lecture Number *</label>
                    <input
                      type="number"
                      className="form-control"
                      min={1}
                      max={300}
                      required
                      value={lectureNumber}
                      onChange={(e) => setLectureNumber(e.target.value)}
                    />
                  </div>

                  <div className="form-group full-width">
                    <label className="form-label">Lecture Topic *</label>
                    <input
                      type="text"
                      className="form-control"
                      placeholder="e.g. Trees & Traversals"
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                    />
                  </div>
                </>
              ) : null}

              <div className="form-group full-width" style={{ flexDirection: 'row', gap: 10 }}>
                <button type="submit" className="btn btn-primary" disabled={loadingRoster}>
                  {loadingRoster ? 'Loading Students...' : 'Load Enrolled Students'}
                </button>
              </div>
            </form>
          </div>

          {loadingRoster ? (
            <LoadingSpinner label="Loading enrolled student roster..." />
          ) : currentContext ? (
            <div className="card">
              <div className="card-header">
                <div>
                  <div className="card-title">
                    <span className="code-tag">{currentContext.subject_code}</span>{' '}
                    {currentContext.subject_name} — Sem {currentContext.semester} Div{' '}
                    {currentContext.division}
                  </div>
                  <div className="card-subtitle">
                    Date: {formatShortDate(currentContext.lecture_date)}
                    {activeLecture
                      ? ` · Lecture #${activeLecture.lecture_number}: ${activeLecture.topic} · Rate: ${formatPercent(
                          activeLecture.attendance_percentage
                        )}`
                      : ` · New Lecture #${lectureNumber}`}
                  </div>
                </div>
                <StatusBadge
                  label={activeLecture ? activeLecture.status : 'READY'}
                  variant={isClosed ? 'success' : activeLecture ? 'warning' : 'info'}
                  pill
                  dot
                />
              </div>

              {isClosed ? (
                <AlertBanner
                  type="info"
                  message="This lecture is closed. Saved attendance is locked to prevent accidental modification."
                />
              ) : null}

              <div className="filter-bar" style={{ justifyContent: 'space-between', marginBottom: 14 }}>
                <div className="search-input-wrap" style={{ minWidth: 240 }}>
                  <SearchIcon size={15} />
                  <input
                    type="text"
                    className="form-control"
                    placeholder="Search students..."
                    value={studentSearch}
                    onChange={(e) => setStudentSearch(e.target.value)}
                  />
                </div>

                {!isClosed && unsavedStudents.length > 0 ? (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={markAllPresent}
                  >
                    Mark All Present
                  </button>
                ) : null}
              </div>

              {roster.length === 0 ? (
                <EmptyState
                  title="No actively enrolled students"
                  description="No students matched enrollment dates for this class on the chosen date."
                />
              ) : (
                <>
                  <div className="table-wrapper">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Roll No.</th>
                          <th>Enrollment No.</th>
                          <th>Student Name</th>
                          <th>Attendance</th>
                          <th>Remarks</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {visibleRoster.map((student) => {
                          const currentVal = marks[student.student_id] || null;
                          const isSaved = student.attendance_id !== null;
                          return (
                            <tr key={student.student_id}>
                              <td className="mono-cell">{student.roll_number || '—'}</td>
                              <td className="mono-cell">{student.enrollment_no}</td>
                              <td style={{ fontWeight: 500 }}>{student.full_name}</td>
                              <td>
                                <div className="toggle-group">
                                  <button
                                    type="button"
                                    disabled={isClosed || isSaved}
                                    className={`toggle-btn ${
                                      currentVal === 'PRESENT' ? 'active-present' : ''
                                    }`}
                                    onClick={() => setStudentMark(student.student_id, 'PRESENT')}
                                  >
                                    Present
                                  </button>
                                  <button
                                    type="button"
                                    disabled={isClosed || isSaved}
                                    className={`toggle-btn ${
                                      currentVal === 'ABSENT' ? 'active-absent' : ''
                                    }`}
                                    onClick={() => setStudentMark(student.student_id, 'ABSENT')}
                                  >
                                    Absent
                                  </button>
                                </div>
                              </td>
                              <td>
                                {isSaved ? (
                                  <span style={{ fontSize: 12, color: 'var(--on-surface-variant)' }}>
                                    {student.remarks || 'Saved'}
                                  </span>
                                ) : (
                                  <input
                                    type="text"
                                    className="form-control"
                                    disabled={isClosed}
                                    placeholder="Optional remarks..."
                                    value={remarksMap[student.student_id] || ''}
                                    onChange={(e) =>
                                      setRemarksMap((prev) => ({
                                        ...prev,
                                        [student.student_id]: e.target.value,
                                      }))
                                    }
                                    style={{ minHeight: 32, padding: '4px 8px', fontSize: 12 }}
                                  />
                                )}
                              </td>
                              <td>
                                {isSaved ? (
                                  !isClosed ? (
                                    <button
                                      type="button"
                                      className="btn btn-secondary btn-sm"
                                      onClick={() => openEditModal(student)}
                                    >
                                      Change
                                    </button>
                                  ) : (
                                    <StatusBadge label="Saved" variant="neutral" />
                                  )
                                ) : (
                                  <StatusBadge
                                    label={currentVal ? 'Staged' : 'Unmarked'}
                                    variant={currentVal ? 'info' : 'warning'}
                                  />
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {!isClosed ? (
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        flexWrap: 'wrap',
                        gap: 12,
                        marginTop: 16,
                      }}
                    >
                      <div style={{ fontSize: 13, color: 'var(--on-surface-variant)' }}>
                        Total: <strong className="mono-cell">{summaryStats.total}</strong> ·
                        Present: <strong className="mono-cell">{summaryStats.present}</strong> ·
                        Absent: <strong className="mono-cell">{summaryStats.absent}</strong> ·
                        Unmarked: <strong className="mono-cell">{summaryStats.unmarked}</strong>
                      </div>

                      <div className="table-actions">
                        <button
                          type="button"
                          className="btn btn-secondary"
                          disabled={saving || summaryStats.toSaveCount === 0}
                          onClick={() => initiateSave(false)}
                        >
                          Save Attendance ({summaryStats.toSaveCount})
                        </button>
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={saving}
                          onClick={() => initiateSave(true)}
                        >
                          Save &amp; Finalize Lecture
                        </button>
                      </div>
                    </div>
                  ) : null}
                </>
              )}
            </div>
          ) : null}
        </>
      )}

      <ConfirmDialog
        isOpen={Boolean(confirmSaveMode)}
        title={confirmSaveMode === 'CLOSE' ? 'Save & Finalize Lecture' : 'Confirm Save Attendance'}
        message={
          currentContext
            ? `${currentContext.subject_code} (Sem ${currentContext.semester} Div ${
                currentContext.division
              }) on ${formatShortDate(currentContext.lecture_date)} — Present: ${
                summaryStats.present
              }, Absent: ${summaryStats.absent}, Total: ${summaryStats.total}.`
            : ''
        }
        confirmLabel={confirmSaveMode === 'CLOSE' ? 'Save & Finalize' : 'Save Attendance'}
        confirmVariant="primary"
        loading={saving}
        onConfirm={handleConfirmCommit}
        onCancel={() => setConfirmSaveMode(null)}
      />

      <Modal
        isOpen={Boolean(editingStudent)}
        title={editingStudent ? `Change Attendance: ${editingStudent.full_name}` : 'Change Attendance'}
        onClose={() => setEditingStudent(null)}
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setEditingStudent(null)}>
              Cancel
            </button>
            <button type="submit" form="edit-att-form" className="btn btn-primary" disabled={saving}>
              {saving ? 'Updating...' : 'Save Change'}
            </button>
          </>
        }
      >
        <form id="edit-att-form" className="form-grid" onSubmit={handleUpdateSingle}>
          <div className="form-group full-width">
            <label className="form-label">Attendance Status *</label>
            <select
              className="form-control"
              value={editStatus}
              onChange={(e) => setEditStatus(e.target.value)}
            >
              <option value="PRESENT">PRESENT</option>
              <option value="ABSENT">ABSENT</option>
            </select>
          </div>
          <div className="form-group full-width">
            <label className="form-label">Reason for Change *</label>
            <input
              type="text"
              className="form-control"
              required
              placeholder="e.g. Late arrival verified by faculty"
              value={editRemarks}
              onChange={(e) => setEditRemarks(e.target.value)}
            />
          </div>
        </form>
      </Modal>
    </div>
  );
}
