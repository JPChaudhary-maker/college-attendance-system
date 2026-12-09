import React from 'react';
import { useTheme } from '../../context/ThemeContext';
import {
  formatPercent,
  getAttendanceVariant,
  getStandingInfo,
} from '../../utils/formatters';
import { CheckCircleIcon, CloseIcon, MoonIcon, SunIcon } from './Icons';

export function PageHeader({ title, subtitle, actions }) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {subtitle ? <p>{subtitle}</p> : null}
      </div>
      {actions ? <div className="page-header-actions">{actions}</div> : null}
    </div>
  );
}

export function StatCard({
  label,
  value,
  valueSuffix = '',
  hint,
  monoHint = false,
  icon = null,
  variant = 'default',
  compact = false,
}) {
  const variantClass =
    variant === 'warning'
      ? 'stat-warning'
      : variant === 'danger'
        ? 'stat-danger'
        : variant === 'success'
          ? 'stat-success'
          : '';

  return (
    <article className={`stat-card ${variantClass}`.trim()}>
      <header className="stat-header">
        <span className="stat-label">{label}</span>
        {icon ? (
          <span className="stat-icon" aria-hidden="true">
            {icon}
          </span>
        ) : null}
      </header>
      <div className="stat-value-row">
        <span className={`stat-value ${compact ? 'stat-value-compact' : ''}`.trim()}>
          {value}
        </span>
        {valueSuffix ? <span className="stat-value-suffix">{valueSuffix}</span> : null}
      </div>
      {hint ? (
        <div className={`stat-hint ${monoHint ? 'mono-sm' : ''}`.trim()}>{hint}</div>
      ) : null}
    </article>
  );
}

export function StatusBadge({ label, variant = 'neutral', dot = false, pill = false }) {
  return (
    <span
      className={`badge ${dot ? 'badge-dot' : pill ? 'badge-pill' : 'badge-numeric'} badge-${variant}`.trim()}
    >
      {dot ? <span className="badge-dot-indicator" aria-hidden="true" /> : null}
      {label}
    </span>
  );
}

export function AttendanceBadge({ percentage }) {
  const formatted = formatPercent(percentage);
  const variant = getAttendanceVariant(percentage);
  return <StatusBadge label={formatted} variant={variant} />;
}

export function StandingBadge({ percentage }) {
  const { label, variant } = getStandingInfo(percentage);
  return <StatusBadge label={label} variant={variant} pill />;
}

export function AttendanceRateText({ percentage }) {
  const formatted = formatPercent(percentage);
  const variant = getAttendanceVariant(percentage);
  return <span className={`mono-cell rate-${variant}`}>{formatted}</span>;
}

export function MonoText({ children, fallback = '—' }) {
  const display =
    children === null || children === undefined || children === '' ? fallback : children;
  return <span className="mono-cell">{display}</span>;
}

export function ThemeToggleButton({ compact = false }) {
  const { isDark, toggleTheme } = useTheme();

  return (
    <button
      type="button"
      className={`btn btn-secondary ${compact ? 'btn-icon' : 'btn-sm btn-with-icon'}`.trim()}
      onClick={toggleTheme}
      aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
      title={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
    >
      {isDark ? <SunIcon size={15} /> : <MoonIcon size={15} />}
      {!compact ? <span>{isDark ? 'Light' : 'Dark'}</span> : null}
    </button>
  );
}

export function AlertBanner({ type = 'error', message, onClose }) {
  if (!message) return null;
  return (
    <div className={`alert alert-${type}`} role={type === 'success' ? 'status' : 'alert'}>
      <div className="alert-content">
        {type === 'success' ? (
          <span className="alert-icon" aria-hidden="true">
            <CheckCircleIcon size={16} />
          </span>
        ) : null}
        <span>{message}</span>
      </div>
      {onClose ? (
        <button
          type="button"
          className="btn btn-secondary btn-icon"
          aria-label="Dismiss notification"
          onClick={onClose}
        >
          <CloseIcon size={14} />
        </button>
      ) : null}
    </div>
  );
}

export function LoadingSpinner({ label = 'Loading data...' }) {
  return (
    <div className="state-box">
      <div className="spinner" />
      <div>{label}</div>
    </div>
  );
}

export function EmptyState({ title = 'No records found', description }) {
  return (
    <div className="state-box">
      <strong>{title}</strong>
      {description ? <p style={{ marginTop: 6 }}>{description}</p> : null}
    </div>
  );
}
