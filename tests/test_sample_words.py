"""The words of a vocal sample, for cutting it shorter (mix/words.py), and the calls Explore's new sides make (api/stems/words, api/stems/voice)."""
import json

import numpy as np

from conftest import SR
from digitalcrate.mix import words as W


def word(lead, long=0.4, hz=220.0, amp=0.3):
    """A sung word: an s for lead seconds, then its vowel."""
    t = np.arange(int((lead + long) * SR)) / SR
    s = np.random.default_rng(2).normal(0, 1, len(t))
    s = np.diff(np.r_[0, s]) * 0.02 * (t < lead)
    v = np.clip((t - lead) / 0.004, 0, 1) * np.minimum(1, np.maximum(0, (lead + long - t) / 0.03))
    y = s + amp * v * sum(np.sin(2 * np.pi * hz * k * t) / k for k in range(1, 9)) / 2
    return np.stack([y, y]).astype(np.float32)


def rest(s):
    return np.zeros((2, int(s * SR)), np.float32)


def test_each_word_from_its_consonant_to_where_it_has_died_away():
    parts = [rest(0.3), word(0.06, 0.3), rest(0.25), word(0.0, 0.3, 262), rest(0.2), word(0.03, 0.9, 196), rest(0.5)]
    y, at = np.concatenate(parts, 1), np.cumsum([0] + [p.shape[1] for p in parts]) / SR
    from digitalcrate import retune
    from scipy.signal import resample_poly
    voice = retune.fast_track(resample_poly(y.mean(0), 1, 2).astype(np.float32))
    for text in ((), [["one", 0.4, 0.62], ["two", 0.9, 1.2], ["three", 1.45, 2.2]]):
        w = W.words_of(y, voice, text)
        assert len(w) == 3 and [x["text"] for x in w] == ([None] * 3 if not text else ["one", "two", "three"])
        for x, a, b in zip(w, at[1::2], at[2::2]):
            assert a - 0.08 < x["a"] <= a + 0.015 and b - 0.08 < x["b"] <= x["tail"] < b + 0.09 and x["into"] and x["out"], (x, a, b)
        assert w[2]["held"] > 0.6 > w[0]["held"] and abs(w[2]["note"] - 55) < 0.3
    assert W.words_of(np.zeros((2, SR), np.float32), (0.01, np.zeros(100))) == []


def test_the_calls_the_page_makes(stems_scratch, tmp_path):
    import soundfile as sf
    from digitalcrate import config as C
    from test_fix_int import post
    gen = (getattr(post, "__wrapped__", None) or post.__pytest_wrapped__.obj)(tmp_path)
    ask = next(gen)
    try:
        (C.LIB_ROOT / "Vocals").mkdir(parents=True, exist_ok=True)
        sf.write(C.LIB_ROOT / "Vocals" / "a.wav", np.concatenate([rest(0.2), word(0.03), rest(0.2), word(0.05, 0.6), rest(0.2)], 1).T, SR)
        code, r = ask("/api/stems/words", dict(sample="Vocals/a.wav"))
        assert code == 200 and len(r["words"]) == 2 and r["text"] is None and 0 < r["words"][0]["a"] < r["words"][0]["b"] <= r["words"][0]["tail"] < r["words"][1]["a"] < 1
        assert ask("/api/stems/words", dict(sample="Vocals/a.wav"))[1] == r
        for bad in ("../x.wav", "Vocals/none.wav", ""):
            code, r = ask("/api/stems/words", dict(sample=bad))
            assert code >= 400 and "can't be found" in json.dumps(r)
        code, r = ask("/api/stems/voice", dict(what="shot", bpm=120, key=None, slot=dict(sample="Vocals/a.wav", steps=[0], n=1, every=1)))
        assert code == 200 and r["beats"] == 4 and r["phrases"] and set(r) >= {"beats", "phrases", "loud"}
    finally:
        gen.close()
