# Omni Health Lab

A local research prototype for exploring how text, images, audio and video pass through a multimodal processing API. The React workspace accepts synthetic or de-identified samples and displays a compact processing summary. The models have no established diagnostic accuracy and nothing it returns is a diagnosis. Use the project for engineering demonstrations and keep patient information out of it.

## Architecture

- **Frontend** (`frontend/`): React, TypeScript and Vite with plain CSS (no UI kit). Home and Analysis (four input modes) pages; Analysis is lazy-loaded. Colour tokens live in `src/styles/tokens.css`, with light and dark themes. `src/services/api.ts` is the only code that talks to the API.
- **API** (`app/main.py`): FastAPI. Validates input (size limits, per-modality upload allow-lists), runs the red-flag guard in `app/safety.py`, calls the orchestrator, and turns raw output into a compact summary with a `disclaimer`. It also sets CORS, security headers, `Cache-Control: no-store` on analysis routes, and one JSON error shape (`{"detail": "..."}`).
- **Models** (`app/ai_models/`): `AIOrchestrator` imports each analyzer on first use, so the API starts without torch. Text uses Bio_ClinicalBERT with an untrained classification head, images CLIP and YOLOv8n, audio wav2vec2, video MediaPipe and YOLOv8n. If a modality's packages or weights are missing, that endpoint returns 503 with a clear message. The diagnosis, confidence and recommendation steps are empty placeholders.

| Endpoint | Input or response |
| --- | --- |
| POST /analyze/text | JSON `{"text": "..."}`, up to 5,000 characters |
| POST /analyze/image, /analyze/audio, /analyze/video | Multipart file named `file`. Image: PNG, JPEG, GIF. Audio: MP3, WAV, OGG, M4A. Video: MP4, MOV, AVI, WebM. Returns a compact summary |
| POST /analyze | Multipart text, image, audio or video. Returns raw research output, potentially including embeddings and detection boxes (never raw body or face landmarks; video returns only counts) |
| GET /session | Authenticate a summary token. Returns the scope only |
| GET /health | Public process health |

Errors: 400 empty input, 413 too large, 415 unsupported file type or content that does not match it, 422 invalid request or input the analyzer could not process, 503 model not installed, 500 internal error (generic message only).

## Setup

### Backend (web only)

The API, the red-flag guard and the tests run without any ML packages. Python 3.12 or 3.13:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-web.txt
# Generate a summary token in your local shell and share it privately with the researcher.
export OMNI_ACCESS_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m app.main
```

The workspace asks for the summary token before accepting inputs. The default **Inspect input** method performs a text count or media signature/size check using the web dependencies only. Select **Run experimental model** to invoke a model. Missing packages or weights return 503. The existing text red-flag screen runs in both modes.

For direct requests, provide the token in the Authorization bearer header. Supplying a token in a URL could put it into access logs. The four summary routes support the optional query parameter `inspect=true`. The raw `POST /analyze` endpoint accepts a separate token configured in `OMNI_RAW_TOKEN`. Leave this variable unset to disable raw access. Each token needs at least 32 characters. The example placeholders and identical summary/raw keys fail closed.

### ML extras

`requirements.txt` adds Transformers, PyTorch, Ultralytics, MediaPipe, OpenCV and librosa. Use **Python 3.11 or 3.12** for this optional stack. Pillow 13 requires Python 3.11 or newer, and the pinned SciPy and MediaPipe releases limit the upper version. The web-only installation remains separate. They need several GB of disk.

```bash
python3.12 -m venv .venv-ml
source .venv-ml/bin/activate
pip install -r requirements.txt
python scripts/download_models.py
HF_HUB_OFFLINE=1 python -m app.main
```

`download_models.py` fills the default Hugging Face cache and puts `yolov8n.pt` in `models/` at the repository root, which is where the analyzers load them from (never the current directory). Without it, weights download on first use. After downloading, `HF_HUB_OFFLINE=1` keeps Transformers from going online. Model weights are gitignored; never commit them.

### Frontend

Node 20.19+ or 22.12+:

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173
```

`npm run build` then `npm run preview` serves the production build on http://localhost:4173.

### Environment variables

See `.env.example` and `frontend/.env.example`. The backend reads these from the process environment (it does not load `.env` files):

| Variable | Default | Purpose |
| --- | --- | --- |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173,http://localhost:3000,http://127.0.0.1:3000` | Comma-separated CORS origins (Vite dev, Vite preview, `npm start`). `*` is ignored |
| `OMNI_ACCESS_TOKEN` / `OMNI_RAW_TOKEN` | Unset | Independent bearer credentials for summaries and raw research output |
| `OMNI_REQUESTS_PER_MINUTE` | 24 | Rolling quota per scope and worker |
| `MAX_UPLOAD_MB` | `10` | Upload size limit |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Bind address for `python -m app.main` |
| `RELOAD` | `true` | Uvicorn auto-reload |
| `VITE_API_URL` (frontend) | `http://localhost:8000` | API base URL. Public in the bundle; never put secrets in it |
| `API_ORIGIN` (frontend `npm start`) | `VITE_API_URL` or `http://localhost:8000` | API origin allowed in the Express server's Content-Security-Policy `connect-src`; set it to match the `VITE_API_URL` the app was built with. A relative path such as `/api` means the same origin. Inline-script hashes are recomputed when `dist/index.html` changes, so a rebuild needs no restart |

## Synthetic demo

```bash
pip install -r requirements-web.txt
python -m scripts.demo
```

Runs the real API in-process in inspection mode on the bundled SYNTHETIC samples (`scripts/demo_samples/`, generated media and `tests/fixtures/black-frame.mp4`), with no models and no network. It prints "Research demo on synthetic data. Not medical advice.", one JSON line per sample (including the red-flag guard on a fictional note), and gives the same output on every run. Temporary files go to a private directory that is removed on exit, the access token is generated per run and never printed, and identifiers such as emails, record numbers and phone numbers are masked in log lines. `tests/test_demo.py` checks all of this.

## Tests and checks

```bash
pip install -r requirements-test.txt
python -m pytest -q tests
python scripts/evaluate_intake.py

cd frontend
npm run typecheck        # tsc for the app and the Vite config
npm run check:contrast   # WCAG AA contrast for every colour pair, both themes
npm run build
```

The API tests use a substitute orchestrator, so they need no ML packages. They cover validation, upload limits and types, temp-file cleanup, CORS, security headers, error bodies, the 503 path, the disclaimer and the red-flag guard. They do not evaluate the models. CI (`.github/workflows/tests.yml`) runs the same checks on Python 3.12 and Node 22.

The mobile browser smoke check covers all four input modes using a built frontend and stubbed API. From the frontend directory, install Python Playwright, run `python -m playwright install chromium`, then run `python qa/smoke.py`. Set `CHROMIUM_PATH` to use a locally installed Chromium executable.

## Clinical limitations

- Nothing this app returns is a diagnosis. Every assessment response carries a `disclaimer` field (one constant in `app/safety.py`) saying it is research prototype output, not a diagnosis or medical advice, and to see a clinician, and the UI shows it on every result.
- The models have no established clinical accuracy, sensitivity or specificity. No clinical validation has been done.
- Emergency guard: before any model runs, text input is checked against a keyword list of red-flag symptoms (chest pain, difficulty breathing, stroke signs such as face drooping or slurred speech, severe bleeding, coughing or vomiting blood, fainting or collapse, choking, sudden numbness, anaphylaxis, overdose, suicidal thoughts or self-harm). On a match the API returns `urgent: true` and an `urgent_message` telling the person to call their local emergency number (911 in the US), or to call or text 988 for suicidal thoughts, and no model output. This works even when the models are not installed. It is a simple keyword screen: it can miss phrasings. Text is normalised first (Unicode NFKC, curly apostrophes straightened, lowercase, whitespace collapsed; "cant"/"can not" match too). An emergency phrase directly after "no", "not", "denies" or "denied" ("no chest pain") is skipped; other negations still flag, and crisis language is never skipped. It does not check images, audio or video.

## Privacy

- Text is processed in memory. Uploaded files are checked against a per-modality type allow-list and size limit (`MAX_UPLOAD_MB`, default 10), written to a temporary file with a random name, and deleted in a `finally` block when processing ends, including on handled errors. Inspection skips this model file copy. Multipart parsing can spool to the OS temporary directory.
- The API has no database, accounts or history store.
- The API does not log request bodies, file contents, symptoms or results. Unhandled errors log only the exception type, method and path, and clients get a generic message. Uvicorn's access log records method, path and status code.
- Analysis responses are sent with `Cache-Control: no-store`. The frontend keeps the latest result only in page memory.
- Your input goes only to the API at `VITE_API_URL`. If that points at another machine, its operator's storage and logging policies apply.
- With the ML extras installed, Transformers and Ultralytics download model weights on first use unless they are already cached. No user input is sent with those downloads.

## Limitations

The text classifier has an untrained (randomly initialised) classification head, so its output is not a confidence: the API labels it `"model_status": "experimental, not a trained classifier"` and returns it as `experimental_scores`, and symptom extraction is incomplete. General image, pose and audio features do not establish clinical findings. The UI omits raw vectors and confidence percentages. The legacy combined endpoint returns research data and should run only in a trusted environment. Analysis responses request no HTTP caching. Hosts, proxies and clients can have their own storage and logging policies.

Upload checks require the file extension, the declared content type and the leading bytes (magic number) to agree, and images are opened with only the PNG, JPEG and GIF decoders. A file that starts right can still be malformed further in, so the media decoders still see untrusted bytes.

## Operating the research workspace

Use one API process behind a trusted TLS reverse proxy or on loopback. Never place a raw token in the browser or in a Vite build. Keys are operator-issued capabilities for a small trusted lab. Multiple workers have independent quotas; a multi-tenant deployment needs identity-bound tokens and shared admission accounting. Up to eight authenticated uploads enter parsing concurrently. The existing model pool admits two concurrent inferences and four queued jobs. The rolling quota returns 429 with Retry-After. Reserve enough temporary disk and restrict the service user's filesystem permissions.

There is no server history or deletion database. Locking the workspace or refreshing clears the browser token; leaving a form discards that form's result. Normal model requests remove application-owned temporary uploads on exit. For abnormal host termination, configure a dedicated OS temporary directory (TMPDIR) owned by the service user and clean it after stopping the service; use ephemeral storage or encrypted scratch as appropriate. Turn off request body/header capture at any proxy. Rotate tokens out of band and restart the API. Roll back by reverting the PR branch in a separate review; retain loopback isolation if reverting the access controls.

## Evaluation and model availability

| Adapter | Implemented signal | Evaluation limits |
| --- | --- | --- |
| Text | Bio_ClinicalBERT tokenization and an untrained classification head; independent keyword emergency screen | Generic text count works offline. Classifier outputs are experimental; no diagnostic calibration or labelled holdout |
| Image | CLIP features and YOLO detections from supported image decoders capped at 40 million pixels | Signature inspection works offline. Generic object detections do not establish disease |
| Audio | 16 kHz mono resampling and wav2vec2 embeddings; 60-second cap | Signature inspection works offline. No validated cough or breathing classifier |
| Video | MediaPipe and YOLO frame processing with dimension, duration and sample limits; summaries with counts | Container inspection works offline. No validated medical event detector |

`scripts/evaluate_intake.py` sends a generated pixel, silence, a one-frame synthetic black clip and a fictional note to the real authenticated app. All four returned HTTP 200 in inspection mode. No model weights or patient datasets were used. The clinical evaluation remains unperformed. The full-model CI job checks imports and adapter tests independently from the fast web job. Error handling, request isolation and explicit uncertainty can be verified without downloading models.

The root Node manifest serves only the historical welcome endpoint. Start the actual workspace from `frontend/` and the API from the repository root.

### Browser evidence

[Home before](docs/screenshots/home-before.png) · [Home after](docs/screenshots/home-after.png) · [Authenticated synthetic inspection](docs/screenshots/inspection.png)
