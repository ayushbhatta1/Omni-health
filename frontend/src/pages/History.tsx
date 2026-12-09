import { useCallback, useEffect, useState } from 'react';
import { ApiError, getAnalysisHistory } from '../services/api';
import { ApiErrorMessage, Loading, StatusMessage } from '../components/StatusMessage';
import type { AnalysisHistory } from '../types';

const formatDate = (value: Date | string) =>
  new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value));

export default function History() {
  const [history, setHistory] = useState<AnalysisHistory[] | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const load = useCallback(async () => {
    setHistory(null);
    setError(null);
    try {
      setHistory(await getAnalysisHistory());
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError('server', 'Could not load history.'));
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  return (
    <div className="container page">
      <h1>History</h1>
      <p className="lead">The API keeps no analysis history, so this list stays empty by design.</p>
      <div aria-live="polite">
        {!history && !error && <Loading label="Loading history" />}
        {error && <ApiErrorMessage error={error} onRetry={load} />}
        {history?.length === 0 && (
          <StatusMessage title="No saved results">
            <p>Results are shown once and are not stored anywhere.</p>
          </StatusMessage>
        )}
        {history && history.length > 0 && (
          <ul className="history-list">
            {history.map(item => (
              <li key={item.id} className="card">
                <p className="muted">{formatDate(item.date)} · {item.type}</p>
                <ul className="result__list">{item.findings.map((f, i) => <li key={i}>{f}</li>)}</ul>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
