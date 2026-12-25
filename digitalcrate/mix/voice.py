"""When a voice sings, phrase by phrase, over its track's own loop as it plays in the mix: where another track can answer it (Explore's Right
behind the voice, static/mx-ideas.js).

    phrases(file, bpm)   the loop as rendered (render, bounce_render, shot_render, skip_render: rests, mutes, rules, pieces and pitch are theirs)
                         -> {beats, phrases: [[start, end]] in beats of the loop, loud: dB of what is sung}

Sung: a note is heard (retune.fast_track) and the level is within FALL of its word's own peak. After that it is the room ringing, which goes on at
the same note for a second or more; it is a word again once the level turns up by RISE. A breath has no note and is quiet, so it starts nothing;
a consonant right before a note belongs to it. Words closer than BREATH are one phrase. Kept beside the render (<name>.voice.json)."""
import json
from pathlib import Path

import numpy as np

V = 1
HOP = 0.01                    # s
FALL, RISE = 12.0, 6.0        # dB
PLAIN = 12.0        # dB under the loop's loud level: as loud as this, a voice counts without a note (spoken, whispered, two at once)
QUIET = 24.0        # dB under the loop's loud level: nothing starts below this
LEAD = 0.12         # s: a consonant at most this long before its note
WORD = 0.12         # s: a gap shorter than this inside a word is not one
BREATH = 0.35       # s, and three quarters of a beat: a gap shorter than this doesn't end a phrase

def _levels(y, sr):
    n = max(1, int(HOP * sr))
    m = y[:, :y.shape[1] // n * n].reshape(y.shape[0], -1, n)
    return 10 * np.log10((m.astype(np.float64) ** 2).mean((0, 2)) + 1e-10)


def _smooth(x, k=3):
    return np.convolve(np.r_[x[-k:], x, x[:k]], np.ones(k) / k, "same")[k:-k]


def _on(lev, may, loud):
    """Frames that sound. lev: dB a frame of a loop; may: where a sound may begin or go on. Twice round, so the start knows what rings into it."""
    N, on, peak, low, live = len(lev), np.zeros(2 * len(lev), bool), -99.0, 99.0, False
    for i in range(2 * N):
        x, ok = lev[i % N], may[i % N]
        if live and ok and x >= peak - FALL and x >= loud - QUIET - 6:
            peak = max(peak - 0.02, x)          # (a long note swells and sinks: its peak is forgotten 2 dB a second)
            on[i] = True
            continue
        if live:
            live, low = False, x
        low = min(low, x)
        if ok and x >= loud - QUIET and x >= low + RISE:
            live, peak = True, x
            on[i] = True
    return on[N:]


def _runs(on):
    """[[first, past the last]] of a loop's frames, one over its end going on past N."""
    N = len(on)
    if on.all():
        return [[0, N]]
    if not on.any():
        return []
    s = int(np.flatnonzero(~on)[0])
    z = np.r_[False, np.roll(on, -s), False].astype(int)
    return sorted([int(a) + s if a + s < N else int(a) + s - N, int(b - a)] for a, b in zip(np.flatnonzero(np.diff(z) == 1), np.flatnonzero(np.diff(z) == -1)))


def _joined(runs, N, gap):
    """Runs [start, length] a gap or less apart made one, round the loop's end too."""
    out = [r[:] for r in runs]
    i = 0
    while len(out) > 1 and i < len(out):
        a, b = out[i], out[(i + 1) % len(out)]
        d = (b[0] - a[0] - a[1]) % N
        if d <= gap:
            a[1] += d + b[1]
            out.remove(b)
            if i >= len(out):
                break
        else:
            i += 1
    if len(out) == 1 and N - out[0][1] <= gap:
        out[0] = [0, N]
    return sorted([r[0] % N, min(N, r[1])] for r in out)


def read(y, sr, bpm):
    """phrases() of a loop's sound y (channels, n)."""
    from scipy.signal import resample_poly
    from ..retune import fast_track
    beat = 60 / bpm
    lev = _smooth(_levels(y, sr))
    out = dict(v=V, bpm=bpm, beats=round(y.shape[1] / sr / beat, 4), phrases=[], loud=None)
    if lev.max() < -60:
        return out
    N, loud = len(lev), float(np.percentile(lev[lev > lev.max() - 40], 90))     # (of what sounds: one word in eight bars is loud too)
    wrap = int(0.5 * sr)
    hop, f = fast_track(resample_poly(np.r_[y.mean(0)[-wrap:], y.mean(0)], 1, 2).astype(np.float32), sr // 2)
    v = np.asarray(f)[np.minimum(((np.arange(N) * HOP + 0.5) / hop).astype(int), len(f) - 1)] > 0 if len(f) else np.zeros(N, bool)
    may = np.convolve(np.r_[v[-6:], v, v[:6]].astype(int), np.ones(7), "same")[6:-6] >= 3        # (a dropped frame or two is still the note)
    runs = _runs(_on(lev, may | (lev >= loud - PLAIN), loud))
    for r in runs:             # (a consonant or two before the note)
        k = 0
        while k < LEAD / HOP and lev[(r[0] - 1) % N] >= loud - QUIET and not any((r[0] - 1 - q[0]) % N < q[1] for q in runs if q is not r):
            r[0], r[1], k = (r[0] - 1) % N, r[1] + 1, k + 1
    runs = [r for r in _joined(runs, N, WORD / HOP) if r[1] >= 0.05 / HOP]
    out.update(phrases=[[round(a * HOP / beat, 3), round((a + n) * HOP / beat, 3)] for a, n in _joined(runs, N, max(BREATH, 0.75 * beat) / HOP)], loud=round(loud, 1))
    return out


def phrases(file, bpm):
    import soundfile as sf
    file = Path(file)
    keep = file.with_suffix(".voice.json")
    try:
        got = json.loads(keep.read_text())
        if (got["v"], got["bpm"]) == (V, bpm) and keep.stat().st_mtime >= file.stat().st_mtime:
            return got
    except (OSError, ValueError, KeyError):
        pass
    y, sr = sf.read(str(file), dtype="float32", always_2d=True)
    got = read(y.T, sr, bpm)
    keep.write_text(json.dumps(got))
    return got
