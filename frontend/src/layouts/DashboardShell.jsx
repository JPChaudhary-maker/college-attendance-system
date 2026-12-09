import React, { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  BrandDatabaseIcon,
  LogoutIcon,
  SidebarToggleIcon,
} from '../components/common/Icons';

const SIDEBAR_STORAGE_KEY = 'attenddb_sidebar_collapsed';

export default function DashboardShell({
  portalTitle,
  headerTitle,
  navItems,
  user,
  fallbackRole,
  onLogout,
}) {
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      // Ignore storage errors
    }
  }, [collapsed]);

  return (
    <div className={`app-shell ${collapsed ? 'sidebar-collapsed' : ''}`.trim()}>
      <aside className="sidebar">
        <div className="sidebar-header">
          <div className="sidebar-header-top">
            <div className="sidebar-brand-row">
              <span className="brand-mark" aria-hidden="true">
                <BrandDatabaseIcon size={16} />
              </span>
              <span className="sidebar-brand">AttendDB</span>
            </div>

            <button
              type="button"
              className="sidebar-collapse-btn"
              onClick={() => setCollapsed((prev) => !prev)}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            >
              <SidebarToggleIcon size={15} collapsed={collapsed} />
            </button>
          </div>
          <div className="sidebar-subtitle">CSE Department • {portalTitle}</div>

          <button
            type="button"
            className="btn btn-secondary btn-sm btn-with-icon sidebar-mobile-logout"
            onClick={onLogout}
          >
            <LogoutIcon size={14} />
            <span>Sign out</span>
          </button>
        </div>

        <nav className="sidebar-nav" aria-label={`${portalTitle} Navigation`}>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                title={item.label}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? 'active' : ''}`.trim()
                }
              >
                {Icon ? <Icon size={16} /> : null}
                <span className="sidebar-link-label">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <button
            type="button"
            className="sidebar-link sidebar-logout"
            onClick={onLogout}
            title="Sign out"
          >
            <LogoutIcon size={16} />
            <span className="sidebar-link-label">Sign out</span>
          </button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <h2 className="topbar-title">{headerTitle}</h2>
          </div>

          <div className="topbar-user">
            <span className="topbar-db-pill">
              <span className="db-dot" aria-hidden="true" />
              CSE Department
            </span>
            {user?.displayName ? (
              <span className="topbar-user-name">{user.displayName}</span>
            ) : null}
            <span className="topbar-user-role">
              {user?.role || fallbackRole}
            </span>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
