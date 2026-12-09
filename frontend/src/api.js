const API_BASE = (import.meta.env.VITE_API_BASE || '/api').replace(/\/$/, '');
const SESSION_KEY = 'agendapp_react_session';
const LOCAL_API_ERROR = 'El frontend está abierto, pero Django no responde. Inicia la tarea “AgendApp: iniciar API Django” en VS Code y vuelve a intentar.';

async function request(url, options) {
  try {
    return await fetch(url, options);
  } catch (error) {
    if (error?.name === 'AbortError') throw error;
    throw new Error(API_BASE === '/api' ? LOCAL_API_ERROR : 'No se pudo conectar con el servidor. Revisa la conexión y vuelve a intentar.');
  }
}

function responseError(response, data) {
  const message = explain(data, `Error HTTP ${response.status}`);
  if (API_BASE === '/api' && response.status >= 500 && /proxy error|ECONNREFUSED 127\.0\.0\.1:8000|socket hang up/i.test(message)) {
    return LOCAL_API_ERROR;
  }
  return message;
}

export function readSession() {
  try {
    return JSON.parse(sessionStorage.getItem(SESSION_KEY) || 'null');
  } catch {
    return null;
  }
}

export function saveSession(session) {
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
}

export function clearSession() {
  sessionStorage.removeItem(SESSION_KEY);
}

// Consulta el endpoint de salud usando la misma base de API. Devuelve true
// solo si el backend responde 2xx dentro de 5 segundos.
export async function checkHealth() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(`${API_BASE}/health/`, { signal: controller.signal, cache: 'no-store' });
    return response.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timeout);
  }
}

function explain(data, fallback) {
  if (!data) return fallback;
  if (typeof data === 'string') return data;
  if (data.error) return Array.isArray(data.error) ? data.error.join(' ') : String(data.error);
  if (data.detail) return String(data.detail);
  return Object.entries(data)
    .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : typeof value === 'object' ? JSON.stringify(value) : value}`)
    .join(' · ') || fallback;
}

async function decode(response) {
  if (response.status === 204) return null;
  const text = await response.text();
  if (!text) return null;
  try { return JSON.parse(text); } catch { return { detail: text }; }
}

async function refreshAccess(session) {
  if (!session?.refresh) return null;
  const response = await request(`${API_BASE}/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: session.refresh }),
  });
  const data = await decode(response);
  if (!response.ok) {
    const message = responseError(response, data);
    if (message === LOCAL_API_ERROR) throw new Error(message);
    return null;
  }
  if (!data?.access) return null;
  const updated = { ...session, access: data.access, refresh: data.refresh || session.refresh };
  saveSession(updated);
  return updated.access;
}

export async function api(path, options = {}, retry = true) {
  const session = readSession();
  const headers = new Headers(options.headers || {});
  if (options.body && !(options.body instanceof FormData)) headers.set('Content-Type', 'application/json');
  if (session?.access) headers.set('Authorization', `Bearer ${session.access}`);
  const response = await request(`${API_BASE}${path}`, { ...options, headers });
  if (response.status === 401 && retry && session?.refresh && !path.startsWith('/auth/')) {
    const fresh = await refreshAccess(session);
    if (fresh) return api(path, options, false);
    clearSession();
    window.dispatchEvent(new CustomEvent('agendapp:session-expired'));
  }
  const data = await decode(response);
  if (!response.ok) throw new Error(responseError(response, data));
  return data;
}

export const apiGet = (path) => api(path);
export const apiPost = (path, payload) => api(path, { method: 'POST', body: JSON.stringify(payload) });
export const apiPatch = (path, payload) => api(path, { method: 'PATCH', body: JSON.stringify(payload) });
export const apiDelete = (path) => api(path, { method: 'DELETE' });

export function rows(data) {
  return Array.isArray(data) ? data : Array.isArray(data?.results) ? data.results : [];
}
