import { forwardRef, type ReactNode } from 'react';
import type { ApiError } from '../services/api';

type Props = { title: string; children?: ReactNode; tone?: 'info' | 'error' | 'notice'; action?: ReactNode };

/** Shared block for empty, error, offline and model-unavailable states. */
export function StatusMessage({ title, children, tone = 'info', action }: Props) {
  return (
    <div className={`status status--${tone}`} role={tone === 'error' ? 'alert' : undefined}>
      <p className="status__title">{title}</p>
      {children && <div className="status__body">{children}</div>}
      {action}
    </div>
  );
}

// tabIndex -1 so the page can move focus here when a retry starts
export const Loading = forwardRef<HTMLDivElement, { label: string }>(function Loading({ label }, ref) {
  return (
    <div className="loading" role="status" tabIndex={-1} ref={ref}>
      <span className="spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
});

const titles: Record<ApiError['kind'], string> = {
  offline: 'You are offline',
  network: 'Service not reachable',
  unavailable: 'Model unavailable',
  rejected: 'Input not accepted',
  server: 'Something went wrong',
};

export function ApiErrorMessage({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return (
    <StatusMessage
      title={titles[error.kind]}
      tone={error.kind === 'unavailable' ? 'notice' : 'error'}
      action={onRetry && error.kind !== 'rejected' && (
        <button type="button" className="button button--secondary" onClick={onRetry}>Try again</button>
      )}
    >
      <p>{error.message}</p>
      {error.kind === 'unavailable' && (
        <p>The other input types may still work.</p>
      )}
    </StatusMessage>
  );
}
