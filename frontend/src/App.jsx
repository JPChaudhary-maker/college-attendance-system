import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { LoadingSpinner } from './components/common/UIPrimitives';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import AdminLayout from './layouts/AdminLayout';
import ProfessorLayout from './layouts/ProfessorLayout';
import LoginPage from './pages/LoginPage';
import AdminDashboardPage from './pages/admin/AdminDashboardPage';
import StudentsPage from './pages/admin/StudentsPage';
import MonthlyReportsPage from './pages/common/MonthlyReportsPage';
import StudentReportsPage from './pages/common/StudentReportsPage';
import MyClassesPage from './pages/professor/MyClassesPage';
import ProfessorDashboardPage from './pages/professor/ProfessorDashboardPage';
import TakeAttendancePage from './pages/professor/TakeAttendancePage';

function ProtectedPortal({ allowedRole, LayoutComponent }) {
  const { user, loading, logout } = useAuth();

  if (loading) {
    return (
      <div style={{ padding: 48 }}>
        <LoadingSpinner label="Verifying session..." />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.role !== allowedRole) {
    return (
      <Navigate
        to={user.role === 'ADMIN' ? '/admin/dashboard' : '/professor/dashboard'}
        replace
      />
    );
  }

  const layoutUser = {
    displayName: user.full_name,
    role: user.role === 'ADMIN' ? 'Admin' : 'Faculty',
  };

  return <LayoutComponent user={layoutUser} onLogout={logout} />;
}

function DefaultRedirect() {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div style={{ padding: 48 }}>
        <LoadingSpinner label="Loading..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return (
    <Navigate
      to={user.role === 'ADMIN' ? '/admin/dashboard' : '/professor/dashboard'}
      replace
    />
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />

            <Route
              path="/admin"
              element={<ProtectedPortal allowedRole="ADMIN" LayoutComponent={AdminLayout} />}
            >
              <Route index element={<Navigate to="/admin/dashboard" replace />} />
              <Route path="dashboard" element={<AdminDashboardPage />} />
              <Route path="students" element={<StudentsPage />} />
              <Route path="mark-attendance" element={<TakeAttendancePage isProfessor={false} />} />
              <Route path="student-reports" element={<StudentReportsPage />} />
              <Route path="monthly-reports" element={<MonthlyReportsPage />} />
              <Route path="*" element={<Navigate to="/admin/dashboard" replace />} />
            </Route>

            <Route
              path="/professor"
              element={
                <ProtectedPortal allowedRole="PROFESSOR" LayoutComponent={ProfessorLayout} />
              }
            >
              <Route index element={<Navigate to="/professor/dashboard" replace />} />
              <Route path="dashboard" element={<ProfessorDashboardPage />} />
              <Route path="students" element={<MyClassesPage />} />
              <Route path="mark-attendance" element={<TakeAttendancePage isProfessor={true} />} />
              <Route path="student-reports" element={<StudentReportsPage />} />
              <Route path="monthly-reports" element={<MonthlyReportsPage />} />
              <Route path="*" element={<Navigate to="/professor/dashboard" replace />} />
            </Route>

            <Route path="*" element={<DefaultRedirect />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
