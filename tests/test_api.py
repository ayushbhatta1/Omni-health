"""API tests that run without the heavy ML models.

The real AIOrchestrator loads torch, YOLO and other models, so these tests swap
in a small fake before importing the app. Run with:  pytest tests/
"""
import os
import secrets
import sys
import types

import pytest

# Same choice as starlette.testclient: httpx2 when installed (ultralytics 8.4
# pulls it in), else httpx, so the auth class matches the client's package
try:
    import httpx2 as httpx
except ModuleNotFoundError:
    import httpx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class FakeOrchestrator:
    def __init__(self):
        self.calls = []

    def analyze_input(self, text=None, image_path=None, audio_path=None, video_path=None):
        path = image_path or audio_path or video_path
        self.calls.append({"text": text, "path": path,
                           "exists": bool(path and os.path.exists(path))})
        return {
            "text_analysis": {"summary": "fake"} if text else None,
            "differential_diagnosis": [],
            "confidence_scores": {"text": 0.4},
            "recommendations": ["See a doctor"],
        }


fake_module = types.ModuleType("app.ai_models.orchestrator")
fake_module.AIOrchestrator = FakeOrchestrator
sys.modules["app.ai_models.orchestrator"] = fake_module

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402


class ResearchTestAuth(httpx.Auth):
    def auth_flow(self, request):
        key = "OMNI_RAW_TOKEN" if request.url.path == "/analyze" else "OMNI_ACCESS_TOKEN"
        request.headers["Authorization"] = "Bearer " + os.environ[key]
        yield request


@pytest.fixture(autouse=True)
def research_tokens(monkeypatch):
    monkeypatch.setenv("OMNI_ACCESS_TOKEN", secrets.token_urlsafe(32))
    monkeypatch.setenv("OMNI_RAW_TOKEN", secrets.token_urlsafe(32))
    monkeypatch.setenv("OMNI_REQUESTS_PER_MINUTE", "1000")


client = TestClient(main.app)
client.auth = ResearchTestAuth()

# Just the signature; the fake orchestrator never decodes it
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 8
WAV = b"RIFF\x24\x00\x00\x00WAVEfmt "


def test_health():
    assert client.get("/health").json() == {"status": "healthy"}


def test_upload_filename_cannot_escape_temp_dir(tmp_path):
    target = os.path.join(ROOT, "app", "owned.png")
    files = {"file": ("../app/owned.png", PNG, "image/png")}
    res = client.post("/analyze/image", files=files)
    assert res.status_code == 200
    assert not os.path.exists(target)
    call = main.ai_orchestrator.calls[-1]
    assert call["exists"]
    assert os.path.dirname(call["path"]) != os.path.join(ROOT, "app")
    assert not os.path.exists(call["path"])  # cleaned up afterwards


def test_upload_too_large(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 10)
    res = client.post("/analyze/audio", files={"file": ("a.wav", b"x" * 11, "audio/wav")})
    assert res.status_code == 413


def test_empty_upload_rejected():
    res = client.post("/analyze/video", files={"file": ("v.mp4", b"", "video/mp4")})
    assert res.status_code == 400


def test_text_limits():
    assert client.post("/analyze/text", json={"text": "   "}).status_code == 400
    assert client.post("/analyze/text", json={"text": "x" * 6000}).status_code == 413
    res = client.post("/analyze/text", json={"text": "headache for two days"})
    assert res.status_code == 200
    body = res.json()
    assert body["recommendations"] == ["See a doctor"]
    assert body["confidence"] == pytest.approx(0.4)


def test_cors_does_not_allow_any_origin():
    res = client.options("/analyze/text", headers={
        "Origin": "https://evil.example",
        "Access-Control-Request-Method": "POST",
    })
    assert res.headers.get("access-control-allow-origin") != "https://evil.example"
    assert res.headers.get("access-control-allow-origin") != "*"


def test_empty_analysis_does_not_reassure():
    body = client.post("/analyze/text", json={"text": "mild headache"}).json()
    joined = " ".join(body["findings"] + body["recommendations"]).lower()
    assert "no significant findings" not in joined
    assert "routine health monitoring" not in joined
    assert body["recommendations"] == ["See a doctor"]  # fake orchestrator's own advice kept


def test_untrained_confidence_is_hidden():
    res = main._to_response({"text_analysis": {"symptoms": [], "confidence": [[0.51, 0.49]]},
                             "recommendations": []})
    assert not any("confidence" in f for f in res.findings)
    assert res.findings == [main.NO_ANALYSIS_FINDING]
    assert res.recommendations == [main.NO_ANALYSIS_RECOMMENDATION]


@pytest.mark.parametrize("path", ["/analyze/text", "/analyze"])
def test_model_errors_omit_private_details(path, monkeypatch):
    def fake_result(**kwargs):
        return {"text_analysis": {"error": "private sample detail"}}
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", fake_result)
    body = {"text": "sample"}
    payload = {"json": body} if path.endswith("text") else {"data": body}
    response = client.post(path, **payload)
    assert response.status_code == 422
    assert "private sample detail" not in response.text
    assert response.headers["cache-control"] == "no-store"


def test_success_prevents_caching():
    res = client.post("/analyze/text", json={"text": "sample"})
    assert res.headers["cache-control"] == "no-store"


def test_result_summary_keeps_feature_vectors_and_landmarks_out_of_ui():
    results = {
        "vision_analysis": {"features": [[123.456]], "detections": [[123.456]]},
        "audio_analysis": {"features": [[123.456]], "duration": 1.25},
        "video_analysis": {"face_data": [[123.456]], "frame_count": 3},
    }
    body = main._to_response(results)
    assert body.findings == [
        "Image features extracted.",
        "Recording duration: 1.2 seconds.",
        "Video frames processed: 3.",
    ]


# --- Input handling and privacy hardening ---

def test_oversized_upload_rejected_before_parsing(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 10)
    monkeypatch.setattr(main, "MULTIPART_OVERHEAD", 0)
    calls = len(main.ai_orchestrator.calls)
    res = client.post("/analyze/image", files={"file": ("a.png", b"x" * 500, "image/png")})
    assert res.status_code == 413
    assert "detail" in res.json()
    assert len(main.ai_orchestrator.calls) == calls


@pytest.mark.parametrize("path,name,ctype", [
    ("/analyze/image", "a.exe", "image/png"),          # bad extension
    ("/analyze/image", "a.png", "application/pdf"),    # bad declared type
    ("/analyze/audio", "a.mp4", "video/mp4"),          # wrong modality
    ("/analyze/video", "a.html", "text/html"),
])
def test_bad_upload_type_rejected(path, name, ctype):
    calls = len(main.ai_orchestrator.calls)
    res = client.post(path, files={"file": (name, b"data", ctype)})
    assert res.status_code == 415
    assert len(main.ai_orchestrator.calls) == calls


def test_combined_endpoint_checks_upload_type():
    res = client.post("/analyze", files={"image": ("a.svg", b"<svg/>", "image/svg+xml")})
    assert res.status_code == 415


def test_upload_temp_file_deleted_when_analysis_crashes(monkeypatch):
    seen = []

    def crash(**kwargs):
        seen.append(kwargs["audio_path"])
        raise RuntimeError("boom")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", crash)
    res = client.post("/analyze/audio", files={"file": ("a.wav", WAV, "audio/wav")})
    assert res.status_code == 500
    assert seen and not os.path.exists(seen[0])


def test_cors_allows_configured_origin_only():
    ok = client.options("/analyze/text", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    bad = client.post("/analyze/text", json={"text": "sample"}, headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in bad.headers


def test_cors_exposes_retry_after():
    res = client.post("/analyze/text", json={"text": "sample"}, headers={"Origin": "http://localhost:5173"})
    assert "retry-after" in res.headers.get("access-control-expose-headers", "").lower()


def test_500_has_no_stack_trace_or_private_details(monkeypatch, caplog):
    def crash(**kwargs):
        raise ValueError("secret symptom text at /home/user/private/path.py")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", crash)
    res = client.post("/analyze/text", json={"text": "secret symptom text"})
    assert res.status_code == 500
    assert res.json() == {"detail": "Internal server error"}
    for leak in ("Traceback", "secret", "/home/", "ValueError"):
        assert leak not in res.text
    assert "secret" not in caplog.text


def test_validation_error_does_not_echo_input():
    res = client.post("/analyze/text", json={"text": ["private symptom"]})
    assert res.status_code == 422
    assert "private symptom" not in res.text
    assert set(res.json()) == {"detail"}


def test_unknown_route_returns_json_error():
    res = client.get("/nope")
    assert res.status_code == 404
    assert res.json() == {"detail": "Not Found"}


def test_security_headers():
    res = client.get("/health")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in res.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in res.headers["content-security-policy"]


def test_model_missing_returns_503(monkeypatch):
    from app.ai_models.errors import ModelUnavailableError

    def missing(**kwargs):
        raise ModelUnavailableError("image")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", missing)
    res = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
    assert res.status_code == 503
    assert "image model is not installed" in res.json()["detail"]


def test_real_orchestrator_reports_missing_ml_packages(monkeypatch):
    """The real orchestrator must import without torch and raise ModelUnavailableError lazily."""
    import importlib.util

    from app.ai_models.errors import ModelUnavailableError

    for name in ("torch", "transformers", "cv2", "mediapipe", "ultralytics", "torchaudio"):
        monkeypatch.setitem(sys.modules, name, None)  # makes "import name" fail
    for name in ("text", "vision", "audio", "video"):
        monkeypatch.delitem(sys.modules, "app.ai_models." + name, raising=False)
    spec = importlib.util.spec_from_file_location(
        "app.ai_models._real_orchestrator",
        os.path.join(ROOT, "app", "ai_models", "orchestrator.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    orchestrator = module.AIOrchestrator()  # no model loaded at construction
    with pytest.raises(ModelUnavailableError) as excinfo:
        orchestrator.analyze_input(text="sample")
    assert excinfo.value.modality == "text"


# --- Clinical limitations and emergency guard ---

from app import safety  # noqa: E402


def test_every_assessment_carries_the_shared_disclaimer():
    body = client.post("/analyze/text", json={"text": "mild headache"}).json()
    assert body["disclaimer"] == safety.DISCLAIMER
    assert body["urgent"] is False
    image = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")}).json()
    assert image["disclaimer"] == safety.DISCLAIMER
    combined = client.post("/analyze", data={"text": "mild headache"}).json()
    assert combined["disclaimer"] == safety.DISCLAIMER and combined["urgent"] is False
    text = safety.DISCLAIMER.lower()
    assert "not a diagnosis" in text and "clinician" in text
    assert "medical advice" in text and "screening" not in text


@pytest.mark.parametrize("text", [
    "I have crushing chest pain and my left arm hurts",
    "difficulty breathing since this morning",
    "her face is drooping and she has slurred speech",
    "severe bleeding from a cut that won't stop",
    "he passed out and is unresponsive",
    "throat is closing after eating peanuts, maybe anaphylaxis",
])
def test_red_flags_return_emergency_message_before_models(text, monkeypatch):
    def must_not_run(**kwargs):
        raise AssertionError("model ran before the emergency guard")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", must_not_run)
    body = client.post("/analyze/text", json={"text": text}).json()
    assert body["urgent"] is True
    assert "911" in body["urgent_message"]
    assert body["findings"] == []
    assert body["disclaimer"] == safety.DISCLAIMER


@pytest.mark.parametrize("text", ["I keep thinking about suicide", "I want to hurt myself",
                                  "thinking about self-harm again"])
def test_crisis_language_points_to_988(text, monkeypatch):
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input",
                        lambda **kw: (_ for _ in ()).throw(AssertionError("model ran")))
    body = client.post("/analyze/text", json={"text": text}).json()
    assert body["urgent"] is True
    assert "988" in body["urgent_message"]


def test_emergency_guard_works_even_when_models_are_missing(monkeypatch):
    from app.ai_models.errors import ModelUnavailableError

    def missing(**kwargs):
        raise ModelUnavailableError("text")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", missing)
    res = client.post("/analyze/text", json={"text": "I can't breathe"})
    assert res.status_code == 200 and res.json()["urgent"] is True
    res = client.post("/analyze", data={"text": "chest pain"})
    assert res.status_code == 200 and res.json()["urgent"] is True


@pytest.mark.parametrize("text", ["mild seasonal sneezing", "a small bruise on my knee",
                                  "breathing exercises help me relax"])
def test_ordinary_text_is_not_flagged(text):
    assert safety.urgent_message(text) is None


def test_legacy_analyze_never_returns_raw_landmarks(monkeypatch):
    class Landmark:  # shaped like a MediaPipe NormalizedLandmark
        x, y, z, visibility = 0.25, 1.25, 2.25, 0.5

    def fake(**kwargs):
        return {"video_analysis": {"pose_data": [[Landmark()]], "face_data": [[Landmark()]],
                                   "frame_count": 1, "pose_detected_frames": 1},
                "differential_diagnosis": [], "recommendations": []}
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", fake)
    res = client.post("/analyze", data={"text": "mild headache"})
    assert res.status_code == 200
    assert res.json()["video_analysis"] == {"frame_count": 1, "pose_detected_frames": 1}


def test_truncated_audio_is_reported():
    body = main._to_response({"audio_analysis": {"duration": 60.0, "truncated": True}})
    assert "Only the first 60 seconds of the recording were analysed." in body.findings


def _chunks(total, size=4096):
    sent = 0
    while sent < total:
        yield b"x" * min(size, total - sent)
        sent += size


def test_chunked_upload_without_content_length_is_limited(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 1024)
    monkeypatch.setattr(main, "MULTIPART_OVERHEAD", 1024)
    calls = len(main.ai_orchestrator.calls)
    boundary = "b0undary"
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.png\"\r\n"
            "Content-Type: image/png\r\n\r\n").encode()

    def body():
        yield head
        yield from _chunks(50_000)
        yield f"\r\n--{boundary}--\r\n".encode()
    res = client.post("/analyze/image", content=body(),
                      headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    assert res.status_code == 413
    assert res.json()["detail"].startswith("Request is over")
    assert res.headers["cache-control"] == "no-store"
    assert len(main.ai_orchestrator.calls) == calls


def test_chunked_json_over_limit_is_refused(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 100)
    monkeypatch.setattr(main, "MULTIPART_OVERHEAD", 0)
    res = client.post("/analyze/text", content=(c for c in [b'{"text": "', b"a" * 500, b'"}']),
                      headers={"Content-Type": "application/json"})
    assert res.status_code == 413


def test_small_chunked_request_still_works():
    res = client.post("/analyze/text", content=(c for c in [b'{"text": ', b'"mild headache"}']),
                      headers={"Content-Type": "application/json"})
    assert res.status_code == 200


def test_inference_runs_off_the_event_loop_two_at_a_time(monkeypatch):
    import asyncio
    import threading
    import time

    release = threading.Event()
    lock = threading.Lock()
    state = {"running": 0, "peak": 0}

    def slow(**kwargs):
        with lock:
            state["running"] += 1
            state["peak"] = max(state["peak"], state["running"])
        release.wait(5)
        with lock:
            state["running"] -= 1
        return {"recommendations": []}
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", slow)

    async def scenario():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test",
                                     auth=ResearchTestAuth()) as ac:
            jobs = [asyncio.create_task(ac.post("/analyze/text", json={"text": "mild headache"}))
                    for _ in range(4)]
            for _ in range(200):
                if state["running"] == 2:
                    break
                await asyncio.sleep(0.01)
            started = time.monotonic()
            health = await ac.get("/health")
            health_time = time.monotonic() - started
            await asyncio.sleep(0.1)
            assert state["running"] == 2  # the other two wait for a slot
            release.set()
            return health, health_time, await asyncio.gather(*jobs)

    health, health_time, responses = asyncio.run(scenario())
    assert health.status_code == 200 and health_time < 1
    assert [r.status_code for r in responses] == [200] * 4
    assert state["peak"] == 2


def test_busy_server_returns_503_with_retry_after(monkeypatch):
    import asyncio
    import threading

    release = threading.Event()
    lock = threading.Lock()
    state = {"running": 0, "calls": 0}

    def slow(**kwargs):
        with lock:
            state["running"] += 1
            state["calls"] += 1
        release.wait(5)
        with lock:
            state["running"] -= 1
        return {"recommendations": []}
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", slow)
    monkeypatch.setattr(main, "_inference_slots", asyncio.Semaphore(2))

    async def scenario():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test",
                                     auth=ResearchTestAuth()) as ac:
            jobs = [asyncio.create_task(ac.post("/analyze/text", json={"text": "mild headache"}))
                    for _ in range(2 + main.MAX_WAITING)]
            for _ in range(200):
                if state["running"] == 2 and main._waiting == main.MAX_WAITING:
                    break
                await asyncio.sleep(0.01)
            busy = await ac.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
            release.set()
            return busy, await asyncio.gather(*jobs)

    busy, responses = asyncio.run(scenario())
    assert busy.status_code == 503
    assert busy.headers["retry-after"] == "5"
    assert busy.json() == {"detail": "The server is busy. Try again in a few seconds."}
    assert [r.status_code for r in responses] == [200] * (2 + main.MAX_WAITING)
    assert state["calls"] == 2 + main.MAX_WAITING
    assert main._waiting == 0


def test_undecodable_input_is_422_with_safe_message(monkeypatch):
    from app.ai_models.errors import InputDecodeError

    def bad_file(**kwargs):
        raise InputDecodeError("image") from ValueError("private /home/user/path detail")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", bad_file)
    res = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
    assert res.status_code == 422
    assert "image file could not be read" in res.json()["detail"]
    assert "private" not in res.text and "/home/" not in res.text


def test_unexpected_analyzer_failure_is_500_not_422(monkeypatch, caplog):
    def bug(**kwargs):
        raise KeyError("private detail")
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", bug)
    res = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
    assert res.status_code == 500
    assert res.json() == {"detail": "Internal server error"}
    assert "KeyError" in caplog.text and "private" not in caplog.text


def _real_orchestrator(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "app.ai_models._real_orchestrator2",
        os.path.join(ROOT, "app", "ai_models", "orchestrator.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.AIOrchestrator()


def test_real_orchestrator_propagates_errors_instead_of_hiding_them(monkeypatch):
    from app.ai_models.errors import InputDecodeError
    orchestrator = _real_orchestrator(monkeypatch)

    class Broken:
        def analyze_image(self, path):
            raise RuntimeError("bug")

    class Undecodable:
        def analyze_image(self, path):
            raise InputDecodeError("image")
    orchestrator.__dict__["vision_analyzer"] = Broken()
    with pytest.raises(RuntimeError):
        orchestrator.analyze_input(image_path="x.png")
    orchestrator.__dict__["vision_analyzer"] = Undecodable()
    with pytest.raises(InputDecodeError):
        orchestrator.analyze_input(image_path="x.png")


def test_model_load_failure_is_503_and_logged_once(monkeypatch, caplog):
    """Any load failure (e.g. incompatible weights) is a clean 503, not a 500 per request."""
    orchestrator = _real_orchestrator(monkeypatch)
    broken = types.ModuleType("app.ai_models.vision")

    class VisionAnalyzer:
        def __init__(self):
            raise RuntimeError("Weights only load failed: /secret/path")
    broken.VisionAnalyzer = VisionAnalyzer
    monkeypatch.setitem(sys.modules, "app.ai_models.vision", broken)
    monkeypatch.setattr(main, "ai_orchestrator", orchestrator)
    with caplog.at_level("ERROR", logger="omni_health"):
        for _ in range(2):
            res = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
            assert res.status_code == 503
            assert "image model is not installed" in res.json()["detail"]
    load_logs = [r for r in caplog.records if "Could not load" in r.getMessage()]
    assert len(load_logs) == 1
    assert "RuntimeError" in load_logs[0].getMessage()
    assert "/secret/path" not in caplog.text


SAMPLES = {
    "png": PNG,
    "jpg": b"\xff\xd8\xff\xe0\x00\x10JFIF\x00",
    "gif": b"GIF89a\x01\x00\x01\x00",
    "wav": WAV,
    "mp3": b"ID3\x04\x00\x00\x00\x00\x00\x00",
    "ogg": b"OggS\x00\x02" + b"\x00" * 10,
    "m4a": b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00",
    "mp4": b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00",
    "mov": b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00",
    "avi": b"RIFF\x24\x00\x00\x00AVI LIST",
    "webm": b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01",
}
GOOD = [
    ("/analyze/image", "a.png", "image/png", "png"),
    ("/analyze/image", "a.jpg", "image/jpeg", "jpg"),
    ("/analyze/image", "a.jpeg", "image/jpeg", "jpg"),
    ("/analyze/image", "a.gif", "image/gif", "gif"),
    ("/analyze/audio", "a.wav", "audio/wav", "wav"),
    ("/analyze/audio", "a.mp3", "audio/mpeg", "mp3"),
    ("/analyze/audio", "a.ogg", "audio/ogg", "ogg"),
    ("/analyze/audio", "a.m4a", "audio/mp4", "m4a"),
    ("/analyze/video", "a.mp4", "video/mp4", "mp4"),
    ("/analyze/video", "a.mov", "video/quicktime", "mov"),
    ("/analyze/video", "a.avi", "video/x-msvideo", "avi"),
    ("/analyze/video", "a.webm", "video/webm", "webm"),
]


@pytest.mark.parametrize("path,name,ctype,sample", GOOD)
def test_real_signatures_accepted(path, name, ctype, sample):
    res = client.post(path, files={"file": (name, SAMPLES[sample], ctype)})
    assert res.status_code == 200


@pytest.mark.parametrize("path,name,ctype,sample", [
    ("/analyze/image", "a.png", "image/png", "jpg"),        # JPEG bytes named PNG
    ("/analyze/image", "a.gif", "image/gif", "png"),
    ("/analyze/image", "a.png", "image/png", "webm"),
    ("/analyze/image", "a.jpg", "image/png", "jpg"),        # declared type disagrees with extension
    ("/analyze/audio", "a.wav", "audio/wav", "avi"),        # RIFF but AVI, not WAVE
    ("/analyze/audio", "a.mp3", "audio/mpeg", "png"),
    ("/analyze/audio", "a.ogg", "audio/ogg", "wav"),
    ("/analyze/audio", "a.m4a", "audio/mp4", "mp3"),
    ("/analyze/video", "a.mp4", "video/mp4", "webm"),
    ("/analyze/video", "a.avi", "video/x-msvideo", "wav"),
    ("/analyze/video", "a.webm", "video/webm", "mp4"),
    ("/analyze/video", "a.mov", "video/quicktime", "gif"),
])
def test_content_not_matching_type_is_415(path, name, ctype, sample):
    calls = len(main.ai_orchestrator.calls)
    res = client.post(path, files={"file": (name, SAMPLES[sample], ctype)})
    assert res.status_code == 415
    assert "doesn't match" in res.json()["detail"]
    assert len(main.ai_orchestrator.calls) == calls


def test_combined_endpoint_sniffs_content():
    res = client.post("/analyze", files={"image": ("a.png", b"<html>hi</html>", "image/png")})
    assert res.status_code == 415


def test_condition_names_never_reach_the_response(monkeypatch):
    results = {"text_analysis": {"summary": "fake"},
               "differential_diagnosis": [{"condition": "Migraine"}, "Flu"],
               "recommendations": []}
    body = main._to_response(results).model_dump()
    assert not any(f.startswith("Possible:") for f in body["findings"])
    assert "Migraine" not in str(body) and "Flu" not in str(body)
    assert "differential_diagnosis" not in body

    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", lambda **kw: results)
    res = client.post("/analyze", data={"text": "mild headache"})
    assert res.status_code == 200
    assert "differential_diagnosis" not in res.json()
    assert "Migraine" not in res.text


def test_research_tokens_are_required_and_scoped(monkeypatch):
    with TestClient(main.app) as anonymous:
        assert anonymous.get("/session").status_code == 401
        summary = {"Authorization": "Bearer " + os.environ["OMNI_ACCESS_TOKEN"]}
        assert anonymous.get("/session", headers=summary).json() == {"scope": "summary"}
        response = anonymous.post("/analyze", data={"text": "sample"}, headers=summary)
        assert response.status_code == 401
        monkeypatch.setenv("OMNI_RAW_TOKEN", os.environ["OMNI_ACCESS_TOKEN"])
        assert anonymous.post("/analyze", headers=summary).status_code == 503
        monkeypatch.setenv("OMNI_ACCESS_TOKEN", "API_ key")
        assert anonymous.get("/session").status_code == 503


def test_research_quota_stops_processing(monkeypatch):
    before = len(main.ai_orchestrator.calls)
    monkeypatch.setenv("OMNI_REQUESTS_PER_MINUTE", "0")
    response = client.post("/analyze/text", json={"text": "sample"})
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    assert len(main.ai_orchestrator.calls) == before


def test_inspection_preserves_red_flag_guard_and_skips_models():
    before = len(main.ai_orchestrator.calls)
    ordinary = client.post("/analyze/text?inspect=true", json={"text": "sample note"}).json()
    assert ordinary["findings"] == ["Text contains 11 characters and 2 words."]
    assert ordinary["confidence"] is None
    assert ordinary["mode"] == "inspection"
    urgent = client.post("/analyze/text?inspect=true", json={"text": "chest pain"}).json()
    assert urgent["urgent"]
    assert len(main.ai_orchestrator.calls) == before


def test_malformed_json_gets_plain_message():
    res = client.post("/analyze/text", content=b'{"text": ',
                      headers={"content-type": "application/json"})
    assert res.status_code == 422
    assert res.json() == {"detail": "Request body must be valid JSON."}


def test_missing_field_is_named():
    res = client.post("/analyze/text", json={})
    assert res.status_code == 422
    assert res.json() == {"detail": "Invalid request: check the text field."}


def test_default_cors_allows_npm_start_and_127_origins():
    for origin in ("http://localhost:3000", "http://127.0.0.1:3000", "http://127.0.0.1:5173"):
        assert origin in main.ALLOWED_ORIGINS


def test_combined_endpoint_text_too_long_is_413():
    calls = len(main.ai_orchestrator.calls)
    res = client.post("/analyze", data={"text": "x" * (main.MAX_TEXT_CHARS + 1)})
    assert res.status_code == 413
    assert len(main.ai_orchestrator.calls) == calls


@pytest.mark.parametrize("field,name,ctype,sample", [
    ("audio", "a.wav", "audio/wav", WAV),
    ("video", "v.webm", "video/webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 12),
])
def test_combined_endpoint_saves_and_cleans_audio_video(monkeypatch, field, name, ctype, sample):
    seen = {}

    def record(**kwargs):
        seen.update(kwargs)
        seen["exists"] = os.path.exists(kwargs[f"{field}_path"])
        return {"audio_analysis": None, "recommendations": []}
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", record)
    res = client.post("/analyze", files={field: (name, sample, ctype)})
    assert res.status_code == 200
    assert seen["exists"] and seen[f"{field}_path"].endswith(os.path.splitext(name)[1])
    assert not os.path.exists(seen[f"{field}_path"])


def test_jsonable_branches():
    class WithToList:
        def tolist(self):
            return [1, 2]
    assert main._jsonable({"a": WithToList(), "b": (x for x in (1, "s")), "c": object(),
                           "d": None, "face_data": [1]}) == {
        "a": [1, 2], "b": [1, "s"], "c": None, "d": None}


def test_failed_temp_write_leaves_no_file(monkeypatch, tmp_path, caplog):
    monkeypatch.setattr(main.tempfile, "tempdir", str(tmp_path))

    def disk_full(fd, mode):
        os.close(fd)
        raise OSError("No space left on device")
    monkeypatch.setattr(main.os, "fdopen", disk_full)
    res = client.post("/analyze/image", files={"file": ("a.png", PNG, "image/png")})
    assert res.status_code == 500
    assert res.json() == {"detail": "Internal server error"}
    assert list(tmp_path.iterdir()) == []


def test_logs_never_contain_uploaded_content_or_identifiers(monkeypatch, caplog):
    # Synthetic identifiers only
    note = "SYNTHETIC note for Test Person, MRN SYN-0000042, test.person@example.invalid"
    marker = b"SYNTHETIC-PIXEL-MARKER"
    caplog.set_level("DEBUG")
    assert client.post("/analyze/text", json={"text": note}).status_code == 200
    image = {"file": ("SYN-0000042.png", PNG + marker, "image/png")}
    assert client.post("/analyze/image", params={"inspect": "true"}, files=image).status_code == 200
    assert client.post("/analyze", data={"text": note}).status_code == 200

    def crash(**kwargs):
        raise RuntimeError(note)
    monkeypatch.setattr(main.ai_orchestrator, "analyze_input", crash)
    assert client.post("/analyze/text", json={"text": note}).status_code == 500
    assert "RuntimeError" in caplog.text  # the failure itself is still logged
    for leak in ("SYN-0000042", "Test Person", "example.invalid", marker.decode()):
        assert leak not in caplog.text


def test_ui_notice_matches_api_disclaimer():
    with open(os.path.join(ROOT, "frontend", "src", "pages", "Analysis.tsx")) as f:
        assert safety.DISCLAIMER in f.read()
    assert "medical" not in main.app.title.lower()
