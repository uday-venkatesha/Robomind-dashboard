export const apiBase = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const tokenKey = 'robomind-session';
export const authToken = () => sessionStorage.getItem(tokenKey);
export function setAuthToken(token: string | null) {
  if (token) sessionStorage.setItem(tokenKey, token);
  else sessionStorage.removeItem(tokenKey);
  window.dispatchEvent(new Event('robomind-auth'));
}
export const mediaUrl = (path: string) => `${apiBase}${path}`;
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  const token = authToken();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const r = await fetch(`${apiBase}/api${path}`, { ...init, headers });
  const body = await r.json().catch(() => null);
  if (r.status === 401 && path !== '/auth/login' && token) setAuthToken(null);
  if (!r.ok || !body) throw Error(typeof body?.detail === 'string' ? body.detail : !body ? 'Evaluation service unavailable. Please try again shortly.' : Array.isArray(body?.detail) ? body.detail.map((e: { msg: string }) => e.msg).join('; ') : 'Request failed');
  return body;
}
