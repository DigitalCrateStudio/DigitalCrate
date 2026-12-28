"""Sample Chops as they were before a chop could be moved: what an old part keeps (the text the page saves), what the
play strip and the caches know it by, and the audio its lane renders, for both ways of cutting and all four ways of
playing. A part without a pitch of its own must go on giving exactly these.

A literal below is a pin of current behavior: change it only on purpose (PIN_RECORD=1 prints them: test_kind_pins.py)."""
import hashlib
import json
import re
import subprocess

import numpy as np
import pytest

from conftest import SR
from digitalcrate.mix import schop as SC
from digitalcrate.mix import strip as S
from test_kind_pins import fp, near, levels, pin
from test_slicer_variations import JSC, STATIC, needs_jsc

LINES = [0, 7, 16, 23, 35, 39, 48, 55, 67, 71, 80, 87, 99, 103, 115, 119]
TAPS = [dict(s=0, j=0, len=3), dict(s=4, j=5, len=2), dict(s=7, j=2, len=6), dict(s=16, j=9, len=4), dict(s=22, j=15, len=1), dict(s=30, j=1, len=2)]
OLD = dict(stem="schop", song=dict(track=1, bar0=8, k=1, semis=0, artist="A", title="T"), lines=LINES, lay=["other", "bass"], cutby="chords", bar8=0,
           braces=dict(chords=[{}, dict(a=40, b=-60), dict(ls=300, le=500)], eighths=[dict(a=-12.5), {}, dict(b=80)]), way="hold", xfade=30,
           adsr=dict(a=2, d=300, s=100, r=20), taps=TAPS, brbpm=100, n=2)
PARTS = {f"{cut}-{way}": dict(OLD, cutby=cut, way=way, bar8=3, adsr=dict(a=5, d=200, s=70, r=150) if way in ("shot", "pong") else OLD["adsr"])
         for cut in ("chords", "eighths") for way in ("hold", "shot", "loop", "pong")}


@pytest.fixture
def song(tmp_path, monkeypatch, stems_scratch):
    """A song of two layers at 100 bpm, a different chord a bar (test_sample_chops_server.py's, with something to hear)."""
    bar = 2.4

    def bars(track, stem, bar0, n):
        if stem == "vocals":
            return None
        t = np.arange(int(round(bar * SR))) / SR
        note = lambda b, up: np.sin(2 * np.pi * (220 if stem == "other" else 55) * 2 ** (((b * 5) % 12 + up) / 12) * t)
        y = np.concatenate([(0.2 if stem == "other" else 0.1) * sum(note(b, up) for up in ((0, 4, 7) if stem == "other" else (0,))) * np.exp(-t)
                            for b in range(int(bar0), int(bar0) + n)])
        return np.stack([y, 0.8 * y]).astype(np.float32)
    monkeypatch.setattr(SC, "_stem_bars", bars)
    monkeypatch.setattr(SC, "library", lambda: {1: dict(bars=list(np.arange(0, 60) * bar), bpm=100, stems=["other", "bass"])})
    monkeypatch.setattr(SC.core, "CACHE", tmp_path / "cache")


def test_an_old_part_is_known_by_what_it_was(song):
    pin({k: (SC.schop_render(p, 100).name, hashlib.sha1(json.dumps(SC.chops_fields(p), sort_keys=True, default=str).encode()).hexdigest()[:12],
             hashlib.sha1(S.part_sig(p).encode()).hexdigest()[:12]) for k, p in PARTS.items()}, {"chords-hold": ("sc-04134078e21eee06.wav", "c467ee1591ab", "0b4f904a33f3"),
         "chords-shot": ("sc-9db3449528a1a1ba.wav", "ee131c30669f", "e62f93cf3af7"),
         "chords-loop": ("sc-9d0779a9ebc7e654.wav", "714396531719", "5019121d053d"),
         "chords-pong": ("sc-db6f700d9953d7d6.wav", "24d6d80ff1fe", "854b00531de1"),
         "eighths-hold": ("sc-fe8d179f3df45229.wav", "b2be463837eb", "4241f0f9232a"),
         "eighths-shot": ("sc-bb65a4a60c4b4cee.wav", "2301a8f74e95", "ef5402cb3fff"),
         "eighths-loop": ("sc-8b175ff836882684.wav", "a6f6b5e29d80", "ee8ae4de84a0"),
         "eighths-pong": ("sc-b8eb3a88d6fa09f3.wav", "8cd9bd47bd86", "24e8a0c2e4f2")})
    pin(SC.clean_taps(TAPS), [(0, 0, 3), (4, 5, 2), (7, 2, 6), (16, 9, 4), (22, 15, 1), (30, 1, 2)])
    pin(sorted(f.name for f in SC.chops_layers(OLD["song"], 100)["files"].values()), ["sc-614ca4a67a220ce6-bass.wav", "sc-614ca4a67a220ce6-other.wav"])


def test_an_old_part_sounds_as_it_did(song):
    pin({k: fp(SC.schop_render(p, 100)) for k, p in PARTS.items()}, {"chords-hold": (211680, 44100, 2, "FLOAT", "3b3fa7901c69"),
         "chords-shot": (211680, 44100, 2, "FLOAT", "abddf056b979"),
         "chords-loop": (211680, 44100, 2, "FLOAT", "3fe18d26aa68"),
         "chords-pong": (211680, 44100, 2, "FLOAT", "44474deab522"),
         "eighths-hold": (211680, 44100, 2, "FLOAT", "18418162ed99"),
         "eighths-shot": (211680, 44100, 2, "FLOAT", "15cd0867f8a6"),
         "eighths-loop": (211680, 44100, 2, "FLOAT", "d739ae4d1c27"),
         "eighths-pong": (211680, 44100, 2, "FLOAT", "f1dcfa167cb3")})
    pin({st: fp(f) for st, f in SC.chops_layers(OLD["song"], 100)["files"].items()}, {"other": (1693440, 44100, 2, "PCM_16", "c51611e6847d"),
         "bass": (1693440, 44100, 2, "PCM_16", "29ea71faaec1")})
    near(levels(SC.schop_render(dict(OLD, song=dict(OLD["song"], semis=-2), sbpm=92), 110)), [0.1555, 0.0927, 0.0194, 0.1143, 0.138, 0.1079, 0.0638, 0.0, 0.0197, 0.132, 0.0226, 0.0151, 0.0, 0.0, 0.0, 0.0181])   # (moved to the key and stretched: Signalsmith)


@needs_jsc
def test_the_page_saves_an_old_part_as_it_did(tmp_path):
    """BL.schopOut: what a save, the play strip and a request carry, as one text."""
    line = re.search(r"^\s*BL\.schopOut = .*$", (STATIC / "studio.js").read_text(), re.M).group(0)
    f = tmp_path / "t.js"
    f.write_text(f"var BL={{}};{line}\nprint(JSON.stringify({json.dumps(list(PARTS.values()))}.map(function(p){{return JSON.stringify(BL.schopOut(p))}})));")
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    pin([hashlib.sha1(x.encode()).hexdigest()[:12] for x in json.loads(r.stdout)], ["69e62f96a6f1", "2510532be10f", "da5fc652ad7c", "cf604a33b341", "3c11154d89a5", "42a6d4495d31", "8987d5a540b8", "e5fa83d874a7"])
