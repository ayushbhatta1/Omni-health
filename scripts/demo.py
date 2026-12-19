"""One-command offline research demo on bundled SYNTHETIC samples.

    python -m scripts.demo

Runs the real API in-process in inspection mode (no models, no network), prints
one deterministic JSON line per sample, keeps every temporary file in a private
directory that is removed afterwards, and redacts identifiers from any log line.
"""
import json
import logging
import os
import re
import secrets
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = Path(__file__).resolve().parent / "demo_samples"
BANNER = "Research demo on synthetic data. Not medical advice."

_IDENTIFIERS = re.compile(
    r"[\w.+-]+@[\w-]+(\.[\w-]+)+"          # email
    r"|\b[A-Z]{2,5}-?\d{4,}\b"             # MRN-style record numbers
    r"|\+?\d[\d ().-]{7,}\d")              # phone numbers


def redact(text: str) -> str:
    return _IDENTIFIERS.sub("[REDACTED]", text)


class RedactingFilter(logging.Filter):
    def filter(self, record):
        record.msg, record.args = redact(record.getMessage()), None
        return True


def samples():
    sys.path.insert(0, str(ROOT))
    from scripts.evaluate_intake import png, wav
    note = (SAMPLES / "SYNTHETIC_note.txt").read_text()
    video = (ROOT / "tests/fixtures/black-frame.mp4").read_bytes()
    return [
        ("text", "synthetic note", {"json": {"text": note}}),
        ("text", "synthetic red-flag note",
         {"json": {"text": "SYNTHETIC: a fictional person reports chest pain."}}),
        ("image", "generated 1x1 pixel", {"files": {"file": ("pixel.png", png(), "image/png")}}),
        ("audio", "generated silence", {"files": {"file": ("silence.wav", wav(), "audio/wav")}}),
        ("video", "one black frame", {"files": {"file": ("frame.mp4", video, "video/mp4")}}),
    ]


def run(out=sys.stdout) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.addFilter(RedactingFilter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    log = logging.getLogger("omni_health.demo")

    work = tempfile.mkdtemp(prefix="omni-demo-")
    saved = tempfile.tempdir, os.environ.get("TMPDIR")
    tempfile.tempdir = os.environ["TMPDIR"] = work
    os.environ["OMNI_ACCESS_TOKEN"] = secrets.token_urlsafe(32)  # process-local, never printed
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        from fastapi.testclient import TestClient

        from app.main import app
        auth = {"Authorization": "Bearer " + os.environ["OMNI_ACCESS_TOKEN"]}
        client = TestClient(app, headers=auth)
        print(BANNER, file=out)
        for mode, label, payload in samples():
            res = client.post("/analyze/" + mode, params={"inspect": "true"}, **payload)
            body = res.json()
            log.info("sample=%s http=%s", label, res.status_code)
            shown = "red-flag guard, no model" if body["urgent"] else body["mode"]
            print(json.dumps({"input": mode, "sample": label, "http": res.status_code,
                              "mode": shown,
                              "urgent": body["urgent"],
                              "findings": body["findings"],
                              "recommendations": body["recommendations"]}), file=out)
        print("Disclaimer: " + body["disclaimer"], file=out)
        print(BANNER, file=out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        tempfile.tempdir = saved[0]
        if saved[1] is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = saved[1]


if __name__ == "__main__":
    run()
