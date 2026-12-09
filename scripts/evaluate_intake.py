"""Exercise the real API offline with generated data, without downloading models."""
import io
import json
import os
import secrets
import struct
import sys
import wave
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def png():
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind+body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(4))) + chunk(b"IEND", b""))


def wav():
    out = io.BytesIO()
    with wave.open(out, "wb") as sound:
        sound.setparams((1, 2, 8000, 0, "NONE", ""))
        sound.writeframes(bytes(1600))
    return out.getvalue()


def main():
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["OMNI_ACCESS_TOKEN"] = secrets.token_urlsafe(32)
    from app.main import app

    client = TestClient(app, headers={"Authorization": "Bearer " + os.environ["OMNI_ACCESS_TOKEN"]})
    samples = {
        "image": {"files": {"file": ("pixel.png", png(), "image/png")}},
        "audio": {"files": {"file": ("silence.wav", wav(), "audio/wav")}},
        "video": {"files": {"file": ("frame.mp4", (ROOT / "tests/fixtures/black-frame.mp4")
                                     .read_bytes(), "video/mp4")}},
        "text": {"json": {"text": "A fictional note for a software demonstration."}},
    }
    for mode, payload in samples.items():
        path = "/analyze/" + mode
        checked = client.post(path, params={"inspect": "true"}, **payload)
        assert checked.status_code == 200 and checked.json()["mode"] == "inspection"
        # Enable model execution only when the operator has staged all required weights.
        print(json.dumps({"input": mode, "inspection_http": checked.status_code,
                          "uncertainty": checked.json()["uncertainty"]}))


if __name__ == "__main__":
    main()
