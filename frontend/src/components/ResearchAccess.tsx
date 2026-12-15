import { useState, type FormEvent, type ReactNode } from 'react';
import { closeSession, hasSession, openSession } from '../services/api';
import { usePageHeading } from '../hooks/usePageHeading';

export function ResearchAccess({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(hasSession);
  const [token, setToken] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const heading = usePageHeading('Researcher access');

  async function connect(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await openSession(token.trim());
      setToken('');
      setOpen(true);
    } catch {
      setError('Could not verify access. Check the API connection and your summary token.');
    } finally {
      setBusy(false);
    }
  }

  if (open) return <>
    <div className="container workspace-lock">
      <button className="button button--ghost" onClick={() => { closeSession(); setOpen(false); }}>Lock workspace</button>
    </div>
    {children}
  </>;
  return <div className="container page page--narrow">
    <div className="research-banner"><h1 tabIndex={-1} ref={heading}>Researcher access</h1>
      <p>Unlock the sample intake with a summary token from your lab operator.</p></div>
    <form className="card access-form" onSubmit={connect}>
      <label htmlFor="summary-token">Summary access token</label>
      <input id="summary-token" type="password" autoComplete="off" value={token} required
        onChange={event => setToken(event.target.value)} />
      <p className="field__help">The token stays in this tab’s memory until you lock or reload the workspace.</p>
      {error && <p className="field__error" role="alert">{error}</p>}
      <button className="button" disabled={busy || !token.trim()}>{busy ? 'Checking access…' : 'Unlock workspace'}</button>
    </form>
  </div>;
}
