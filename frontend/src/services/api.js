import axios from 'axios';

function isLocalOrPrivateHost(hostname) {
  if (!hostname) return false;
  if (hostname === 'localhost' || hostname === '127.0.0.1' || hostname === '::1') {
    return true;
  }
  if (/^10\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(hostname)) return true;
  if (/^192\.168\.\d{1,3}\.\d{1,3}$/.test(hostname)) return true;
  if (/^172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}$/.test(hostname)) return true;
  return false;
}

function normalizeConfiguredApiUrl(rawUrl) {
  const trimmed = rawUrl.trim().replace(/\/+$/, '');
  const isBrowser = typeof window !== 'undefined' && window.location?.hostname;

  try {
    const parsed = new URL(trimmed);
    const path =
      !parsed.pathname || parsed.pathname === '/'
        ? '/api'
        : parsed.pathname.replace(/\/+$/, '');

    const configuredIsLocal =
      parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1';

    if (
      isBrowser &&
      configuredIsLocal &&
      isLocalOrPrivateHost(window.location.hostname) &&
      window.location.hostname !== 'localhost' &&
      window.location.hostname !== '127.0.0.1'
    ) {
      return `${window.location.protocol}//${window.location.hostname}:${parsed.port || '8000'}${path}`;
    }

    return `${parsed.origin}${path}`;
  } catch {
    return trimmed;
  }
}

function resolveApiConfiguration() {
  const configured = import.meta.env.VITE_API_BASE_URL?.trim();
  const isBrowser = typeof window !== 'undefined' && window.location?.hostname;
  const currentHost = isBrowser ? window.location.hostname : '';

  if (configured) {
    if (configured.includes('dashboard.render.com')) {
      return {
        baseUrl: '/api',
        configError:
          'VITE_API_BASE_URL is pointing to dashboard.render.com instead of your live .onrender.com backend URL. Update it in Vercel Environment Variables and redeploy.',
      };
    }
    return { baseUrl: normalizeConfiguredApiUrl(configured), configError: '' };
  }

  if (import.meta.env.DEV || (isBrowser && isLocalOrPrivateHost(currentHost))) {
    const host = currentHost || '127.0.0.1';
    const proto = isBrowser ? window.location.protocol : 'http:';
    return { baseUrl: `${proto}//${host}:8000/api`, configError: '' };
  }

  return {
    baseUrl: '/api',
    configError:
      'Production API URL is not configured. Set VITE_API_BASE_URL in your Vercel Environment Variables and redeploy.',
  };
}

const { baseUrl: API_BASE_URL, configError: API_CONFIG_ERROR } = resolveApiConfiguration();

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 45000,
});

api.interceptors.request.use(
  (config) => {
    if (API_CONFIG_ERROR) {
      return Promise.reject(new Error(API_CONFIG_ERROR));
    }
    const token = localStorage.getItem('ams_access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error?.config?.url || '';
    if (
      error.response &&
      error.response.status === 401 &&
      !requestUrl.includes('/auth/login')
    ) {
      window.dispatchEvent(new CustomEvent('ams:unauthorized'));
    }
    return Promise.reject(error);
  }
);

export function getApiErrorMessage(error, fallback = 'An unexpected error occurred.') {
  if (API_CONFIG_ERROR && !error?.response) {
    return API_CONFIG_ERROR;
  }
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => item?.msg || JSON.stringify(item))
      .join('; ');
  }
  const status = error?.response?.status;
  if (status === 502 || status === 503 || status === 504) {
    return 'The backend service is waking up or temporarily unavailable. Please wait a few seconds and retry.';
  }
  if (error?.code === 'ECONNABORTED') {
    return 'Request timed out while waiting for the server. Please try again.';
  }
  if (!error?.response && (error?.code === 'ERR_NETWORK' || error?.message === 'Network Error')) {
    return import.meta.env.DEV
      ? `Cannot reach the API server at ${API_BASE_URL}. Ensure the FastAPI backend is running and CORS allows ${window.location.origin}.`
      : 'Unable to reach the backend server. Please verify the API URL, HTTPS certificate, and CORS settings.';
  }
  if (error?.message) {
    return error.message;
  }
  return fallback;
}

export default api;
