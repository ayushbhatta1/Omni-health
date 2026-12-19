"""The offline demo is deterministic, leaves no files behind and never prints identifiers."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _run(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("OMNI_")}
    env["TMPDIR"] = str(tmp_path)
    return subprocess.run([sys.executable, "-m", "scripts.demo"], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=120, check=True)


def test_demo_is_deterministic_and_cleans_up(tmp_path):
    before = sorted(os.listdir(ROOT))
    first, second = _run(tmp_path), _run(tmp_path)
    assert first.stdout == second.stdout
    lines = first.stdout.splitlines()
    assert lines[0] == lines[-1] == "Research demo on synthetic data. Not medical advice."
    assert first.stdout.count('"http": 200') == 5 and '"urgent": true' in first.stdout
    assert list(tmp_path.iterdir()) == []
    assert sorted(os.listdir(ROOT)) == before
    for leak in ("SYN-0000042", "Demo Person", "example.invalid", "Bearer"):
        assert leak not in first.stdout + first.stderr


def test_redact_masks_identifiers():
    sys.path.insert(0, ROOT)
    import logging

    from scripts.demo import RedactingFilter, redact
    record = logging.LogRecord("x", logging.INFO, "", 0, "id %s", ("SYN-0000042",), None)
    RedactingFilter().filter(record)
    assert record.getMessage() == "id [REDACTED]"
    out = redact("MRN SYN-0000042, a.b@example.invalid, call +1 (555) 010-0000 at 10:30")
    assert out == "MRN [REDACTED], [REDACTED], call [REDACTED] at 10:30"
