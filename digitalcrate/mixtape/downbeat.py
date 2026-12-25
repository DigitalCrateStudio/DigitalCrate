"""Which beat is beat 1? Beat This says where the bars start, and is wrong about it in some songs: right beats, counted from the wrong
one. So two more questions are asked, and you have the last word:

    another listener    madmom's, which hears the whole pattern of a bar, on two passages of a minute. On 78 whole songs it said the
                        same as on those two whenever it said anything
    Beat This again     on three passages by themselves. Where all three say what the whole song said, All-In-One agreed in 29 songs of
                        30, and the known parts of 43 songs of 43 started on that beat; where they don't, nobody is sure

    ones(y)                       what both say, in seconds (kept with the song)
    settle(bars, meter, ...)      -> (how many beats on from ours beat 1 is, by them; whether it is sure)
    on(bars, k, meter, dur)       the bar lines k beats later, bar for bar: bar 40 is still bar 40
"""
import numpy as np

from . import numbers as N

_LISTENER = None


def ones(y, sr):
    """y: the song, (2, n) -> dict(other, own: [[seconds of first beats], one a passage])"""
    global _LISTENER
    from madmom.audio.signal import Signal
    from madmom.features.downbeats import DBNDownBeatTrackingProcessor, RNNDownBeatProcessor

    from ..analyze import beat_this
    if _LISTENER is None:
        _LISTENER = RNNDownBeatProcessor(), DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100)
    if sr != 44100:
        raise ValueError("the listener was taught at 44100 Hz")
    dur, long_, r2 = y.shape[1] / sr, N.BEAT1["secs"], lambda s: round(float(s), 2)

    def passage(c):
        a = max(0.0, min(c * dur - long_ / 2, dur - long_))
        return a, np.asarray(y[:, int(a * sr):int((a + long_) * sr)], np.float32)
    other, own = [], []
    for a, z in map(passage, N.BEAT1["other"]):
        other.append([r2(a + s) for s, n in _LISTENER[1](_LISTENER[0](Signal(z.mean(0), sample_rate=sr))) if n == 1])
    for a, z in map(passage, N.BEAT1["own"]):
        own.append([r2(a + s) for s in beat_this(z)[1]])
    return dict(other=other, own=own)


def falls(bars, meter, secs):
    """On which beat of our bars these seconds fall -> [meter]: how many on each. Those between two beats are nobody's."""
    b, out = np.asarray(bars, float), np.zeros(meter, int)
    s = np.asarray(secs, float)
    s = s[(s > b[0] - 0.1) & (s < b[-1] - 0.1)] if len(b) > 1 else s[:0]
    i = np.clip(np.searchsorted(b, s + 0.1) - 1, 0, max(0, len(b) - 2))
    if len(s):
        q = (s - b[i]) / (b[i + 1] - b[i]) * meter
        near = np.abs(q - np.round(q)) < 0.25
        np.add.at(out, np.round(q[near]).astype(int) % meter, 1)
    return out


def _says(bars, meter, secs, least):
    """The beat these first beats fall on, or None: too few of them, or on more than one."""
    n = falls(bars, meter, secs)
    return int(n.argmax()) if n.sum() >= least and n.max() >= N.BEAT1["share"] * n.sum() else None


def settle(bars, meter, heard, starts=()):
    """heard: ones(), or None: not asked, so nothing is known against ours; starts: where the song's known parts start."""
    if not heard:
        return 0, True
    T = N.BEAT1
    said = [_says(bars, meter, s, T["least"][0]) for s in heard["other"]]
    other = said[0] if said and len(set(said)) == 1 else None         # (each passage by itself: one alone was wrong too often)
    own = [_says(bars, meter, s, T["least"][1]) == 0 for s in heard["own"]]
    parts = _says(bars, meter, starts, T["least"][2]) if len(starts) else None
    backed = all(own) and len(own) > 0
    k = other if other and not backed and parts != 0 else 0
    return k, not other and (backed or other == 0 and sum(own) >= T["backed"])


def on(bars, k, meter, dur):
    from .features import bar_beats
    if not k:
        return bars
    b = np.r_[bars, 2 * bars[-1] - bars[-2]]
    beats = bar_beats(b, meter)
    got = np.interp(beats[:-1] + k, beats, b)
    return got[got < dur]


def nearest(bars, meter, sec):
    """How many beats on from these bar lines the first beat at (or near) this second is."""
    b = np.asarray(bars, float)
    i = int(np.clip(np.searchsorted(b, sec + 0.05) - 1, 0, len(b) - 2))
    return int(round((sec - b[i]) / (b[i + 1] - b[i]) * meter)) % meter
