import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { BrandDatabaseIcon } from '../components/common/Icons';
import { AlertBanner, StatusBadge } from '../components/common/UIPrimitives';
import { useAuth } from '../context/AuthContext';
import { getApiErrorMessage } from '../services/api';

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();

  const [usernameOrEmail, setUsernameOrEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (user) {
    return (
      <Navigate
        to={user.role === 'ADMIN' ? '/admin/dashboard' : '/professor/dashboard'}
        replace
      />
    );
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!usernameOrEmail.trim() || !password) {
      setError('Please enter both username/email and password.');
      return;
    }

    setSubmitting(true);
    try {
      const loggedIn = await login(usernameOrEmail.trim(), password);
      navigate(
        loggedIn.role === 'ADMIN' ? '/admin/dashboard' : '/professor/dashboard',
        { replace: true }
      );
    } catch (err) {
      setError(getApiErrorMessage(err, 'Unable to sign in. Check your credentials.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-brand-header">
          <span className="brand-mark" aria-hidden="true">
            <BrandDatabaseIcon size={16} />
          </span>
          <StatusBadge label="CSE Department • AttendDB" variant="success" dot />
        </div>

        <h1 className="login-brand">AttendDB</h1>
        <p className="login-subtitle">
          Department of Computer Science &amp; Engineering — Student Attendance Management System.
        </p>

        <AlertBanner type="error" message={error} onClose={() => setError('')} />

        <form onSubmit={handleSubmit}>
          <div className="form-group" style={{ marginBottom: 14 }}>
            <label className="form-label" htmlFor="login-identifier">
              Username or Email
            </label>
            <input
              id="login-identifier"
              type="text"
              className="form-control"
              placeholder="e.g. admin@college.edu or prof.sharma"
              value={usernameOrEmail}
              onChange={(e) => setUsernameOrEmail(e.target.value)}
              autoComplete="username"
              required
            />
          </div>

          <div className="form-group" style={{ marginBottom: 18 }}>
            <label className="form-label" htmlFor="login-password">
              Password
            </label>
            <input
              id="login-password"
              type="password"
              className="form-control"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>

          <button
            type="submit"
            className="btn btn-primary"
            style={{ width: '100%' }}
            disabled={submitting}
          >
            {submitting ? 'Signing in...' : 'Sign In to Portal'}
          </button>
        </form>

        <div className="helper-info-box" style={{ marginTop: 18, marginBottom: 0 }}>
          <strong>Role-Based Portals:</strong> Administrators manage curricula, enrollments, audit
          trails, and the Database Console. Faculty manage lectures and manual roll calls.
        </div>
      </div>
    </div>
  );
}
