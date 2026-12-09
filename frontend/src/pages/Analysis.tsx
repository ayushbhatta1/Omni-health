import { useId, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AnalysisResult } from '../components/AnalysisResult';
import { ApiErrorMessage, Loading } from '../components/StatusMessage';
import { analyzeImage, analyzeAudio, analyzeVideo, analyzeText, ApiError, type AnalysisResponse } from '../services/api';

const MAX_BYTES = 10 * 1024 * 1024;
const MAX_CHARS = 5000;
const media = {
  image: { accept: '.png,.jpg,.jpeg,.gif,image/png,image/jpeg,image/gif', formats: 'PNG, JPEG or GIF', send: analyzeImage },
  audio: { accept: '.mp3,.wav,.ogg,.m4a,audio/mpeg,audio/wav,audio/ogg,audio/mp4', formats: 'MP3, WAV, OGG or M4A', send: analyzeAudio },
  video: { accept: '.mp4,.mov,.avi,.webm,video/mp4,video/quicktime,video/x-msvideo,video/webm', formats: 'MP4, MOV, AVI or WebM', send: analyzeVideo },
};
type Mode = keyof typeof media | 'text';
const modes: Mode[] = ['image', 'audio', 'video', 'text'];
const title = (mode: Mode) => mode[0].toUpperCase() + mode.slice(1);

function Intake({ mode }: { mode: Mode }) {
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [fieldError, setFieldError] = useState('');
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const ready = mode === 'text' ? Boolean(text.trim()) : Boolean(file);

  function reset() {
    setResult(null); setApiError(null); setFieldError('');
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault();
    if (busy || !ready) return;
    reset();
    if (file && (!file.size || file.size > MAX_BYTES)) {
      setFieldError('Choose a file that is not empty and is at most 10 MiB.');
      return;
    }
    setBusy(true);
    try {
      setResult(mode === 'text' ? await analyzeText(text.trim()) : await media[mode].send(file!));
    } catch (err) {
      const error = err instanceof ApiError ? err : new ApiError('server', 'The request failed. Try again.');
      // Problems with the input itself belong next to the field
      if (error.kind === 'rejected') setFieldError(error.message); else setApiError(error);
    } finally {
      setBusy(false);
    }
  }

  const help = mode === 'text' ? `${text.length} / ${MAX_CHARS} characters` : `${media[mode].formats}, up to 10 MiB`;
  const describedBy = `${id}-help` + (fieldError ? ` ${id}-error` : '');

  return (
    <>
      <form className="card form" onSubmit={submit} noValidate aria-busy={busy}>
        <div className="field">
          <label htmlFor={`${id}-input`}>
            {mode === 'text' ? 'Synthetic symptom description' : `Sample ${mode} file`}
          </label>
          {mode === 'text' ? (
            <textarea id={`${id}-input`} rows={6} value={text} maxLength={MAX_CHARS} required disabled={busy}
              aria-describedby={describedBy} aria-invalid={fieldError ? true : undefined}
              onChange={event => { setText(event.target.value); reset(); }} />
          ) : (
            <input id={`${id}-input`} type="file" accept={media[mode].accept} required disabled={busy}
              aria-describedby={describedBy} aria-invalid={fieldError ? true : undefined}
              onChange={event => { setFile(event.target.files?.[0] ?? null); reset(); }} />
          )}
          <p id={`${id}-help`} className="field__help">{help}</p>
          {fieldError && <p id={`${id}-error`} className="field__error" role="alert">{fieldError}</p>}
        </div>
        <button type="submit" className="button" disabled={!ready || busy}>
          {busy ? 'Processing sample…' : 'Analyze sample'}
        </button>
      </form>
      <div className="results-region" aria-live="polite">
        {busy && <Loading label="Processing sample. Large models can take a while on first use." />}
        {apiError && <ApiErrorMessage error={apiError} onRetry={() => void submit()} />}
        {result && <AnalysisResult result={result} />}
      </div>
    </>
  );
}

export default function Analysis() {
  const [params] = useSearchParams();
  const mode = modes.find(value => value === params.get('type')) ?? 'image';
  return (
    <div className="container page page--narrow">
      <h1>Sample analysis</h1>
      <p className="lead">Use synthetic or de-identified samples only.</p>
      <div className="privacy">
        <p><strong>What happens to your input:</strong> it is sent only to the configured API. Text is processed in
          memory; files are written to a temporary file and deleted as soon as processing ends. The API keeps no
          history, database or logs of what you submit, and this page forgets the result when you leave or reload it.
          Only your theme choice is saved in this browser.</p>
      </div>
      <nav aria-label="Input type">
        <ul className="segmented">
          {modes.map(value => (
            <li key={value}>
              <Link to={'/analysis?type=' + value} aria-current={mode === value ? 'page' : undefined}>{title(value)}</Link>
            </li>
          ))}
        </ul>
      </nav>
      <Intake key={mode} mode={mode} />
    </div>
  );
}
