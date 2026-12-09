# Omni Health Lab

A local research prototype for exploring how text, images, audio and video pass through a multimodal processing API. The React workspace accepts synthetic or de-identified samples and displays a compact processing summary. The models have no established diagnostic accuracy. Use the project for engineering demonstrations and keep patient information out of it.

## Architecture

React, TypeScript, Vite and Chakra UI provide the sample intake and results screens. FastAPI validates the request, writes a temporary file for media and calls a Python orchestrator. Its adapters use Transformers, PyTorch, YOLO and MediaPipe. The temporary upload is removed after processing. The app has no accounts, database or persistent history.

## Local setup

Use Python 3.11 for the pinned ML dependencies and Node 22.12 or later for the frontend. Install the size-intensive ML packages and weights on a machine with enough storage. Each modality loads its dependencies and weights on first use. For a lightweight API startup, install `requirements-web.txt` in its own environment and run `python -m app.main`. The health and history routes work without model packages. CI and the full runtime share the same web dependency file.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_models.py
python -m app.main
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the UI at `http://localhost:5173`. The API defaults to `http://localhost:8000`. To change the API destination, set `VITE_API_URL` before starting Vite. Client-side environment values are public. Configure `ALLOWED_ORIGINS`, `MAX_UPLOAD_MB`, `HOST`, `PORT` and `RELOAD` in the backend process environment if needed.

## Try a sample

Choose an input type, enter fictional text or select a sample file, then click **Analyze sample**. The UI accepts files up to 10 MiB and text up to 5,000 characters. You can also call the JSON endpoint directly:

```bash
curl -X POST http://localhost:8000/analyze/text -H 'Content-Type: application/json' -d '{"text":"Fictional sample for a software test"}'
```

| Endpoint | Input or response |
| --- | --- |
| POST /analyze/text | JSON object with a text field |
| POST /analyze/image, /analyze/audio, /analyze/video | Multipart file named file. Returns a compact summary |
| POST /analyze | Multipart text, image, audio or video. Returns raw research output, potentially including embeddings and landmarks |
| GET /health | Process health |
| GET /history | Empty list. There is no record store |

## Verification

The API tests exercise validation, temporary file cleanup, private error handling and summary generation using a substitute orchestrator. They do not evaluate the models.

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q tests
cd frontend
npm ci
npx tsc -p tsconfig.app.json --noEmit
npm run build
```

The mobile browser smoke check covers all four input modes using a built frontend and stubbed API. From the frontend directory, install Python Playwright, run `python -m playwright install chromium`, then run `python qa/smoke.py`. Set `CHROMIUM_PATH` to use a locally installed Chromium executable.

## Clinical limitations

- Nothing this app returns is a diagnosis. Every assessment response carries a `disclaimer` field (one constant in `app/safety.py`) saying it is an informational screening aid and to see a clinician, and the UI shows it on every result.
- The models have no established clinical accuracy, sensitivity or specificity. No clinical validation has been done.
- Emergency guard: before any model runs, text input is checked against a keyword list of red-flag symptoms (chest pain, difficulty breathing, stroke signs such as face drooping or slurred speech, severe bleeding, unconsciousness, anaphylaxis, overdose, suicidal thoughts or self-harm). On a match the API returns `urgent: true` and an `urgent_message` telling the person to call their local emergency number (911 in the US), or to call or text 988 for suicidal thoughts, and no model output. This works even when the models are not installed. It is a simple keyword screen: it can miss phrasings and also fires on negated mentions such as "no chest pain". It does not check images, audio or video.

## Privacy

- Text is processed in memory. Uploaded files are checked against a per-modality type allow-list and size limit (`MAX_UPLOAD_MB`, default 10), written to a temporary file with a random name, and deleted in a `finally` block when processing ends, including on errors.
- The API has no database, accounts or history store. `/history` always returns an empty list.
- The API does not log request bodies, file contents, symptoms or results. Unhandled errors log only the exception type, method and path, and clients get a generic message. Uvicorn's access log records method, path and status code.
- Analysis responses are sent with `Cache-Control: no-store`. The frontend keeps the latest result only in page memory.
- Your input goes only to the API at `VITE_API_URL`. If that points at another machine, its operator's storage and logging policies apply.
- With the ML extras installed, Transformers and Ultralytics download model weights on first use unless they are already cached. No user input is sent with those downloads.

## Limitations

The text classifier has an untrained classification head and symptom extraction is incomplete. General image, pose and audio features do not establish clinical findings. The UI omits raw vectors and confidence percentages. The legacy combined endpoint returns research data and should run only in a trusted environment. Analysis responses request no HTTP caching. Hosts, proxies and clients can have their own storage and logging policies.

The development API is unauthenticated and loads large models. Keep it bound to loopback. A shared deployment would need authentication, quotas, media processing resource limits, independent dependency review and privacy review. A model-backed smoke test with synthetic inputs and reproducible weight versions is the next validation milestone.
