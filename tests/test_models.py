"""Analyzer behaviour with the ML packages replaced by small fakes."""
import importlib
import importlib.util
import os
import sys
import types

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _import_fresh(monkeypatch, name, fakes):
    for mod, obj in fakes.items():
        monkeypatch.setitem(sys.modules, mod, obj)
    if name == "video":  # any existing file stands in for the MediaPipe .task models
        import app.ai_models as pkg
        monkeypatch.setattr(pkg, "POSE_MODEL", pkg.Path(__file__))
        monkeypatch.setattr(pkg, "FACE_MODEL", pkg.Path(__file__))
    monkeypatch.delitem(sys.modules, "app.ai_models." + name, raising=False)
    return importlib.import_module("app.ai_models." + name)


class FakeLandmark:
    def __init__(self, x):
        self.x, self.y, self.z, self.visibility = x, x + 1, x + 2, 0.5


class FakeBoxes:
    data = types.SimpleNamespace(tolist=lambda: [[1.0, 2.0, 3.0, 4.0, 0.9, 0.0]])


class FakeYOLO:
    def __init__(self, path):
        self.path = path
        self.calls = []

    def __call__(self, source, **kwargs):
        self.calls.append(kwargs)
        return [types.SimpleNamespace(boxes=FakeBoxes(), masks=None)]


def _fake_video_modules(n_frames, fps, width=640, height=480):
    cv2 = types.ModuleType("cv2")
    cv2.CAP_PROP_FRAME_WIDTH = 3
    cv2.CAP_PROP_FRAME_HEIGHT = 4
    cv2.CAP_PROP_FPS = 5
    cv2.COLOR_BGR2RGB = 4

    class Capture:
        def __init__(self, path):
            self.read_count = 0
            cv2.last = self

        def isOpened(self):
            return True

        def get(self, prop):
            return {cv2.CAP_PROP_FPS: fps, cv2.CAP_PROP_FRAME_WIDTH: width,
                    cv2.CAP_PROP_FRAME_HEIGHT: height}[prop]

        def read(self):
            if self.read_count >= n_frames:
                return False, None
            self.read_count += 1
            return True, object()

        def release(self):
            pass

    cv2.VideoCapture = Capture
    cv2.cvtColor = lambda frame, code: frame

    landmarks = [FakeLandmark(0.1)]

    class Processor:
        created = []

        def __init__(self):
            self.closed = False
            Processor.created.append(self)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

        def close(self):
            self.closed = True

        @classmethod
        def create_from_options(cls, options):
            return cls()

        def detect_for_video(self, image, timestamp_ms):
            cv2.processed += 1
            return types.SimpleNamespace(pose_landmarks=[landmarks], face_landmarks=[landmarks])

    mp = types.ModuleType("mediapipe")
    options = lambda **kw: types.SimpleNamespace(**kw)  # noqa: E731
    mp.tasks = types.SimpleNamespace(
        BaseOptions=options,
        vision=types.SimpleNamespace(
            PoseLandmarker=Processor, PoseLandmarkerOptions=options,
            FaceLandmarker=Processor, FaceLandmarkerOptions=options,
            RunningMode=types.SimpleNamespace(VIDEO="VIDEO")))
    mp.Image = options
    mp.ImageFormat = types.SimpleNamespace(SRGB=1)
    ultralytics = types.ModuleType("ultralytics")
    ultralytics.YOLO = FakeYOLO
    cv2.Processor = Processor
    cv2.processed = 0
    return {"cv2": cv2, "mediapipe": mp, "ultralytics": ultralytics}


def test_video_samples_every_30th_frame_without_keeping_frames(monkeypatch):
    fakes = _fake_video_modules(n_frames=95, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    analyzer = video.VideoAnalyzer()
    result = analyzer.analyze_video("clip.mp4")
    assert result["frame_count"] == 95
    assert len(result["detections"]) == 4  # frames 0, 30, 60, 90
    assert len(analyzer.yolo_model.calls) == 4
    assert "frames" not in result


def test_video_stops_after_120_seconds(monkeypatch):
    fakes = _fake_video_modules(n_frames=10_000, fps=10.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    result = video.VideoAnalyzer().analyze_video("long.mp4")
    assert result["frame_count"] == 1200  # 120 s at 10 fps
    assert fakes["cv2"].last.read_count == 1200


def test_video_stops_after_300_sampled_frames(monkeypatch):
    fakes = _fake_video_modules(n_frames=100_000, fps=240.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    result = video.VideoAnalyzer().analyze_video("fast.mp4")
    assert len(result["detections"]) == 300
    assert result["frame_count"] == 300 * 30 - 29



@pytest.fixture
def audio_module():
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from app.ai_models import audio
    return audio


def _stereo(seconds, sr=44100):
    import numpy as np
    t = np.arange(int(seconds * sr)) / sr
    left = np.sin(2 * np.pi * 440 * t)
    return np.stack([left, -left * 0.5]).astype(np.float64), sr


@pytest.mark.parametrize("block_torchaudio", [False, True])
def test_audio_preprocess_mono_16k(audio_module, monkeypatch, block_torchaudio):
    import numpy as np
    if block_torchaudio:  # falls back to scipy.signal.resample_poly
        monkeypatch.setitem(sys.modules, "torchaudio", None)
        monkeypatch.setitem(sys.modules, "torchaudio.functional", None)
    stereo, sr = _stereo(2.0)
    audio, truncated = audio_module.preprocess_audio(stereo, sr)
    assert audio.ndim == 1 and audio.dtype == np.float32
    assert audio.shape[0] == 32000
    assert not truncated
    # mean of the two channels: amplitude 0.25 of a 440 Hz sine
    assert np.abs(audio[1000:-1000]).max() == pytest.approx(0.25, abs=0.02)


def test_audio_preprocess_truncates_at_60_seconds(audio_module):
    stereo, sr = _stereo(61.0)
    audio, truncated = audio_module.preprocess_audio(stereo, sr)
    assert truncated
    assert audio.shape[0] == 60 * 16000



def test_video_that_cannot_be_opened_raises_decode_error(monkeypatch):
    from app.ai_models.errors import InputDecodeError
    fakes = _fake_video_modules(n_frames=10, fps=30.0)
    fakes["cv2"].VideoCapture.isOpened = lambda self: False
    video = _import_fresh(monkeypatch, "video", fakes)
    with pytest.raises(InputDecodeError):
        video.VideoAnalyzer().analyze_video("broken.mp4")


def test_video_with_no_frames_raises_decode_error(monkeypatch):
    from app.ai_models.errors import InputDecodeError
    video = _import_fresh(monkeypatch, "video", _fake_video_modules(n_frames=0, fps=30.0))
    with pytest.raises(InputDecodeError):
        video.VideoAnalyzer().analyze_video("empty.mp4")


def test_video_model_bug_is_not_a_decode_error(monkeypatch):
    from app.ai_models.errors import InputDecodeError
    fakes = _fake_video_modules(n_frames=10, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    analyzer = video.VideoAnalyzer()
    analyzer.yolo_model = lambda frame, **kw: (_ for _ in ()).throw(RuntimeError("bug"))
    with pytest.raises(RuntimeError) as excinfo:
        analyzer.analyze_video("clip.mp4")
    assert not isinstance(excinfo.value, InputDecodeError)


def test_audio_garbage_raises_decode_error(audio_module, tmp_path):
    pytest.importorskip("librosa")
    from app.ai_models.errors import InputDecodeError
    path = tmp_path / "noise.wav"
    path.write_bytes(b"RIFF" + os.urandom(64))
    with pytest.raises(InputDecodeError):
        audio_module.decode_audio(str(path))


def _fake_vision_modules():
    transformers = types.ModuleType("transformers")
    loaded = {}

    class Loader:
        @classmethod
        def from_pretrained(cls, name, **kwargs):
            loaded[(cls.__name__, name)] = kwargs
            return cls()
    transformers.CLIPModel = type("CLIPModel", (Loader,), {})
    transformers.CLIPProcessor = type("CLIPProcessor", (Loader,), {})
    ultralytics = types.ModuleType("ultralytics")
    ultralytics.YOLO = FakeYOLO
    fakes = {"transformers": transformers, "ultralytics": ultralytics}
    for name in ("torch", "torchvision"):
        fakes.setdefault(name, sys.modules.get(name) or types.ModuleType(name))
    fakes["numpy"] = sys.modules.get("numpy") or types.ModuleType("numpy")
    return fakes, loaded


def test_image_garbage_raises_decode_error(monkeypatch, tmp_path):
    pytest.importorskip("PIL")
    from app.ai_models.errors import InputDecodeError
    fakes, _ = _fake_vision_modules()
    vision = _import_fresh(monkeypatch, "vision", fakes)
    path = tmp_path / "x.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 10)
    with pytest.raises(InputDecodeError):
        vision.VisionAnalyzer().analyze_image(str(path))


def test_yolo_weights_load_from_models_dir_not_cwd(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    video = _import_fresh(monkeypatch, "video", _fake_video_modules(n_frames=1, fps=30.0))
    path = video.VideoAnalyzer().yolo_model.path
    assert os.path.isabs(path)
    assert path == os.path.join(ROOT, "models", "yolov8n.pt")
    if importlib.util.find_spec("PIL"):
        fakes, _ = _fake_vision_modules()
        vision = _import_fresh(monkeypatch, "vision", fakes)
        assert vision.VisionAnalyzer().yolo_model.path == path


def test_yolo_runs_quietly(monkeypatch, tmp_path):
    video = _import_fresh(monkeypatch, "video", _fake_video_modules(n_frames=31, fps=30.0))
    analyzer = video.VideoAnalyzer()
    analyzer.analyze_video("clip.mp4")
    assert analyzer.yolo_model.calls == [{"verbose": False}] * 2
    pil = pytest.importorskip("PIL.Image")
    fakes, _ = _fake_vision_modules()
    vision = _import_fresh(monkeypatch, "vision", fakes)
    analyzer = vision.VisionAnalyzer()
    analyzer.clip_processor = lambda **kw: {}
    features = types.SimpleNamespace(tolist=lambda: [[0.0]])
    tensor = types.SimpleNamespace(
        detach=lambda: types.SimpleNamespace(numpy=lambda: features))
    analyzer.clip_model = types.SimpleNamespace(get_image_features=lambda **kw: tensor)
    path = tmp_path / "a.png"
    pil.new("RGB", (4, 4)).save(path)
    analyzer.analyze_image(str(path))
    assert analyzer.yolo_model.calls == [{"verbose": False}]


def test_vision_only_opens_advertised_formats(monkeypatch, tmp_path):
    pil = pytest.importorskip("PIL.Image")
    from app.ai_models.errors import InputDecodeError
    fakes, _ = _fake_vision_modules()
    vision = _import_fresh(monkeypatch, "vision", fakes)
    path = tmp_path / "a.png"
    pil.new("RGB", (4, 4)).save(path, format="BMP")  # a real image, but not an accepted format
    with pytest.raises(InputDecodeError):
        vision.VisionAnalyzer().analyze_image(str(path))


def test_mediapipe_graphs_are_per_call_and_closed(monkeypatch):
    fakes = _fake_video_modules(n_frames=5, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    analyzer = video.VideoAnalyzer()
    created = fakes["cv2"].Processor.created
    assert created == []  # nothing shared is built at construction
    analyzer.analyze_video("a.mp4")
    analyzer.analyze_video("b.mp4")
    assert len(created) == 4  # a pose and a face landmarker per call
    assert all(p.closed for p in created)


def test_concurrent_first_calls_load_each_model_once(monkeypatch):
    import importlib.util
    import threading
    import time
    spec = importlib.util.spec_from_file_location(
        "app.ai_models._orchestrator_lock_test",
        os.path.join(ROOT, "app", "ai_models", "orchestrator.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    loads = []

    def slow_load(modality, mod, cls):
        loads.append(modality)
        time.sleep(0.05)  # wide window for a second thread to race in
        return object()
    monkeypatch.setattr(module, "_load", slow_load)
    orchestrator = module.AIOrchestrator()
    start = threading.Barrier(8)
    seen = []

    def first_call():
        start.wait()
        seen.append(orchestrator.vision_analyzer)
    threads = [threading.Thread(target=first_call) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert loads == ["image"]
    assert len(seen) == 8 and all(a is seen[0] for a in seen)


def _png_header(width, height):
    """A tiny PNG whose IHDR declares width x height pixels (no real pixel data)."""
    import struct
    import zlib

    def chunk(kind, data):
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(b"\x00" * 16)) + chunk(b"IEND", b""))


@pytest.mark.parametrize("size", [
    (7000, 7000),      # 49 Mpx: over the limit, PIL only warns
    (100_000, 100_000),  # far over: PIL raises DecompressionBombError
])
def test_decompression_bomb_is_422_decode_error(monkeypatch, tmp_path, size):
    pytest.importorskip("PIL")
    from app.ai_models.errors import InputDecodeError
    fakes, _ = _fake_vision_modules()
    vision = _import_fresh(monkeypatch, "vision", fakes)
    path = tmp_path / "bomb.png"
    path.write_bytes(_png_header(*size))
    assert path.stat().st_size < 200
    with pytest.raises(InputDecodeError):
        vision.VisionAnalyzer().analyze_image(str(path))


def test_image_size_checked_before_load_even_without_pil_limit(monkeypatch, tmp_path):
    pil = pytest.importorskip("PIL.Image")
    from app.ai_models.errors import InputDecodeError
    fakes, _ = _fake_vision_modules()
    vision = _import_fresh(monkeypatch, "vision", fakes)
    monkeypatch.setattr(pil, "MAX_IMAGE_PIXELS", None)  # something else reset PIL's limit
    loaded = []
    monkeypatch.setattr(pil.Image, "load", lambda self: loaded.append(self))
    path = tmp_path / "big.png"
    path.write_bytes(_png_header(7000, 7000))
    with pytest.raises(InputDecodeError):
        vision.open_image(str(path))
    assert loaded == []


def _write_wav(path, channels, rate, seconds=0.1):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * channels * int(rate * seconds))


@pytest.mark.parametrize("block_soundfile", [False, True])
@pytest.mark.parametrize("channels,rate", [(3, 16000), (6, 44100), (1, 96000), (2, 192000)])
def test_audio_header_limits_refused_before_decoding(audio_module, monkeypatch, tmp_path,
                                                     channels, rate, block_soundfile):
    pytest.importorskip("librosa")
    if block_soundfile:  # falls back to audioread
        monkeypatch.setitem(sys.modules, "soundfile", None)
    import librosa

    from app.ai_models.errors import InputDecodeError
    monkeypatch.setattr(librosa, "load", lambda *a, **k: pytest.fail("decoded despite header"))
    path = tmp_path / "big.wav"
    _write_wav(path, channels, rate)
    with pytest.raises(InputDecodeError):
        audio_module.decode_audio(str(path))


@pytest.mark.parametrize("block_soundfile", [False, True])
@pytest.mark.parametrize("channels,rate", [(1, 8000), (2, 44100), (2, 48000)])
def test_audio_within_header_limits_decodes(audio_module, monkeypatch, tmp_path,
                                            channels, rate, block_soundfile):
    pytest.importorskip("librosa")
    if block_soundfile:
        monkeypatch.setitem(sys.modules, "soundfile", None)
    path = tmp_path / "ok.wav"
    _write_wav(path, channels, rate)
    audio_module.check_audio_header(str(path))
    if not block_soundfile:  # librosa itself needs soundfile for WAV
        waveform, sample_rate = audio_module.decode_audio(str(path))
        assert sample_rate == rate


def test_video_runs_pose_and_face_only_on_sampled_frames_and_keeps_no_landmarks(monkeypatch):
    fakes = _fake_video_modules(n_frames=95, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    result = video.VideoAnalyzer().analyze_video("clip.mp4")
    assert fakes["cv2"].processed == 8  # pose + face on frames 0, 30, 60, 90
    assert "pose_data" not in result and "face_data" not in result
    assert result["sampled_frames"] == 4
    assert result["pose_detected_frames"] == 4
    assert result["face_detected_frames"] == 4


@pytest.mark.parametrize("fps", [float("nan"), float("inf"), 0.0, -5.0, 241.0, 1e9, None])
def test_video_bad_fps_assumes_30_and_still_caps_frames(monkeypatch, fps):
    fakes = _fake_video_modules(n_frames=100_000, fps=fps)
    video = _import_fresh(monkeypatch, "video", fakes)
    result = video.VideoAnalyzer().analyze_video("odd.mp4")
    assert result["frame_count"] == 120 * 30
    assert fakes["cv2"].last.read_count == 120 * 30


@pytest.mark.parametrize("width,height", [(3840, 2160), (1921, 1080), (1920, 1081), (4000, 100)])
def test_video_larger_than_1080p_is_refused(monkeypatch, width, height):
    from app.ai_models.errors import InputDecodeError
    fakes = _fake_video_modules(n_frames=10, fps=30.0, width=width, height=height)
    video = _import_fresh(monkeypatch, "video", fakes)
    with pytest.raises(InputDecodeError):
        video.VideoAnalyzer().analyze_video("big.mp4")
    assert fakes["cv2"].last.read_count == 0


@pytest.mark.parametrize("width,height", [(1920, 1080), (1080, 1920), (1280, 720)])
def test_video_up_to_1080p_is_accepted(monkeypatch, width, height):
    fakes = _fake_video_modules(n_frames=10, fps=30.0, width=width, height=height)
    video = _import_fresh(monkeypatch, "video", fakes)
    assert video.VideoAnalyzer().analyze_video("ok.mp4")["frame_count"] == 10


def test_video_frame_larger_than_header_claims_is_refused(monkeypatch):
    from app.ai_models.errors import InputDecodeError
    fakes = _fake_video_modules(n_frames=10, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    frame_4k = types.SimpleNamespace(shape=(2160, 3840, 3))
    fakes["cv2"].VideoCapture.read = lambda self: (True, frame_4k)
    with pytest.raises(InputDecodeError):
        video.VideoAnalyzer().analyze_video("liar.mp4")


def test_text_inference_runs_without_grad_and_is_not_called_confidence(monkeypatch):
    torch = pytest.importorskip("torch")
    transformers = types.ModuleType("transformers")
    grad_enabled = []

    class Tokenizer:
        def __call__(self, text, **kwargs):
            return {"input_ids": torch.tensor([[1, 2]])}

    class Model:
        def __call__(self, **inputs):
            grad_enabled.append(torch.is_grad_enabled())
            logits = torch.tensor([[0.2, 0.1]], requires_grad=True) * 2
            return types.SimpleNamespace(logits=logits)
    transformers.AutoTokenizer = types.SimpleNamespace(from_pretrained=lambda name: Tokenizer())
    transformers.AutoModelForSequenceClassification = types.SimpleNamespace(
        from_pretrained=lambda name: Model())
    text = _import_fresh(monkeypatch, "text", {"transformers": transformers})
    result = text.TextAnalyzer().analyze_symptoms("mild headache")
    assert grad_enabled == [False]
    assert "confidence" not in result
    assert result["model_status"] == "experimental, not a trained classifier"
    assert len(result["experimental_scores"][0]) == 2


def _real_orchestrator_module():
    # test_api.py swaps a fake into sys.modules, so load the real file directly
    spec = importlib.util.spec_from_file_location(
        "app.ai_models._orchestrator_dispatch_test",
        os.path.join(ROOT, "app", "ai_models", "orchestrator.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _RecordingAnalyzer:
    def __init__(self, method, calls):
        setattr(self, method, lambda arg: calls.append((method, arg)) or {"from": method})


def test_orchestrator_routes_each_modality_to_its_analyzer(monkeypatch):
    module = _real_orchestrator_module()
    calls, loaded = [], []
    methods = {"text": "analyze_symptoms", "image": "analyze_image",
               "audio": "analyze_audio", "video": "analyze_video"}

    def fake_load(modality, mod, cls):
        loaded.append(modality)
        return _RecordingAnalyzer(methods[modality], calls)
    monkeypatch.setattr(module, "_load", fake_load)
    orchestrator = module.AIOrchestrator()

    assert orchestrator.analyze_input(audio_path="a.wav")["audio_analysis"] == {
        "from": "analyze_audio"}
    assert loaded == ["audio"]  # other modalities are not loaded
    results = orchestrator.analyze_input(text="t", image_path="i.png", audio_path="a.wav",
                                         video_path="v.mp4")
    assert results["text_analysis"] == {"from": "analyze_symptoms"}
    assert results["vision_analysis"] == {"from": "analyze_image"}
    assert results["video_analysis"] == {"from": "analyze_video"}
    assert calls[1:] == [("analyze_symptoms", "t"), ("analyze_image", "i.png"),
                         ("analyze_audio", "a.wav"), ("analyze_video", "v.mp4")]
    assert sorted(loaded) == ["audio", "image", "text", "video"]
    assert results["differential_diagnosis"] == [] and results["recommendations"] == []
    assert orchestrator.analyze_input()["text_analysis"] is None


@pytest.mark.parametrize("kwargs,modality", [
    ({"text": "t"}, "text"), ({"image_path": "i.png"}, "image"),
    ({"audio_path": "a.wav"}, "audio"), ({"video_path": "v.mp4"}, "video")])
def test_orchestrator_propagates_analyzer_errors(monkeypatch, kwargs, modality):
    from app.ai_models.errors import InputDecodeError, ModelUnavailableError
    module = _real_orchestrator_module()

    def unavailable(mod_name, mod, cls):
        raise ModelUnavailableError(mod_name)
    monkeypatch.setattr(module, "_load", unavailable)
    with pytest.raises(ModelUnavailableError) as excinfo:
        module.AIOrchestrator().analyze_input(**kwargs)
    assert excinfo.value.modality == modality

    for exc in (InputDecodeError(modality), RuntimeError("bug")):
        class Failing:
            def __getattr__(self, name, exc=exc):
                def fail(arg):
                    raise exc
                return fail
        monkeypatch.setattr(module, "_load", lambda *a: Failing())
        with pytest.raises(type(exc)):
            module.AIOrchestrator().analyze_input(**kwargs)


def test_load_failure_becomes_model_unavailable(monkeypatch):
    from app.ai_models.errors import ModelUnavailableError
    module = _real_orchestrator_module()
    with pytest.raises(ModelUnavailableError):
        module._load("text", ".does_not_exist", "Nothing")


def test_video_without_mediapipe_models_names_the_download_script(monkeypatch, tmp_path):
    fakes = _fake_video_modules(n_frames=1, fps=30.0)
    video = _import_fresh(monkeypatch, "video", fakes)
    monkeypatch.setattr(video, "POSE_MODEL", tmp_path / "pose_landmarker_full.task")
    with pytest.raises(FileNotFoundError, match="download_models.py"):
        video.VideoAnalyzer()


def test_real_mediapipe_landmarkers_run_on_a_blank_frame(monkeypatch):
    """Uses the installed MediaPipe and the downloaded .task models; skipped without them."""
    pytest.importorskip("mediapipe")
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from app.ai_models import FACE_MODEL, POSE_MODEL
    if not (POSE_MODEL.is_file() and FACE_MODEL.is_file()):
        pytest.skip("MediaPipe models not downloaded (scripts/download_models.py)")
    ultralytics = types.ModuleType("ultralytics")
    ultralytics.YOLO = FakeYOLO
    video = _import_fresh(monkeypatch, "video", {"ultralytics": ultralytics})
    monkeypatch.setattr(video, "POSE_MODEL", POSE_MODEL)
    monkeypatch.setattr(video, "FACE_MODEL", FACE_MODEL)
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    with video._pose() as pose, video._face() as face:
        image = video._mp_image(frame)
        assert pose.detect_for_video(image, 0).pose_landmarks == []
        assert face.detect_for_video(image, 0).face_landmarks == []
