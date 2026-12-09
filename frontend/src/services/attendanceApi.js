import api from './api';

export const authApi = {
  login: (usernameOrEmail, password) =>
    api.post('/auth/login', {
      username_or_email: usernameOrEmail,
      password,
    }),
  me: () => api.get('/auth/me'),
  logout: () => api.post('/auth/logout'),
};

export const adminApi = {
  getDashboard: (params) => api.get('/dashboard/admin', { params }),

  // Students
  listStudents: (params) => api.get('/students', { params }),
  createStudent: (data) => api.post('/students', data),
  getStudent: (id) => api.get(`/students/${id}`),
  updateStudent: (id, data) => api.put(`/students/${id}`, data),
  updateStudentStatus: (id, isActive) =>
    api.patch(`/students/${id}/status`, { is_active: isActive }),
  deleteStudent: (id) => api.delete(`/students/${id}`),

  // Professors
  listProfessors: (params) => api.get('/professors', { params }),
  createProfessor: (data) => api.post('/professors', data),
  updateProfessor: (id, data) => api.put(`/professors/${id}`, data),
  deleteProfessor: (id) => api.delete(`/professors/${id}`),
  getProfessorMarkingHistory: (id) => api.get(`/professors/${id}/marking-history`),

  // Academic Years
  listAcademicYears: () => api.get('/academic-years'),
  createAcademicYear: (data) => api.post('/academic-years', data),
  updateAcademicYear: (id, data) => api.patch(`/academic-years/${id}`, data),

  // Semesters & Divisions
  listSections: (params) => api.get('/sections', { params }),
  createSection: (data) => api.post('/sections', data),
  updateSection: (id, data) => api.patch(`/sections/${id}`, data),
  deleteSection: (id) => api.delete(`/sections/${id}`),

  // Subjects
  listSubjects: (params) => api.get('/subjects', { params }),
  createSubject: (data) => api.post('/subjects', data),
  updateSubject: (id, data) => api.put(`/subjects/${id}`, data),
  deleteSubject: (id) => api.delete(`/subjects/${id}`),

  // Subject Offerings
  listOfferings: (params) => api.get('/subject-offerings', { params }),
  createOffering: (data) => api.post('/subject-offerings', data),
  updateOffering: (id, data) => api.patch(`/subject-offerings/${id}`, data),
  deleteOffering: (id) => api.delete(`/subject-offerings/${id}`),

  // Enrollments
  listEnrollments: (params) => api.get('/enrollments', { params }),
  createEnrollment: (data) => api.post('/enrollments', data),
  updateEnrollment: (id, data) => api.patch(`/enrollments/${id}`, data),
};

export const professorApi = {
  getDashboard: () => api.get('/dashboard/professor'),
  getMySubjects: () => api.get('/professors/my-subjects'),
  getMyClasses: (params) => api.get('/professors/my-classes', { params }),
  getOfferingRoster: (offeringId, params) =>
    api.get(`/offerings/${offeringId}/roster`, { params }),
  listLectures: (params) => api.get('/lectures', { params }),
  createLecture: (data) => api.post('/lectures', data),
  getLectureRoster: (lectureId) => api.get(`/lectures/${lectureId}/roster`),
  submitLectureAttendance: (lectureId, data) =>
    api.post(`/lectures/${lectureId}/attendance`, data),
  closeLecture: (lectureId) => api.post(`/lectures/${lectureId}/close`),
  updateSingleAttendance: (attendanceId, data) =>
    api.put(`/attendance/${attendanceId}`, data),
  listAttendanceRecords: (params) => api.get('/attendance/records', { params }),
  getAttendanceHistory: (params) => api.get('/attendance/history', { params }),
  getLectureAudit: (lectureId) => api.get(`/attendance/audit/${lectureId}`),
  listAuditLogs: (params) => api.get('/attendance/audit', { params }),
};

export const reportsApi = {
  getFilterContext: () => api.get('/filters/context'),
  getDepartmentSettings: () => api.get('/settings/department'),
  getReports: (params) => api.get('/reports/attendance', { params }),
  exportCsv: (params) =>
    api.get('/reports/attendance/export', {
      params,
      responseType: 'blob',
    }),
  getStudentIndividualReport: (studentId, params) =>
    api.get(`/reports/student/${studentId}`, { params }),
  getStudentMonthlyReport: (studentId, params) =>
    api.get(`/reports/student/${studentId}/monthly`, { params }),
  exportStudentIndividualCsv: (studentId, params) =>
    api.get(`/reports/student/${studentId}/export`, {
      params,
      responseType: 'blob',
    }),
  getMonthlyReport: (params) => api.get('/reports/monthly', { params }),
  getSubjectReport: (params) => api.get('/reports/subject', { params }),
  getAttendanceHistoryReport: (params) =>
    api.get('/reports/attendance-history', { params }),
  exportMonthlyCsv: (params) =>
    api.get('/reports/monthly/export', {
      params,
      responseType: 'blob',
    }),
  exportUnifiedCsv: (params) =>
    api.get('/reports/export/csv', {
      params,
      responseType: 'blob',
    }),
  exportPdf: (params) =>
    api.get('/reports/export/pdf', {
      params,
      responseType: 'blob',
    }),
};

export const dbConsoleApi = {
  getOverview: () => api.get('/db-console/overview'),
  getIntegrityChecks: () => api.get('/db-console/integrity-checks'),
  listQueries: () => api.get('/db-console/queries'),
  executeQuery: (queryKey) =>
    api.post('/db-console/queries/execute', { query_key: queryKey }),
};
