import asyncio
import logging
import os
import tempfile

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from .access import ResearchAccess
from .ai_models.errors import InputDecodeError, ModelUnavailableError
from .ai_models.orchestrator import AIOrchestrator
from .safety import DISCLAIMER, urgent_message

# Never log request bodies, file contents, symptoms or results: only the method,
# path and exception type are logged.
logger = logging.getLogger("omni_health")

app = FastAPI(title="Omni Health Lab research API")


# CORS: only the listed frontend origins (comma-separated in ALLOWED_ORIGINS).
# Defaults: Vite dev (5173), Vite preview (4173) and `npm start` (3000).
# The API uses no cookies, so credentials stay off.
DEFAULT_ORIGINS = ",".join(f"http://{host}:{port}" for port in (5173, 4173, 3000)
                           for host in ("localhost", "127.0.0.1"))
ALLOWED_ORIGINS = [
    o.strip()
    for o in os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",")
    if o.strip() and o.strip() != "*"
]

# Upload limit in megabytes, overridable with MAX_UPLOAD_MB (the UI also uses 10 MiB)
MAX_UPLOAD_BYTES = int(float(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024)
MAX_TEXT_CHARS = 5000
# Room for multipart boundaries and form fields on top of the file itself
MULTIPART_OVERHEAD = 64 * 1024

# Accepted uploads per modality: both the extension and the declared type must match
ALLOWED_UPLOADS = {
    "image": ({".png", ".jpg", ".jpeg", ".gif"}, {"image/png", "image/jpeg", "image/gif"}),
    "audio": ({".mp3", ".wav", ".ogg", ".m4a"},
              {"audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/wave",
               "audio/vnd.wave",
               "audio/ogg", "audio/mp4", "audio/x-m4a", "audio/m4a"}),
    "video": ({".mp4", ".mov", ".avi", ".webm"},
              {"video/mp4", "video/quicktime", "video/x-msvideo", "video/avi", "video/msvideo",
               "video/webm"}),
}



def _is_mp3(b: bytes) -> bool:
    return b.startswith(b"ID3") or (len(b) > 1 and b[0] == 0xFF and b[1] & 0xE0 == 0xE0)


def _is_ftyp(b: bytes) -> bool:
    return b[4:8] == b"ftyp"


def _is_quicktime(b: bytes) -> bool:
    return b[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip", b"pnot")


# Per extension: what the first bytes must look like and which declared types
# go with it. The extension, the declared type and the content must all agree.
CONTENT_SIGNATURES = {
    ".png": (lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"), {"image/png"}),
    ".jpg": (lambda b: b.startswith(b"\xff\xd8\xff"), {"image/jpeg"}),
    ".jpeg": (lambda b: b.startswith(b"\xff\xd8\xff"), {"image/jpeg"}),
    ".gif": (lambda b: b[:6] in (b"GIF87a", b"GIF89a"), {"image/gif"}),
    ".wav": (lambda b: b[:4] == b"RIFF" and b[8:12] == b"WAVE",
             {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}),
    ".mp3": (_is_mp3, {"audio/mpeg", "audio/mp3"}),
    ".ogg": (lambda b: b.startswith(b"OggS"), {"audio/ogg"}),
    ".m4a": (_is_ftyp, {"audio/mp4", "audio/x-m4a", "audio/m4a"}),
    ".mp4": (_is_ftyp, {"video/mp4"}),
    ".mov": (_is_quicktime, {"video/quicktime"}),
    ".avi": (lambda b: b[:4] == b"RIFF" and b[8:12] == b"AVI ",
             {"video/x-msvideo", "video/avi", "video/msvideo"}),
    ".webm": (lambda b: b.startswith(b"\x1a\x45\xdf\xa3"), {"video/webm"}),
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-site",
}
# A JSON API needs no scripts, styles or frames. The interactive docs load
# Swagger UI from a CDN, so they get no CSP (keep the API on loopback).
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
DOCS_PATHS = ("/docs", "/redoc", "/openapi.json")

# Initialize AI Orchestrator
ai_orchestrator = AIOrchestrator()

# Models run in worker threads so the event loop (and /health) stays responsive;
# at most two inferences run at once to bound CPU and memory, and at most
# MAX_WAITING more wait for a slot. Beyond that, requests get a 503 at once
# instead of piling up (each waiting upload holds a temp file).
_inference_slots = asyncio.Semaphore(2)
MAX_WAITING = 4
_waiting = 0


async def _infer(**inputs) -> dict:
    global _waiting
    if _inference_slots.locked() and _waiting >= MAX_WAITING:
        raise HTTPException(status_code=503,
                            detail="The server is busy. Try again in a few seconds.",
                            headers={"Retry-After": "5"})
    # Only the event loop thread touches _waiting, and there is no await between check and increment
    _waiting += 1
    try:
        await _inference_slots.acquire()
    finally:
        _waiting -= 1
    try:
        return await run_in_threadpool(ai_orchestrator.analyze_input, **inputs)
    finally:
        _inference_slots.release()


NO_ANALYSIS_FINDING = "Automated analysis isn't available for this input yet."
NO_ANALYSIS_RECOMMENDATION = "Please talk to a healthcare professional about your symptoms."


class TextRequest(BaseModel):
    text: str


class AnalysisResponse(BaseModel):
    findings: list[str]
    recommendations: list[str]
    confidence: float | None
    mode: str = "model"
    uncertainty: str = "Clinical accuracy has not been evaluated."
    disclaimer: str = DISCLAIMER
    urgent: bool = False
    urgent_message: str | None = None


def _inspection(summary):
    return AnalysisResponse(findings=[summary], recommendations=[], confidence=None,
                            mode="inspection", uncertainty="No model ran for this inspection.")


def _urgent_response(message: str) -> AnalysisResponse:
    """Red-flag reply: returned instead of running any model."""
    return AnalysisResponse(findings=[], recommendations=[message], confidence=0.0,
                            urgent=True, urgent_message=message)


def _check_upload_type(upload: UploadFile, modality: str):
    """Refuse files whose extension or declared type isn't on the modality's allow-list."""
    extensions, content_types = ALLOWED_UPLOADS[modality]
    extension = os.path.splitext(os.path.basename(upload.filename or ""))[1].lower()
    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    if extension not in extensions or content_type not in content_types:
        allowed = ", ".join(sorted(e.lstrip(".").upper() for e in extensions))
        raise HTTPException(status_code=415, detail=f"Unsupported {modality} file. Use {allowed}.")


async def _read_upload(upload: UploadFile, modality: str) -> bytes:
    """Read an upload, refusing other types, empty files and files over MAX_UPLOAD_BYTES."""
    _check_upload_type(upload, modality)
    content = await upload.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413,
                            detail=f"File is over {MAX_UPLOAD_BYTES / 1048576:g} MiB")
    if not content:
        raise HTTPException(status_code=400, detail="File is empty")
    _check_content_matches_type(upload, content)
    return content


def _check_content_matches_type(upload: UploadFile, content: bytes):
    """Refuse files whose bytes aren't the format their extension and declared type claim."""
    extension = os.path.splitext(os.path.basename(upload.filename or ""))[1].lower()
    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    looks_right, content_types = CONTENT_SIGNATURES[extension]
    if content_type not in content_types or not looks_right(content[:16]):
        raise HTTPException(
            status_code=415,
            detail="The file's content doesn't match its type. Upload the original file.")


def _save_upload(upload: UploadFile, content: bytes) -> str:
    """Save an upload to a fresh temp file and return its path.

    The client's filename is never used as a path: a name like "../app/main.py"
    would otherwise write outside temp/, and two uploads with the same name
    would overwrite each other. Only the extension is kept, so the analysers
    can still tell the format.
    """
    suffix = os.path.splitext(os.path.basename(upload.filename or ""))[1].lower()[:10]
    fd, path = tempfile.mkstemp(prefix="upload_", suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
    except BaseException:
        # The caller never sees this path, so remove the partial file here (e.g. disk full)
        _cleanup(path)
        raise
    return path


def _cleanup(path: str | None):
    """Remove a temp file if it exists."""
    if path and os.path.exists(path):
        os.remove(path)


def _error(status: int, message: str) -> JSONResponse:
    """Every error has the same shape: {"detail": "<message safe to show>"}."""
    return JSONResponse(status_code=status, content={"detail": message})


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    response = _error(exc.status_code, detail)
    if exc.headers:  # e.g. Retry-After on a busy 503
        response.headers.update(exc.headers)
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default body echoes the submitted input, which may be symptoms.
    # A JSON decode error's loc ends in a byte offset, which means nothing to a user.
    errors = exc.errors()
    if any(e.get("type") == "json_invalid" for e in errors):
        return _error(422, "Request body must be valid JSON.")
    fields = sorted({".".join(str(p) for p in e.get("loc", ())[1:]) or "body" for e in errors})
    noun = "field" if len(fields) == 1 else "fields"
    return _error(422, f"Invalid request: check the {', '.join(fields)} {noun}.")


@app.exception_handler(InputDecodeError)
async def input_not_decodable(request: Request, exc: InputDecodeError):
    # Only decode/format failures are the client's fault; anything else is a 500
    return _error(422, f"The {exc.modality} file could not be read. Check that it is a valid, "
                       "uncorrupted file of a supported type.")


@app.exception_handler(ModelUnavailableError)
async def model_unavailable(request: Request, exc: ModelUnavailableError):
    return _error(503, f"The {exc.modality} model is not installed on this server. "
                       "Install the ML requirements and model weights to enable it.")


class BodySizeLimit:
    """Count POST body bytes as they stream in and refuse the request with 413
    once they pass the limit. Covers chunked uploads that send no Content-Length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        limit = MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    # FastAPI re-raises HTTPException from body parsing, so this
                    # reaches the JSON error handler below
                    raise HTTPException(
                        status_code=413,
                        detail=f"Request is over {MAX_UPLOAD_BYTES / 1048576:g} MiB")
            return message

        await self.app(scope, limited_receive, send)


# Added before the middleware below, so it runs inside it and its 413 gets the same headers
app.add_middleware(BodySizeLimit)
app.add_middleware(ResearchAccess)


@app.middleware("http")
async def private_analysis_responses(request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and length and length.isdigit() and \
            int(length) > MAX_UPLOAD_BYTES + MULTIPART_OVERHEAD:
        response = _error(413, f"Request is over {MAX_UPLOAD_BYTES / 1048576:g} MiB")
    else:
        try:
            response = await call_next(request)
        except Exception as exc:
            # Type only: exception messages can contain submitted text and local paths
            logger.error("Unhandled %s on %s %s",
                         type(exc).__name__, request.method, request.url.path)
            response = _error(500, "Internal server error")
    if request.url.path.startswith("/analyze") or request.url.path.rstrip("/") == "/session":
        response.headers["Cache-Control"] = "no-store"
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if not request.url.path.startswith(DOCS_PATHS):
        response.headers.setdefault("Content-Security-Policy", API_CSP)
    return response


# Added last so it wraps the middleware above and early 413/500 replies carry CORS headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
    # The frontend reads Retry-After to tell a busy server from a missing model
    expose_headers=["Retry-After"],
)


def _check_model_errors(results: dict):
    """Analyzer errors can include submitted text, filenames and local paths."""
    if "error" in results or any(
        isinstance(value, dict) and "error" in value for value in results.values()
    ):
        raise HTTPException(status_code=422, detail="The analyzer could not process this input.")


# Raw body and face landmarks are biometric data; the API never returns them
LANDMARK_KEYS = {"pose_data", "face_data", "gait_patterns", "facial_patterns"}
# Condition guesses are never returned to the client; this is not a diagnostic tool
DIAGNOSIS_KEYS = {"differential_diagnosis"}


def _jsonable(value):
    """Turn analyzer output into plain JSON types, dropping raw landmark keys.
    Sequences become lists; objects with no JSON form become None."""
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items() if k not in LANDMARK_KEYS}
    if isinstance(value, (str, bytes, int, float, bool)) or value is None:
        return value
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "__iter__"):
        return [_jsonable(v) for v in value]
    return None


def _to_response(results: dict) -> AnalysisResponse:
    """Return compact summaries for the UI and keep raw vectors in the research API."""
    _check_model_errors(results)
    findings = []
    for key in ("text_analysis", "vision_analysis", "audio_analysis", "video_analysis"):
        analysis = results.get(key)
        if isinstance(analysis, str) and analysis:
            findings.append(analysis)
        elif isinstance(analysis, dict):
            if isinstance(analysis.get("summary"), str) and analysis["summary"]:
                findings.append(analysis["summary"])
            if key == "vision_analysis" and analysis.get("features"):
                findings.append("Image features extracted.")
            if key == "audio_analysis" and isinstance(analysis.get("duration"), (int, float)):
                findings.append(f"Recording duration: {analysis['duration']:.1f} seconds.")
            if key == "audio_analysis" and analysis.get("truncated"):
                findings.append("Only the first 60 seconds of the recording were analysed.")
            if key == "video_analysis" and isinstance(analysis.get("frame_count"), int):
                findings.append(f"Video frames processed: {analysis['frame_count']}.")

    # differential_diagnosis is deliberately ignored (see DIAGNOSIS_KEYS)
    # The diagnosis and recommendation steps are still placeholders, so an empty
    # result means "nothing was analysed", not "you're fine". Saying "No
    # significant findings" here would falsely reassure someone with symptoms.
    if not findings:
        findings = [NO_ANALYSIS_FINDING]

    recommendations = results.get("recommendations", [])
    if not recommendations:
        recommendations = [NO_ANALYSIS_RECOMMENDATION]

    scores = results.get("confidence_scores", {})
    confidence = max(scores.values()) if scores else 0.0

    return AnalysisResponse(
        findings=findings,
        recommendations=recommendations,
        confidence=confidence,
    )


# --- Individual endpoints (match frontend api.ts) ---

@app.post("/analyze/image", response_model=AnalysisResponse)
async def analyze_image(file: UploadFile = File(...), inspect: bool = False):
    """Analyze a single image file."""
    content = await _read_upload(file, "image")
    if inspect:
        return _inspection(f"Recognized {file.content_type} signature, {len(content):,} bytes.")
    path = _save_upload(file, content)
    del content  # don't hold the upload in memory while waiting for a slot
    try:
        results = await _infer(image_path=path)
        return _to_response(results)
    finally:
        _cleanup(path)


@app.post("/analyze/audio", response_model=AnalysisResponse)
async def analyze_audio(file: UploadFile = File(...), inspect: bool = False):
    """Analyze a single audio file."""
    content = await _read_upload(file, "audio")
    if inspect:
        return _inspection(f"Recognized {file.content_type} signature, {len(content):,} bytes.")
    path = _save_upload(file, content)
    del content  # don't hold the upload in memory while waiting for a slot
    try:
        results = await _infer(audio_path=path)
        return _to_response(results)
    finally:
        _cleanup(path)


@app.post("/analyze/video", response_model=AnalysisResponse)
async def analyze_video(file: UploadFile = File(...), inspect: bool = False):
    """Analyze a single video file."""
    content = await _read_upload(file, "video")
    if inspect:
        return _inspection(f"Recognized {file.content_type} signature, {len(content):,} bytes.")
    path = _save_upload(file, content)
    del content  # don't hold the upload in memory while waiting for a slot
    try:
        results = await _infer(video_path=path)
        return _to_response(results)
    finally:
        _cleanup(path)


@app.post("/analyze/text", response_model=AnalysisResponse)
async def analyze_text(request: TextRequest, inspect: bool = False):
    """Process a synthetic or de-identified text sample."""
    text = request.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty")
    if len(text) > MAX_TEXT_CHARS:
        raise HTTPException(status_code=413, detail=f"Text is over {MAX_TEXT_CHARS} characters")
    message = urgent_message(text)
    if message:
        return _urgent_response(message)
    if inspect:
        return _inspection(f"Text contains {len(text)} characters and {len(text.split())} words.")
    results = await _infer(text=text)
    return _to_response(results)


# --- Combined multimodal endpoint (backward-compatible) ---

@app.post("/analyze")
async def analyze_input(
    text: str | None = Form(None),
    image: UploadFile | None = File(None),
    audio: UploadFile | None = File(None),
    video: UploadFile | None = File(None)
):
    """Process any combination of synthetic or de-identified research inputs."""
    image_path = None
    audio_path = None
    video_path = None

    try:
        if text and len(text) > MAX_TEXT_CHARS:
            raise HTTPException(status_code=413, detail=f"Text is over {MAX_TEXT_CHARS} characters")
        message = urgent_message(text)
        if message:
            return {"urgent": True, "urgent_message": message, "disclaimer": DISCLAIMER}
        if image:
            image_path = _save_upload(image, await _read_upload(image, "image"))
        if audio:
            audio_path = _save_upload(audio, await _read_upload(audio, "audio"))
        if video:
            video_path = _save_upload(video, await _read_upload(video, "video"))

        results = await _infer(
            text=text,
            image_path=image_path,
            audio_path=audio_path,
            video_path=video_path
        )
        _check_model_errors(results)
        results = {k: v for k, v in results.items() if k not in DIAGNOSIS_KEYS}
        return {**_jsonable(results), "urgent": False, "urgent_message": None,
                "disclaimer": DISCLAIMER}
    finally:
        _cleanup(image_path)
        _cleanup(audio_path)
        _cleanup(video_path)


@app.get("/session")
async def verify_session():
    return {"scope": "summary"}


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn

    # Local development defaults; set HOST=0.0.0.0 to expose it on your network
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "true").lower() == "true",
    )
