import React from 'react';
import {
  BarChartIcon,
  ClipboardCheckIcon,
  DashboardIcon,
  FileTextIcon,
  UsersIcon,
} from '../components/common/Icons';
import DashboardShell from './DashboardShell';

const ADMIN_NAV_ITEMS = [
  { to: '/admin/dashboard', label: 'Dashboard', icon: DashboardIcon },
  { to: '/admin/students', label: 'Students', icon: UsersIcon },
  { to: '/admin/mark-attendance', label: 'Mark Attendance', icon: ClipboardCheckIcon },
  { to: '/admin/student-reports', label: 'Student Reports', icon: FileTextIcon },
  { to: '/admin/monthly-reports', label: 'Monthly Reports', icon: BarChartIcon },
];

export default function AdminLayout({ user, onLogout }) {
  return (
    <DashboardShell
      portalTitle="Department Portal"
      headerTitle="CSE Department Attendance System"
      navItems={ADMIN_NAV_ITEMS}
      user={user}
      fallbackRole="Admin"
      onLogout={onLogout}
    />
  );
}
