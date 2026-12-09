import React from 'react';
import {
  BarChartIcon,
  ClipboardCheckIcon,
  DashboardIcon,
  FileTextIcon,
  UsersIcon,
} from '../components/common/Icons';
import DashboardShell from './DashboardShell';

const PROFESSOR_NAV_ITEMS = [
  { to: '/professor/dashboard', label: 'Dashboard', icon: DashboardIcon },
  { to: '/professor/students', label: 'Students', icon: UsersIcon },
  { to: '/professor/mark-attendance', label: 'Mark Attendance', icon: ClipboardCheckIcon },
  { to: '/professor/student-reports', label: 'Student Reports', icon: FileTextIcon },
  { to: '/professor/monthly-reports', label: 'Monthly Reports', icon: BarChartIcon },
];

export default function ProfessorLayout({ user, onLogout }) {
  return (
    <DashboardShell
      portalTitle="Faculty Portal"
      headerTitle="CSE Department Attendance System"
      navItems={PROFESSOR_NAV_ITEMS}
      user={user}
      fallbackRole="Faculty"
      onLogout={onLogout}
    />
  );
}
