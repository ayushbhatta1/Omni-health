import { forwardRef, type ReactNode } from 'react';
import type { ApiError } from '../services/api';

type Props = { title: string; children?: ReactNode; tone?: 'info' | 'error' | 'notice'; action?: ReactNode; titleId?: string };

/** Shared block for empty, error, offline and model-unavailable states. */
export function StatusMessage({ title, children, tone = 'info', action, titleId }: Props) {
  return (
    <div className={`status status--${tone}`} role={tone === 'error' ? 'alert' : undefined}>
      {/* With an id, the title can take focus (tabIndex -1) when the page moves focus to it */}
      <p className="status__title" id={titleId} tabIndex={titleId ? -1 : undefined}>{title}</p>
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
  busy: 'Server busy',
  unavailable: 'Model unavailable',
  rejected: 'Input not accepted',
  server: 'Something went wrong',
};

export function ApiErrorMessage({ error, onRetry, titleId }: { error: ApiError; onRetry?: () => void; titleId?: string }) {
  return (
    <StatusMessage
      title={titles[error.kind]}
      titleId={titleId}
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
