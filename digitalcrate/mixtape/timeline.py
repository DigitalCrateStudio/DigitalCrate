"""The whole Mixtape laid out: which bar of which song sounds when, and at what tempo. Previews, the Live set, the audio
file and the tracklist read this and nothing else, so they can't disagree.

    timeline(state, feats)   state: what plan.suggest and plan.evaluate return, or as much of it as was saved (songs:
                             track, semis, change; joins). feats: features(ids), with the same corrections

There is one line of beats, and a tempo along it that is flat, glides or jumps. A glide is straight in bpm per beat, as
Live draws tempo automation: from b0 to b1 bpm over n beats it takes 60 n ln(b1 / b0) / (b1 - b0) seconds, and every time
here is worked out with that. A song on the beat is tied to the line bar by bar (its markers); one joined off the beat
starts on a beat of the line, which takes up the new song's tempo there, while the old song runs out at its own.
"""
import numpy as np

from . import numbers as N
from .score import lp, pct


class Tempo:
    """The tempo line: points (beat, bpm), straight between them; two at one beat are a jump."""

    def __init__(self, points):
        pts = []
        for b, v in points:
            if len(pts) >= 2 and abs(pts[-1][0] - b) < 1e-9 and abs(pts[-2][0] - b) < 1e-9:
                pts.pop()                       # (never three at one beat)
            if pts and abs(pts[-1][0] - b) < 1e-9 and abs(pts[-1][1] - v) < 1e-9:
                continue
            pts.append((float(b), float(v)))
        self.b, self.v = np.array([p[0] for p in pts]), np.array([p[1] for p in pts])
        self.s = np.zeros(len(pts))
        for i in range(1, len(pts)):
            self.s[i] = self.s[i - 1] + self._secs(self.v[i - 1], self.v[i], self.b[i] - self.b[i - 1])

    @staticmethod
    def _secs(v0, v1, beats):
        return 60 * beats / v0 if abs(v1 - v0) < 1e-9 else 60 * beats * np.log(v1 / v0) / (v1 - v0)

    def sec(self, beat):
        """Seconds from beat 0 (which can be before the first point: the tempo there goes on)."""
        i = int(np.searchsorted(self.b, beat, "right")) - 1
        if i < 0:
            return float(self.s[0] - 60 * (self.b[0] - beat) / self.v[0])
        if i >= len(self.b) - 1:
            return float(self.s[-1] + 60 * (beat - self.b[-1]) / self.v[-1])
        v = self.v[i] + (self.v[i + 1] - self.v[i]) * (beat - self.b[i]) / (self.b[i + 1] - self.b[i])
        return float(self.s[i] + self._secs(self.v[i], v, beat - self.b[i]))

    def beat(self, sec):
        i = int(np.searchsorted(self.s, sec, "right")) - 1
        if i < 0:
            return float(self.b[0] - (self.s[0] - sec) * self.v[0] / 60)
        if i >= len(self.b) - 1:
            return float(self.b[-1] + (sec - self.s[-1]) * self.v[-1] / 60)
        n, v0, t = self.b[i + 1] - self.b[i], self.v[i], sec - self.s[i]
        k = (self.v[i + 1] - v0) / n if n else 0.0          # bpm a beat
        return float(self.b[i] + (t * v0 / 60 if abs(k) < 1e-12 else v0 * (np.exp(k * t / 60) - 1) / k))

    def at(self, beat):
        """The tempo just after a beat."""
        i = int(np.clip(np.searchsorted(self.b, beat, "right") - 1, 0, len(self.b) - 1))
        if i == len(self.b) - 1 or beat < self.b[0]:
            return float(self.v[i])
        return float(self.v[i] + (self.v[i + 1] - self.v[i]) * (beat - self.b[i]) / (self.b[i + 1] - self.b[i]))


def _local(f, bar):
    """The song's own tempo around a bar: that of the whole song where it is steady, else of the 8 bars there."""
    t = f["tempo"]
    if t["wander"] is None or t["wander"] <= N.EVEN:
        return t["bpm"]
    b, k, n = f["bars"], f["beats"], len(f["bars"]) - 1
    a = int(np.clip(round(bar) - 4, 0, max(0, n - 8)))
    z = min(n, a + 8)
    return 60 * (k[z] - k[a]) / (b[z] - b[a])


class _Song:
    """One song's place on the line. Its bars are counted as they are played (steps): where a join has some of them go round,
    they are there as often as they are heard, so step and bar are not the same."""

    def __init__(self, s, f, steady=None, came=None, goes=None):
        """came, goes: the joins at its two ends."""
        self.f, self.s, self.grid = f, s, f["tempo"]["grid"] != "none"
        self.x = lp(1 + float(s.get("change") or 0) / 100)
        self.rate = float(np.exp(self.x / 100))
        self.count, self.nominal = 1.0, None
        self.into = float(came["into_s"]) if came else 0.0        # (no grid: the second it comes in at)
        self.at = 0.0                                             # the beat of the line it comes in at
        self.glides = 0.0, 0.0                         # beats of the line its tempo moves over: coming in, going out
        self.flat = None                               # one steady tempo for everything: the line doesn't follow its drift
        if self.grid and steady:
            v = f["tempo"]["bpm"] * self.rate
            self.flat = next((v for k in (0.5, 1, 2) if abs(v * k / steady - 1) < 0.002), None)
        if self.grid:
            self._steps(came, goes)

    def _steps(self, came, goes):
        """steps: the bars it plays, one after the other; out: the step the next song comes in at; beats: before each step (a
        bar of another length keeps its own count, or it would lurch)."""
        n = len(self.f["bars"]) - 1
        now = 0 if not came else came["into"] if came["on"] else int(round(self.bar_at(came["into_s"])))
        steps, self.early = [], False

        def play(to, loop):
            nonlocal now
            if loop:
                a, z = int(loop["from"]), int(loop["from"] + loop["bars"])
                steps.extend(range(now, z))
                steps.extend(list(range(a, z)) * (int(loop["times"]) - 1))
                now = z
            steps.extend(range(now, to))
            now = max(now, to)
        round_ = lambda j, side: j["loop"] if j and j["on"] and j.get("loop") and j["loop"]["side"] == side else None
        if round_(came, "b"):
            play(now, round_(came, "b"))
        if goes:
            out = goes["out"] if goes["on"] else int(round(self.bar_at(goes["out_s"])))
            self.early = out < now
            self.out = max(0, len(steps) + out - now)
            play(out, None)
            if goes["on"]:
                loop = round_(goes, "a")
                play(out + goes["bars"] - (loop["bars"] * (loop["times"] - 1) if loop else 0), loop)
        else:
            play(n, None)
            self.out = len(steps)
        self.steps = np.array([b for b in steps if 0 <= b < n] or [min(max(now, 0), n - 1)], int)
        k = np.asarray(self.f["beats"], float)
        self.beats = np.r_[0.0, np.cumsum(k[self.steps + 1] - k[self.steps])]

    @property
    def bar(self):
        """The beats of the line in one of its bars: a song counted at half or double time has as many bars to glide in as any."""
        return (self.f["tempo"]["meter"] or 4) * self.count

    @property
    def drifts(self):
        return not self.flat and (self.f["tempo"]["wander"] or 0) > N.EVEN

    def beat_of(self, step):
        return self.at + float(np.interp(step, np.arange(len(self.beats)), self.beats)) * self.count

    def own(self, beat):
        """Its tempo there when nobody else is, counted as the line counts it."""
        if self.flat:
            return self.flat * self.count
        v = float(np.interp((beat - self.at) / self.count, self.beats, np.arange(len(self.beats))))
        i = min(int(v), len(self.steps) - 1)
        return _local(self.f, self.steps[i] + v - i) * self.rate * self.count

    def bar_at(self, sec):
        b = np.asarray(self.f["bars"])
        return float(np.interp(sec, b, np.arange(len(b))))

    def marks(self):
        """[bar, song second, beat] at every bar line it plays, and where the bars go back both sides of the jump."""
        b, out = self.f["bars"], []
        for i, bar in enumerate(self.steps):
            if i and bar != self.steps[i - 1] + 1:
                z = int(self.steps[i - 1]) + 1
                out.append([z, b[z], self.beat_of(i)])
            out.append([int(bar), b[bar], self.beat_of(i)])
        z = int(self.steps[-1]) + 1
        return out + [[z, b[z], self.beat_of(len(self.steps))]]


def timeline(state, feats, glide=N.GLIDE):
    """-> dict(length, beats, tempo: [[beat, sec, bpm], ...], songs, joins, tracklist, problems); see the README of the
    package (__init__.py) for every field."""
    feats = {int(k): v for k, v in feats.items()}
    lim = state.get("limits") or {}
    steady = (state.get("bpm") or lim.get("bpm")) if lim.get("mode") == "steady" else None
    given = state["songs"]
    if not given:
        return dict(v=1, length=0.0, beats=0.0, tempo=[], songs=[], joins=[], tracklist=[], problems=[])
    by, js = {(int(j["a"]), int(j["b"])): j for j in state.get("joins") or []}, [None]
    beat = lambda s: feats[int(s["track"])]["tempo"]["grid"] != "none"
    for x, y in zip(given[:-1], given[1:]):
        j = by.get((int(x["track"]), int(y["track"])))
        if j is None:
            raise ValueError(f"no join from song {x['track']} to song {y['track']}")
        js.append(dict(j, on=bool(j["on"] and beat(x) and beat(y))))
    S = [_Song(s, feats[int(s["track"])], steady, js[n], (js + [None])[n + 1]) for n, s in enumerate(given)]
    problems, J, pts = [], [], []
    title = lambda x: x.f["title"] or f"song {x.s['track']}"
    first = next((x.f["tempo"]["bpm"] * x.rate for x in S if x.grid), 120.0)

    s0 = S[0]
    if s0.grid:                                        # what is before its first bar line gets whole bars to itself
        v, lead = s0.own(0.0), s0.f["bars"][0]
        s0.at = float(np.ceil(lead / s0.rate * v / 60 / 4 - 1e-6) * 4)
        pts.append((0.0, v))
    now = first                                        # the tempo the line is left at
    came = 0.0                                         # the beat the overlap at the front of the song ends on
    for n, A in enumerate(S):
        B = S[n + 1] if n + 1 < len(S) else None
        j = js[n + 1] if B else None
        on = bool(j and j["on"])
        # ---- where the next song comes in, on the line
        if B is not None:
            if on:
                start = A.beat_of(A.out)
                over = A.beat_of(A.out + j["bars"]) - start
                B.count = A.count * float(j.get("count") or 1)
                B.at = start
                meets = float(j["tempo"]["meet"]) * A.count
            else:
                if A.grid:                             # (on one of its bar lines, so the change is on the beat)
                    start = A.beat_of(A.out)
                else:                                  # no bars of its own: the line counts whole bars under it
                    span = max(1.0, (float(j["out_s"]) - A.into) / A.rate)
                    A.nominal = max(1, round(span * now / 240)) * 240 / span
                    start = A.at + A.nominal * span / 60
                B.at, over = start, 0.0
        # ---- the tempo while it plays
        if A.grid:
            lo, hi = came, start if B is not None else A.beat_of(len(A.steps))
            room = hi - lo
            if B is not None and (room < -1e-6 or A.early):
                problems.append(dict(track=int(A.s["track"]), say=f"{title(A)} starts to go out before it has come in: move one of its joins"))
            g0, g1 = (max(0.0, min(A.bar * (glide if x is None or x.get("glide") is None else x["glide"]), room / 2 if B is not None else room)) for x in (js[n], j))
            a, z = lo + (g0 if pts and n and lo > A.at else 0.0), hi - (g1 if on else 0.0)
            if z >= a:
                A.glides = a - lo, hi - z
                if A.drifts and a > lo and pts:      # (leaving the join: its own tempo, and less
                    lean = pts[-1][1] / A.own(lo)                        # and less of what it was bent by)
                    pts += [(b, A.own(b) * lean ** (1 - (b - lo) / (a - lo))) for b in np.arange(lo + 8, a - 4, 8)]
                pts.append((a, A.own(a)))
                if A.drifts:     # (played by hand: the line follows it, rather than the other way round)
                    pts += [(b, A.own(b)) for b in np.arange(a + 16, z - 8, 16)]
                pts.append((z, A.own(z)))
                now = pts[-1][1]
                if on and A.drifts and hi > z:
                    lean = meets / A.own(hi)
                    pts += [(b, A.own(b) * lean ** ((b - z) / (hi - z))) for b in np.arange(z + 8, hi - 4, 8)]
        else:
            v = A.nominal or now
            pts += [(A.at, v)] + ([(start, v)] if B is not None else [])
        if on:
            pts += [(start, meets), (start + over, meets)]
            now = meets
        came = start + over if B is not None else 0.0
        if B is not None:
            J.append(dict(j=j, on=on, start=start, over=over))
    line = Tempo(pts)

    # ---- every song's markers
    songs = []
    for n, A in enumerate(S):
        join_out = J[n] if n < len(J) else None
        bars, dur = A.f["bars"], A.f["duration"]
        stay = None                                    # the song's second and the set's where it stops following the line
        if A.grid:
            marks = [[b, t, k, line.sec(k)] for b, t, k in A.marks()]
            if not n and bars[0] > 0.001:
                sec = marks[0][3] - bars[0] / A.rate
                marks.insert(0, [None, 0.0, line.beat(sec), sec])
            end = dur if join_out is None else None
            if join_out is not None and not join_out["on"] and join_out["j"]["secs"]:
                end = min(dur, marks[-1][1] + float(join_out["j"]["secs"]))
            stay = end and (marks[-1][1], marks[-1][3], end)
        else:
            sec = line.sec(A.at)
            marks = [[None, float(A.into), A.at, sec]]
            end = dur if join_out is None else min(dur, float(join_out["j"]["out_s"]) + float(join_out["j"]["secs"] or 0))
            if join_out is not None and float(join_out["j"]["secs"] or 0) > 0:
                t = float(join_out["j"]["out_s"])
                k = sec + (t - A.into) / A.rate
                marks.append([None, t, line.beat(k), k])
            stay = marks[-1][1], marks[-1][3], end
        if stay and stay[2] > stay[0] + 1e-3:
            k = stay[1] + (stay[2] - stay[0]) / A.rate
            marks.append([None, stay[2], line.beat(k), k])
        songs.append((A, marks))
    zero = min(m[0][3] for _, m in songs)              # (0 is where the first sound is)
    r3 = lambda v: round(float(v), 4)
    out = []
    for A, m in songs:
        i, o = m[0], m[-1]
        out.append(dict(track=int(A.s["track"]), semis=int(A.s.get("semis") or 0), count=A.count, bar=A.bar, start=dict(beat=r3(i[2]), sec=r3(i[3] - zero),
                        song=r3(i[1]), bar=i[0]), end=dict(beat=r3(o[2]), sec=r3(o[3] - zero), song=r3(o[1]), bar=o[0]),
                        most=_most(A, m), parts=_parts(m), markers=[[b, r3(t), r3(k), r3(s - zero)] for b, t, k, s in m]))
    from .score import Limits
    wall = Limits(**{k: v for k, v in lim.items() if k in Limits.__dataclass_fields__})
    for A, s in zip(S, out):
        t = wall.of(s["track"])[0]
        if abs(s["most"]) > t + 0.5 and A.drifts and t > 0:     # (the line follows a song that drifts, but not to the bar)
            problems.append(dict(track=s["track"], say=f"{title(A)} wanders so much that it is moved {abs(s['most']):.1f}% for a few bars"))
    joins, heard = [], [dict(at=0.0, track=out[0]["track"], artist=S[0].f["artist"], title=S[0].f["title"])]
    for n, x in enumerate(J):
        a, b = out[n], out[n + 1]
        t0, t1 = b["start"]["sec"], line.sec(x["start"] + x["over"]) - zero if x["on"] else max(b["start"]["sec"], a["end"]["sec"])
        joins.append(dict(a=a["track"], b=b["track"], on=x["on"], blend=x["j"]["blend"], bass=bool(x["j"].get("bass")),
                          start=dict(beat=b["start"]["beat"], sec=t0), end=dict(beat=r3(line.beat(t1 + zero)), sec=r3(t1)),
                          bpm=r3(line.at(x["start"])), glide=dict(a=r3(S[n].glides[1]) if x["on"] else 0.0, b=r3(S[n + 1].glides[0]) if x["on"] else 0.0)))
        heard.append(dict(at=round((t0 + t1) / 2, 1), track=b["track"], artist=S[n + 1].f["artist"], title=S[n + 1].f["title"]))
    length = max(s["end"]["sec"] for s in out)
    return dict(v=1, length=r3(length), beats=r3(max(s["end"]["beat"] for s in out)),
                tempo=[[r3(b), r3(s - zero), r3(v)] for b, s, v in zip(line.b, line.s, line.v)],
                songs=out, joins=joins, tracklist=heard, problems=problems)


def _most(A, marks):
    """The furthest the song is ever from its recorded tempo, in %, over 8 bars (a bar by itself is only good to 1%)."""
    r = []
    for a, z in _parts(marks):
        m = [x for x in marks[a:z + 1] if x[0] is not None]
        r += [100 * ((m[i + 8][1] - m[i][1]) / (m[i + 8][3] - m[i][3]) - 1) for i in range(len(m) - 8)]
    return round(float(max(r, key=abs)), 2) if r else round(pct(A.x), 2)


def _parts(marks):
    """[[first marker, last marker], ...]: the song in the pieces it is played in: one, or more where bars go round (each piece
    starts at the beat the one before ends on)."""
    cut = [i for i in range(1, len(marks)) if marks[i][1] <= marks[i - 1][1]]
    return [[a, z - 1] for a, z in zip([0] + cut, cut + [len(marks)])]
