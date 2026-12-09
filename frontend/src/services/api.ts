export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

let sessionToken = '';

export function hasSession() { return Boolean(sessionToken); }
export function closeSession() { sessionToken = ''; }
export async function openSession(token: string) {
  await request('/session', { headers: { Authorization: 'Bearer ' + token } });
  sessionToken = token;
}

export interface AnalysisResponse {
  findings: string[];
  recommendations: string[];
  confidence: number | null;
  mode?: string;
  uncertainty?: string;
  disclaimer: string;
  // True when the input mentioned red-flag symptoms; models were not run
  urgent?: boolean;
  urgent_message?: string | null;
}

export type ApiErrorKind = 'offline' | 'network' | 'busy' | 'unavailable' | 'rejected' | 'server';

/** An API failure with a message that is safe to show as-is. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status?: number;

  constructor(kind: ApiErrorKind, message: string, status?: number) {
    super(message);
    this.kind = kind;
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    throw new ApiError('offline', 'You appear to be offline. Reconnect and try again.');
  }
  let response: Response;
  try {
    const headers = new Headers(init?.headers);
    if (sessionToken && !headers.has('Authorization')) headers.set('Authorization', 'Bearer ' + sessionToken);
    response = await fetch(API_URL + path, { ...init, headers, cache: 'no-store', redirect: 'error' });
  } catch (err) {
    if (init?.signal?.aborted) throw err;
    throw new ApiError('network', "The analysis service isn't reachable right now. Try again in a minute.");
  }
  if (response.ok) return (await response.json()) as T;

  // The API always answers errors with {"detail": "<message safe to show>"}
  let detail = '';
  try {
    const body = await response.json();
    if (typeof body?.detail === 'string') detail = body.detail;
  } catch {
    // Not JSON (for example a proxy error page)
  }
  // A busy server answers 503 with Retry-After; a missing model answers 503 without it
  if (response.status === 429 || (response.status === 503 && response.headers.has('Retry-After'))) {
    throw new ApiError('busy', 'The lab is busy or its request quota is full. Please try again later.', response.status);
  }
  if (response.status === 503) {
    throw new ApiError('unavailable', detail || 'This model is not available on the server.', 503);
  }
  if (response.status >= 400 && response.status < 500) {
    throw new ApiError('rejected', detail || 'The API rejected this input.', response.status);
  }
  throw new ApiError('server', 'The API hit an internal error. Try again later.', response.status);
}

const upload = (path: string) => (file: File, signal?: AbortSignal, inspect = false) => {
  const body = new FormData();
  body.append('file', file);
  return request<AnalysisResponse>(path + (inspect ? '?inspect=true' : ''), { method: 'POST', body, signal });
};

export const analyzeImage = upload('/analyze/image');
export const analyzeAudio = upload('/analyze/audio');
export const analyzeVideo = upload('/analyze/video');

export const analyzeText = (text: string, signal?: AbortSignal, inspect = false) =>
  request<AnalysisResponse>('/analyze/text' + (inspect ? '?inspect=true' : ''), {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });
