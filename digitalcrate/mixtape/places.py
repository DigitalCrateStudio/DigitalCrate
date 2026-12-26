"""Places in a song a join can be built on, found from what is known of its bars: where it drops, and where its drums are gone. They are
looked for at the ends of the song, as the stretches to mix over are (features.regions); a drop anywhere in the half it can be in, since
what is left out is the point of it. A song comes in in its first half and goes out in its second.

    drops(f, end)    [(bar, how sure)] best first: drums and bass back in full on a phrase line after a build without one of them
    quiet(f, end)    [(bar, bars)] longest first: stretches with next to no drums
    rounds(f, bars, voice)    the bar from which so many bars of the old song can go round, or None
"""
import numpy as np

from . import numbers as N


def _near(f, a, z, end, half=False):
    """Do bars a..z lie at that end of the song? half: anywhere in that half of it."""
    b, dur = f["bars"], f["duration"]
    n, edge = len(b) - 1, dur if half else min(N.WITHIN, dur / 3)
    if a < 0 or z > n:
        return False
    return b[z] <= dur / 2 and b[a] <= edge + b[0] if end == "in" else b[a] >= dur / 2 and b[z] >= b[n] - edge


def _rows(f):
    R = f["rows"]
    if R is None:
        return None
    n = len(R["drums"])
    return np.array(R["drums"], float), np.array(R["deep"], float) if R.get("deep") else np.ones(n), np.array(R["level"], float)


def drops(f, end):
    got, D = _rows(f), N.DROP
    if got is None:
        return []
    drums, bass, level = got
    k, out = D["bars"], []
    for b in range(k, len(drums) - k + 1):
        if (b - f["phase"]) % 4 or not _near(f, b - k, b, end, True):
            continue
        after, before = slice(b, b + k), slice(b - k, b)
        if drums[after].mean() < D["full"] or bass[after].mean() < D["full"]:
            continue
        gone = max(drums[after].mean() - drums[before].mean(), bass[after].mean() - bass[before].mean())
        if min(drums[before].mean(), bass[before].mean()) > D["gone"] or not len(drums[after]):
            continue
        rise = float(np.clip((level[after].mean() - level[before].mean()) / 12, 0, 0.5))
        out.append((b, round(float(gone) + rise + (0.1 if (b - f["phase"]) % N.PHRASE == 0 else 0), 3)))
    # (of two as sure, the one that leaves out less of the song)
    return sorted(out, key=lambda x: (-round(x[1], 1), x[0] if end == "in" else -x[0]))


def full(f, end):
    """The first phrase line at that end from which drums and bass are both there (the last one that ends a stretch, going out), or None."""
    got = _rows(f)
    if got is None:
        return None
    drums, bass, _ = got
    ok = [b for b in range(4, len(drums) - 3) if (b - f["phase"]) % N.PHRASE == 0 and _near(f, b - 4, b, end) and (
        end == "out" or drums[b:b + 4].mean() >= N.DROP["full"] and bass[b:b + 4].mean() >= N.DROP["full"])]
    return (ok[0] if end == "in" else ok[-1]) if ok else None


def quiet(f, end):
    got = _rows(f)
    if got is None:
        return []
    on = np.r_[False, got[0] < N.NO_DRUMS, False]
    turn, out = np.flatnonzero(np.diff(on.astype(int))), []
    for a, z in zip(turn[::2], turn[1::2]):
        if z - a >= 4 and _near(f, int(a), int(z), end):
            out.append((int(a), int(z - a)))
    return sorted(out, key=lambda x: (-x[1], x[0]))


def rounds(f, bars, voice):
    """voice: whether bars somebody sings in will do (they do where the voice is taken out)."""
    R = f["rows"]
    if R is None:
        return None
    seams, best = R.get("seams"), None
    for a in range(len(R["drums"]) - bars + 1):
        k = slice(a, a + bars)
        if (a - f["phase"]) % 4 or not _near(f, a, a + bars, "out"):
            continue
        same = seams[str(bars)][a] if seams and str(bars) in seams else 0.0
        drums, alike = float(np.mean(R["drums"][k])), float(np.mean(R["alike"][k]))
        if same < N.LOOP_SEAM or alike < N.LOOP_BEAT or drums < N.LOOP_BEAT / 2 or not voice and (R["voice"] is None or max(R["voice"][k]) > N.LOOP_VOICE):
            continue
        rank = same + drums + alike, a
        best = max(best, rank) if best else rank
    return best and best[1]
