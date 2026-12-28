"""soundfile's first use, with others asking for the same at once (soundready.py)"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

# Each type is asked for with the collector running at every allocation, and the collector asks for the same one: what another thread does in the bad
# moment, every time. Without ready() this ends in cffi's assertion (Linux), or with sounds that no longer open.
CHILD = """
import gc, io, sys
sys.path.insert(0, sys.argv[1])
import numpy as np
import soundfile as sf
from digitalcrate.soundready import ready

if sys.argv[2] == "ready":
    ready()
    assert gc.isenabled()
lib, name = sf._snd, None

def same(phase, info):
    if phase == "start" and name:
        getattr(lib, name)

names = [x for x in dir(lib) if x.startswith("sf_") and x != "sf_wchar_open"]
gc.callbacks.append(same)
for name in names:
    gc.set_threshold(1)
    getattr(lib, name)
    gc.set_threshold(700)
gc.callbacks.clear()
for sub in ("PCM_16", "PCM_24", "FLOAT"):
    for form in ("WAV", "FLAC"):
        if (form, sub) != ("FLAC", "FLOAT"):
            b = io.BytesIO()
            sf.write(b, np.zeros((64, 2), "f4"), 44100, format=form, subtype=sub)
            b.seek(0)
            assert sf.info(b).frames == 64
            b.seek(0)
            assert sf.read(b, dtype="float32")[0].shape == (64, 2)
print("fine")
"""


def child(how):
    return subprocess.run([sys.executable, "-c", CHILD, str(ROOT), how], capture_output=True, text=True, timeout=60)


def test_sounds_open_whoever_asks_first():
    r = child("ready")
    assert r.returncode == 0 and r.stdout.strip() == "fine", r.stderr[-800:]


def test_the_server_is_ready_before_its_first_thread(monkeypatch):
    from digitalcrate import app, edit, serve, soundready
    told = []

    class Enough(Exception):
        pass

    def stop(*a, **k):
        told.append("requests")
        raise Enough
    monkeypatch.setattr(app, "configured", lambda: True)
    monkeypatch.setattr(serve, "_db", lambda: None)
    monkeypatch.setattr(edit, "clear_previews", lambda: None)
    monkeypatch.setattr(soundready, "ready", lambda: told.append("ready"))
    monkeypatch.setattr(serve.threading.Thread, "start", lambda self: told.append("thread"))
    monkeypatch.setattr(serve, "ThreadingHTTPServer", stop)
    with pytest.raises(Enough):
        serve.serve(port=0, open_browser=False)
    assert told[0] == "ready" and "thread" in told and told[-1] == "requests"
