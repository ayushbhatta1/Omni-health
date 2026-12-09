import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { AnalysisResult, ClinicalNotice } from '../components/AnalysisResult';
import { ApiErrorMessage, Loading, StatusMessage } from '../components/StatusMessage';
import { usePageHeading } from '../hooks/usePageHeading';
import { analyzeImage, analyzeAudio, analyzeVideo, analyzeText, ApiError, type AnalysisResponse } from '../services/api';

const MAX_BYTES = 10 * 1024 * 1024;
const MAX_CHARS = 5000;
// Mirrors app/safety.py DISCLAIMER so the notice shows before anything is sent
const NOTICE = 'This is an informational screening aid for research use, not a diagnosis. It has no established clinical accuracy. For any health concern, talk to a doctor or other qualified clinician.';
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
  const [inspect, setInspect] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [cancelled, setCancelled] = useState(false);
  const [fieldError, setFieldError] = useState('');
  const [apiError, setApiError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const controller = useRef<AbortController | null>(null);
  const submitButton = useRef<HTMLButtonElement>(null);
  const loading = useRef<HTMLDivElement>(null);
  // Where focus goes once the next state renders: Cancel and Try again remove the pressed button
  const [focusTo, setFocusTo] = useState<'submit' | 'loading' | null>(null);
  const chars = [...text.trim()].length; // code points of trimmed text, as the server counts
  const overLimit = mode === 'text' && chars > MAX_CHARS;
  const ready = mode === 'text' ? Boolean(text.trim()) && !overLimit : Boolean(file);

  // Stop an in-flight request when the user leaves the page or switches input type
  useEffect(() => () => controller.current?.abort(), []);

  useEffect(() => {
    const target = focusTo === 'submit' && !busy ? submitButton.current
      : focusTo === 'loading' && busy ? loading.current : null;
    if (target) { target.focus(); setFocusTo(null); }
  }, [focusTo, busy]);

  // When a request ends, <Loading> (or the pressed button) goes away: move focus to the result,
  // the error, or the submit button so it isn't left on the page body
  const wasBusy = useRef(false);
  useEffect(() => {
    if (wasBusy.current && !busy) {
      const target = document.getElementById(result ? 'result-heading' : apiError ? `${id}-error-heading` : '')
        ?? submitButton.current;
      target?.focus();
    }
    wasBusy.current = busy;
  }, [busy, result, apiError, id]);

  function reset() {
    setResult(null); setApiError(null); setFieldError(''); setCancelled(false);
  }

  async function submit(event?: FormEvent, focusLoading = false) {
    event?.preventDefault();
    if (busy || !ready) return;
    reset();
    if (file && (!file.size || file.size > MAX_BYTES)) {
      setFieldError('Choose a file that is not empty and is at most 10 MiB.');
      return;
    }
    const abort = new AbortController();
    controller.current = abort;
    setBusy(true);
    if (focusLoading) setFocusTo('loading');
    try {
      const response = mode === 'text'
        ? await analyzeText(text.trim(), abort.signal, inspect)
        : await media[mode].send(file!, abort.signal, inspect);
      setResult(response);
    } catch (err) {
      if (abort.signal.aborted) return;
      const error = err instanceof ApiError ? err : new ApiError('server', 'The request failed. Try again.');
      // Problems with the input itself belong next to the field
      if (error.kind === 'rejected') setFieldError(error.message); else setApiError(error);
    } finally {
      if (controller.current === abort) controller.current = null;
      setBusy(false);
    }
  }

  function cancel() {
    controller.current?.abort();
    setCancelled(true);
    setFocusTo('submit');
  }

  const help = mode === 'text'
    ? `${chars} / ${MAX_CHARS} characters` + (overLimit ? ` (${chars - MAX_CHARS} over the limit)` : '')
    : `${media[mode].formats}, up to 10 MiB`;
  const hint = mode === 'text'
    ? (overLimit ? `Shorten the description to ${MAX_CHARS} characters or fewer to analyze it.` : 'Enter a description to analyze it.')
    : `Choose a ${mode} file to analyze it.`;
  const describedBy = `${id}-privacy ${id}-help` + (fieldError ? ` ${id}-error` : '');

  return (
    <>
      <ClinicalNotice text={NOTICE} />
      <form className="card form" onSubmit={submit} noValidate aria-busy={busy}>
        <div className="field">
          <label htmlFor={`${id}-input`}>
            {mode === 'text' ? 'Synthetic symptom description' : `Sample ${mode} file`}
          </label>
          <div id={`${id}-privacy`} className="privacy">
            <p><strong>What happens to your input:</strong> it is sent only to the configured API. Text is processed in
              memory; files are written to a temporary file and deleted as soon as processing ends. The API keeps no
              history, database or logs of what you submit, and this page forgets the result when you leave or reload it.
              Only your theme choice is saved in this browser.</p>
          </div>
          {mode === 'text' ? (
            <textarea id={`${id}-input`} rows={6} value={text} required disabled={busy}
              aria-describedby={describedBy} aria-invalid={fieldError || overLimit ? true : undefined}
              onChange={event => { setText(event.target.value); reset(); }} />
          ) : (
            <input id={`${id}-input`} type="file" accept={media[mode].accept} required disabled={busy}
              aria-describedby={describedBy} aria-invalid={fieldError ? true : undefined}
              onChange={event => { setFile(event.target.files?.[0] ?? null); reset(); }} />
          )}
          <p id={`${id}-help`} className={overLimit ? 'field__error' : 'field__help'}>{help}</p>
          {fieldError && <p id={`${id}-error`} className="field__error" role="alert">{fieldError}</p>}
        </div>
        <div className="field">
          <label htmlFor={id + '-method'}>Processing method</label>
          <select id={id + '-method'} disabled={busy} value={inspect ? 'inspect' : 'model'} onChange={e => {
            reset(); setInspect(e.target.value === 'inspect');
          }}>
            <option value="inspect">Inspect input · no model weights needed</option>
            <option value="model">Run experimental model</option>
          </select>
        </div>
        <div className="form__actions">
          <button type="submit" className="button" ref={submitButton} disabled={!ready || busy}
            aria-describedby={!ready && !busy ? `${id}-hint` : undefined}>
            {busy ? 'Processing sample…' : 'Analyze sample'}
          </button>
          {busy && <button type="button" className="button button--secondary" onClick={cancel}>Cancel</button>}
        </div>
        {!ready && !busy && <p id={`${id}-hint`} className="field__help">{hint}</p>}
      </form>
      <div className="results-region" aria-live={result?.urgent ? undefined : 'polite'}>
        {busy && <Loading ref={loading} label="Processing sample. Large models can take a while on first use." />}
        {cancelled && !busy && <StatusMessage title="Analysis cancelled"><p>Nothing was shown. You can analyze again.</p></StatusMessage>}
        {apiError && <ApiErrorMessage error={apiError} titleId={`${id}-error-heading`} onRetry={() => void submit(undefined, true)} />}
        {result && <AnalysisResult result={result} />}
      </div>
    </>
  );
}

export default function Analysis() {
  const [params] = useSearchParams();
  const mode = modes.find(value => value === params.get('type')) ?? 'image';
  const heading = usePageHeading('Sample analysis');
  return (
    <div className="container page page--narrow">
      <h1 tabIndex={-1} ref={heading}>Sample analysis</h1>
      <p className="lead">Use synthetic or de-identified samples only.</p>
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
