import {useEffect, useState, type ReactNode} from 'react';
import {api, authToken, setAuthToken} from './api';

export function AccessGate({children}: {children: ReactNode}) {
  const [required, setRequired] = useState<boolean | null>(null);
  const [token, setToken] = useState(authToken);
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    api<{auth_required?: boolean}>('/health').then(h => {if(active) setRequired(!!h.auth_required)}).catch(() => {if(active) setRequired(false)});
    const changed = () => setToken(authToken());
    window.addEventListener('robomind-auth', changed);
    return () => {active = false; window.removeEventListener('robomind-auth', changed)};
  }, []);
  async function login(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError('');
    try {
      const result = await api<{token: string}>('/auth/login', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({password})});
      setAuthToken(result.token); setPassword('');
    } catch(e) {setError(e instanceof Error ? e.message : 'Sign-in failed')}
    finally {setBusy(false)}
  }
  if (required === null) return <p className="muted">Checking access…</p>;
  if (required && !token) return <section className="panel"><h2>Reviewer access</h2><p>Enter your access password to upload videos, evaluate sessions, and save ratings. Invited reviewers share the same session library.</p><form onSubmit={login} className="upload-form"><label className="field">Access password<input type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)}/></label><button className="button dark" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>{error && <p role="alert" className="form-error">{error}</p>}</form></section>;
  return <>{required && <div className="section-heading"><span className="muted">Reviewer access active · shared library</span><button className="text-button" onClick={() => setAuthToken(null)}>Sign out</button></div>}{children}</>;
}
