"""How well one song goes into the next, as a cost (0: nothing to hear; 1: a clash), and why.

    Table(songs, limits)     every song into every other at once: what the order search and the shifts read
    Table.join(i, j, ...)    one join as it would be played: the bars, the tempo it meets at, a word, the reasons

The cost is a sum of parts a person can check: key, tempo, energy, place (which bars overlap) and tuning, plus, in
shifts.py, what is done to a whole song. Every number is in numbers.py.

The tempo model: a song keeps its own tempo, and only around a join do the two lean toward each other, to a tempo halfway
between them, and then back. So 118 into 123 asks 2.1% of each, for a minute. The limit is a wall: past it the beats are
not matched at all, and the join is "off the beat" (an echo, a cut or a fade, which any two songs can do).
"""
import base64
from dataclasses import dataclass, field

import numpy as np

from ..audio import camelot, key_label
from . import choose, desk, numbers as N
from .blends import band_gains, swap_bar, thin_cost, worst_dip
from . import clutter, parts, places, steady, ways
from .features import long_bars, stretch

DS = np.arange(-2 * N.KEY_MOST, 2 * N.KEY_MOST + 1)      # the next song's semitones less this one's
OFF_BEAT = ("echo", "cut", "fade")      # the blends that need no shared beat ...
ON_A_LINE = ("echo", "cut")      # ... and those with no use for one, as nothing overlaps. A fade is on the beat wherever the two can meet
MODES = ("meet", "drift", "steady")
SHAPES = ("rise", "fall", "arc", "flat")


@dataclass
class Limits:
    """What the caller can choose.
    mode    meet: each song at its own tempo, meeting its neighbor halfway at a join (the default)
            drift: songs may also be moved for good, a little each, so the tempo wanders gently through the whole
            steady: every song at one tempo (bpm; None: the one that asks least of them)
    keep    songs to leave as they are: their neighbors do all the moving
    own     {track id: dict(tempo=, key=)}: another limit for one song"""
    tempo: float = N.TEMPO
    key: int = N.KEY
    mode: str = "meet"
    bpm: float | None = None
    keep: tuple = ()
    own: dict = field(default_factory=dict)

    def __post_init__(self):
        self.tempo = float(np.clip(float(self.tempo), 0, N.TEMPO_MOST))
        self.key = int(np.clip(int(self.key), 0, N.KEY_MOST))
        self.keep = tuple(int(t) for t in self.keep or ())
        self.own = {int(t): dict(v) for t, v in (self.own or {}).items() if v}
        if self.mode not in MODES:
            raise ValueError(f"no such tempo mode: {self.mode}")

    def of(self, tid):
        """(% of tempo, semitones) this song may be moved."""
        if tid in self.keep:
            return 0.0, 0
        o = self.own.get(tid) or {}
        t, k = o.get("tempo"), o.get("key")
        return (self.tempo if t is None else float(np.clip(float(t), 0, N.TEMPO_MOST)),
                self.key if k is None else int(np.clip(int(k), 0, N.KEY_MOST)))

    def json(self):
        return dict(tempo=self.tempo, key=self.key, mode=self.mode, bpm=self.bpm, keep=list(self.keep),
                    own={str(t): v for t, v in self.own.items()})


def lp(ratio):
    return 100 * np.log(ratio)


def pct(x):
    """Log percent as the plain percentage."""
    return float(100 * (np.exp(x / 100) - 1))


def bend(d):
    """What it costs for a song to lean d log percent toward its neighbor and back."""
    d = np.abs(d)
    return N.BEND[0] * d + N.BEND[1] * d * d


def meet(gap, xa, xb, capa, capb):
    """Where two songs' tempos meet. gap: the next song's tempo less this one's, as recorded; xa, xb: how far each is
    moved for good; capa, capb: the most each may be off its recorded tempo at any moment. Halfway, unless one may move
    less: then the other goes further. -> (this song's change at the join, the next one's, cost, inf past the limits)"""
    ma = xa + (gap + xb - xa) / 2
    lo, hi = np.maximum(-capa, gap - capb), np.minimum(capa, gap + capb)
    ma = np.minimum(np.maximum(ma, lo), hi)
    mb = ma - gap
    return ma, mb, np.where(hi - lo < -1e-9, np.inf, bend(ma - xa) + bend(mb - xb))


def energy_cost(d):
    a = np.maximum(0, np.abs(d) - N.ENERGY[0])
    return np.where(d < 0, N.ENERGY[2], 1.0) * N.ENERGY[1] * a


def steps_apart(a, b):
    """Two major keys, in steps round the circle of fifths (0..6)."""
    d = ((np.asarray(b) - np.asarray(a)) * 7) % 12
    return np.minimum(d, 12 - d)


def word(cost, off=False):
    return N.OFF if off else next(w for most, w in N.WORDS if cost <= most)


def size(cost, sizes):
    return next((w for least, w in sizes if cost >= least), sizes[-1][1])


def _regions(n, own, most):
    """[songs, regions] arrays of what the costs read, from each song's list of regions."""
    out = {k: np.zeros((n, most)) for k in ("there", "good", "loop", "voice", "bars", "harm", "level", "major", "pc", "minor", "sure", "sung")}
    for i, rs in enumerate(own):
        for r, x in enumerate(rs[:most]):
            k = x["key"] or dict(major=0, pc=0, scale="major", sure=0.0)
            for name, v in (("there", 1.0), ("good", x["good"]), ("loop", N.LOOPED if x.get("loop") else 0.0), ("voice", N.VOICE_UNKNOWN if x["voice"] is None else x["voice"]),
                            ("bars", x["bars"] or 16), ("harm", x["harmony"]), ("level", x["level"]), ("major", k["major"]),
                            ("pc", k["pc"]), ("minor", k["scale"] == "minor"), ("sure", k["sure"]), ("sung", (x["voice"] or 0) > N.SINGING)):
                out[name][i, r] = v
    return out


class Table:
    """Every song into every other. The shifts are not decided here: on [from, to, ds] (ds: DS), on: the cost of a join on
    the beat but for its tempo; off: of one off the beat. gap [from, to]: the tempos' distance in log percent."""

    def __init__(self, songs, limits=None, joins=(), near=None):
        """joins: the joins you shaped yourself, [dict(a, b, out, into, bars)] (out, into: bars of each song; seconds for a
        song without a grid): those bars are used for those two songs, and no others. near: [(from, to), ...], places in songs:
        only these joins are scored (an order that is given asks for no others); the rest cost inf."""
        self.songs, self.limits = list(songs), limits or Limits()
        self.ids = [int(s["id"]) for s in self.songs]
        self.at = {t: i for i, t in enumerate(self.ids)}
        n, T = len(self.songs), [s["tempo"] for s in self.songs]
        self.beat = np.array([t["grid"] != "none" for t in T], bool)
        self.meter = np.array([t["meter"] or 0 for t in T])
        self.first, self.last = (np.array([lp(t[e]) if t["grid"] != "none" else 0.0 for t in T]) for e in ("first", "last"))
        steady = self.limits.mode == "steady"           # (one tempo throughout: a song is matched by the whole of it)
        if steady:
            self.first = self.last = np.array([lp(t["bpm"]) if t["grid"] != "none" else 0.0 for t in T])
        lim = [self.limits.of(t) for t in self.ids]
        self.cap = np.array([lp(1 + t / 100) + 1e-6 for t, _ in lim])
        self.semis = np.array([k for _, k in lim], int)
        # (at a join the two share one tempo: what a song played by hand strays from its own there is used up already)
        stray = lambda s, end: max([0.0] + [r["wobble"] for r in s[end]]) if not steady and s["tempo"]["wander"] and s["tempo"]["wander"] > N.EVEN else 0.0
        kept = np.array([t in self.limits.keep for t in self.ids], bool)
        self.cap_out, self.cap_in = (np.where(kept, self.cap, self.cap - np.array([stray(s, e) for s in self.songs])) for e in ("outs", "ins"))
        # the next song counted at its own, double or half tempo, whichever is nearest
        ks = np.array([1.0, 2.0, 0.5])
        gaps = self.first[None, :, None] + lp(ks) - self.last[:, None, None]
        pick = np.argmin(np.abs(gaps) + np.where(ks == 1, 0, 1e-6), 2)
        self.gap, self.k = np.take_along_axis(gaps, pick[:, :, None], 2)[:, :, 0], ks[pick]
        both = self.beat[:, None] & self.beat[None, :]
        self.matches = both & (self.meter[:, None] == self.meter[None, :])      # their beats could run together at all
        self.bar = np.array([240.0 / t["last"] * (t["meter"] / 4) if t["grid"] != "none" else 0.0 for t in T])      # seconds of a bar
        self.by_hand = [t["grid"] == "loose" for t in T]
        loose = np.array([N.LOOSE * (t["grid"] == "loose") + N.UNTRUSTED * (1 - t["trust"]) for t in T])
        self.hand = loose[:, None] + loose[None, :] + np.where(self.k != 1, N.COUNTED, 0)
        sides = self.beat[:, None].astype(int) + self.beat[None, :]
        self.offbase = np.where(sides == 2, N.CUT, np.where(sides == 1, N.FADES[1], N.FADES[2]))
        self.cuts = sides == 2
        self.estep = np.array([s["energy_in"] for s in self.songs])[None, :] - np.array([s["energy_out"] for s in self.songs])[:, None]
        self.energy = energy_cost(self.estep)
        self.off_tune = self._tuning()
        near = np.array([(a, b) for a in range(n) for b in range(n) if a != b] if near is None else list(near), int).reshape(-1, 2)
        self.pairs = near[:, 0], near[:, 1]
        self.slot = np.full((n, n), -1)                  # [from, to]: which of the pairs that is
        self.slot[self.pairs] = np.arange(len(near))
        self.style, self.apart = self._styles()
        self.outs, self.ins = ([s[end] for s in self.songs] for end in ("outs", "ins"))
        self.beats = [None if s["rows"] is None else (np.array(s["rows"]["stumble"]), np.array(s["rows"]["beat"])) for s in self.songs]
        self.most = max([1] + [len(r) for r in self.outs + self.ins])
        self.heard, self.tunes = [_heard(s) for s in self.songs], [clutter.tunes(s) for s in self.songs]
        self.regions = _regions(n, self.outs, self.most), _regions(n, self.ins, self.most)
        self._place()
        self.shaped, self._known, self._ends = {}, {}, {}
        for j in joins:
            i, k = self.at.get(int(j["a"])), self.at.get(int(j["b"]))
            if i is not None and k is not None and self.slot[i, k] >= 0 and (j.get("bars") or j.get("out") is not None and j.get("into") is not None):
                self._shape(i, k, j)

    def _tuning(self):
        """How far apart two songs' tuning is, in cents, where both were heard clearly."""
        from ..notes import STEADY
        c = np.array([s["tuning"]["cents"] if s["tuning"]["clarity"] >= STEADY else np.nan for s in self.songs])
        d = np.abs((c[None, :] - c[:, None] + 50) % 100 - 50)
        return np.nan_to_num(d, nan=0.0)

    def _styles(self):
        """Do two songs suit each other in style? A hint, never a wall: far apart takes two to agree, the sound (the least alike
        quarter of the collection's pairs), and the genre family or drums on one side only.
        -> ([from][to]: close, different, far, or None: not known; [from, to]: what that costs)"""
        S, n = [s.get("style") for s in self.songs], len(self.songs)
        E = [None if x is None else np.frombuffer(base64.b64decode(x["print"]), np.float16).astype(np.float32) for x in S]
        E = [None if e is None else e / (np.linalg.norm(e) + 1e-9) for e in E]
        out, apart, (none, some) = [[None] * n for _ in range(n)], np.zeros((n, n)), N.STYLE_DRUMS
        for a, b in zip(*(x.tolist() for x in self.pairs)):
            if E[a] is None or E[b] is None:
                continue
            far, close = S[a]["scale"]
            like, fa, fb = float(E[a] @ E[b]), S[a]["family"], S[b]["family"]
            da, db = self.songs[a]["outs"][0]["drums"], self.songs[b]["ins"][0]["drums"]
            other = bool(fa and fb and fa != fb) or min(da, db) < none and max(da, db) > some
            out[a][b] = "close" if like >= close else "far" if like <= far and other else "different"
            apart[a, b] = N.STYLE * (out[a][b] == "far")
        return out, apart

    def _costs(self, o, i, k, cuts, bar):
        """The costs of overlapping region(s) o with i (arrays that broadcast), on the beat and off it, [..., ds]. bar: the
        seconds of a bar of the first song."""
        no = np.where(o["there"] * i["there"] > 0, 0.0, np.inf) + np.where(o["loop"] * i["loop"] > 0, np.inf, 0.0)   # (one of them at a time)
        secs = np.minimum(o["bars"], i["bars"] * k) * bar
        weak = N.WEAK * (2 - o["good"] - i["good"])
        lev = N.LEVEL[1] * np.maximum(0, np.abs(o["level"] - i["level"]) - N.LEVEL[0])
        short = np.interp(secs, [x for x, _ in N.SHORT], [y for _, y in N.SHORT]) + o["loop"] + i["loop"] + np.where(o["loop"] > 0, N.LOOPED_OLD, 0.0)
        c = np.asarray(N.FIFTHS)[steps_apart(o["major"][..., None], i["major"][..., None] + DS).astype(int)]
        home = (((i["pc"] - o["pc"])[..., None] + DS) % 12 == 0) & (o["minor"] != i["minor"])[..., None]
        c = np.where(home, np.minimum(c, N.SAME_TONIC), c)
        sure = np.minimum(o["sure"], i["sure"])[..., None]
        bare = N.BARE + (1 - N.BARE) * np.minimum(o["harm"], i["harm"])[..., None]
        key = bare * (sure * c + (1 - sure) * N.UNSURE)
        over = no + weak + lev + N.VOICES * o["voice"] * i["voice"]
        return (over + short)[..., None] + key, np.where(cuts[..., None], (no + weak)[..., None] + N.CUT_KEY * key, over[..., None] + key), key

    def _at(self, a, b):
        """_costs of the songs a into the songs b, at every pair of their stretches -> three of [pair, places, ds]"""
        o, i = ({x: v[s][:, :, None] if side == 0 else v[s][:, None, :] for x, v in self.regions[side].items()} for side, s in enumerate((a, b)))
        got = self._costs(o, i, self.k[a, b][:, None, None], self.cuts[a, b][:, None, None], self.bar[a][:, None, None])
        shape = len(a), self.most, self.most, len(DS)
        return [np.broadcast_to(x, shape).reshape(len(a), -1, len(DS)) for x in got]

    def _place(self):
        n, (A, B) = len(self.songs), self.pairs
        self._listed = {}
        self.thin = self._thin(A, B)                              # [pair, places]: what a hole in the middle costs
        # [pair, places, ds]: what chords that rub cost, for the shifts the limits allow (no opinion on others)
        far = min(len(DS) // 2, 2 * int(self.semis.max(initial=0)))
        self.shifts = range(-DS[0] - far, -DS[0] + far + 1)
        # ... and [pair, places]: what a beat that stumbles costs. Each as long as the join would be, and held to HELD_BARS (_against)
        self.busy = [self._busy(A, B)]
        self.busy.append(self._busy(A, B, self.busy[0]))
        self.hold = [self._flow(A, B)]
        self.hold.append(self._flow(A, B, self.hold[0]))
        self._listed, hand = {}, np.array(self.by_hand, bool)
        self.on, self.off = np.full((n, n, len(DS)), np.inf), np.full((n, n, len(DS)), np.inf)
        self.which = np.zeros((n, n, len(DS)), int), np.zeros((n, n, len(DS)), int)
        extra = self.energy + self.apart + N.TUNING[1] * np.maximum(0, self.off_tune - N.TUNING[0]) / (50 - N.TUNING[0])
        for p in range(0, len(A), 2000):                          # (a part at a time: 200 songs at once would be gigabytes)
            a, b = A[p:p + 2000], B[p:p + 2000]
            on, off, key = self._at(a, b)
            on = on + self.thin[p:p + 2000, :, None]
            sing = (self.regions[0]["sung"][a][:, :, None] * self.regions[1]["sung"][b][:, None, :]).reshape(len(a), -1, 1) > 0
            held = sing | (key > N.AGAINST) | (hand[a] | hand[b])[:, None, None]
            on += np.where(held, *(self.hold[q][p:p + 2000, :, None] for q in (1, 0)))
            on[:, :, self.shifts] += np.where(held[:, :, self.shifts], *(self.busy[q][p:p + 2000] for q in (1, 0)))
            self.on[a, b] = np.where(self.matches[a, b][:, None], on.min(1) + (self.hand + extra)[a, b][:, None], np.inf)
            self.off[a, b] = off.min(1) + (self.offbase + self.energy + self.apart)[a, b][:, None]
            self.which[0][a, b], self.which[1][a, b] = on.argmin(1), off.argmin(1)

    def _shape(self, a, b, j):
        """One join on the bars you chose, or as long as you chose (bars alone: where it goes best at that length)."""
        A, B, on = self.songs[a], self.songs[b], bool(self.matches[a, b])
        bars, loop, first = j.get("bars") or 16, j.get("loop") or None, False
        if j.get("blend") == "loop" and loop is None and j.get("loop") is not False and on and bars >= 2 * N.LOOP_BARS[-1]:
            L, first = next(x for x in N.LOOP_BARS if bars % x == 0 and bars >= 2 * x), True      # (its first bars go round, wherever you put it: "from" is where that is)
            loop = {"side": "a", "bars": L, "times": bars // L}
        where = j.get("out") is not None and j.get("into") is not None
        if not where:
            if not on:
                return
            o, r = self._long_enough(a, b, bars)
            if loop is None and j.get("loop") is not False and (o["loop"] or r["loop"]) and min(o["bars"], r["bars"] * self.k[a, b]) >= bars:
                self._keep(a, b, o, r)            # (already that long, with a few bars going round)
                return
            j = dict(j, out=max(0, o["bar"] + o["natural"] - bars), into=r["bar"])
        if first:
            loop["from"] = int(j["out"])
        extra = loop["bars"] * (loop["times"] - 1) if loop and on else 0
        side = loop["side"] if extra else None
        o = stretch(A, j["out"], max(1, bars - (extra if side == "a" else 0)) if self.beat[a] else j.get("secs") or 16, "end")
        if on:
            g = float(lp(stretch(B, j["into"], bars, "start")["bpm"] / o["bpm"])) if self.limits.mode != "steady" else self.first[b] - self.last[a]
            self.k[a, b] = min((1.0, 2.0, 0.5), key=lambda k: abs(g + lp(k)))
            self.gap[a, b] = g + lp(self.k[a, b])
        nb = round(bars / float(self.k[a, b])) - (extra if side == "b" else 0)
        r = stretch(B, j["into"], max(1, nb) if self.beat[b] else j.get("secs") or 16, "start")
        if extra:
            x = o if side == "a" else r
            x.update(bars=x["bars"] + extra, loop={"from": int(loop["from"]), "bars": int(loop["bars"])})
        self._keep(a, b, o, r)

    def _keep(self, a, b, o, r):
        """The join a -> b on these two stretches and no others."""
        self.on[a, b], self.off[a, b], key, thin = self._price(a, b, o, r)
        self.shaped[a, b] = o, r, key, thin

    def _price(self, a, b, o, r):
        """What the join a -> b costs on these two stretches, [ds]: on the beat, off it, the keys, and what is guessed of its holes, its chords and
        its beat."""
        only = lambda x: {k: v[0, 0] for k, v in _regions(1, [[x]], 1).items()}
        on, off, key = self._costs(only(o), only(r), float(self.k[a, b]), self.cuts[a, b], self.bar[a])
        k = float(self.k[a, b])
        thin = self._dip(a, b, dict(out=o["bar"], into=r["bar"], bars=int(max(1, min(o["bars"], r["bars"] * k))), bars_b=int(r["bars"]), loop=None, swap="usual"), k) if self.matches[a, b] else None
        thin = float(thin_cost(thin["level"], thin["high"])) if thin else 0.0
        rubs = self._clutter(a, b, dict(out=o["bar"], into=r["bar"], bars=int(max(1, min(o["bars"], r["bars"] * k))), bars_b=int(r["bars"]), loop=None), k) if self.matches[a, b] else None
        flow = self._flows(a, b, dict(out=o["bar"], into=r["bar"], bars=int(max(1, min(o["bars"], r["bars"] * k))), bars_b=int(r["bars"]), loop=None), k) if self.matches[a, b] else (0.0,)
        thin = thin + flow[0] + (rubs[0] if rubs else np.zeros(len(DS)))
        tune = N.TUNING[1] * max(0, self.off_tune[a, b] - N.TUNING[0]) / (50 - N.TUNING[0])
        return (on + self.hand[a, b] + self.energy[a, b] + self.apart[a, b] + tune + thin if self.matches[a, b] else np.full(len(DS), np.inf),
                off + self.offbase[a, b] + self.energy[a, b] + self.apart[a, b], key, thin)

    def _long_enough(self, a, b, bars):
        """The two stretches that go best together among those at least so long, else the longest there are."""
        k, best, key = float(self.k[a, b]), None, self._keys(a, b)
        for w in range(self.most ** 2):
            i, j = divmod(w, self.most)
            if i >= len(self.outs[a]) or j >= len(self.ins[b]):
                continue
            o, r = self.outs[a][i], self.ins[b][j]
            if o["loop"] and r["loop"]:
                continue
            c = (-min(bars, o["bars"], r["bars"] * k), float(key[w, -DS[0]]) + N.WEAK * (2 - o["good"] - r["good"]), w)
            if best is None or c < best[0]:
                best = c, o, r
        return best[1], best[2]

    def _paces(self, a, b):
        """The tempos the two are matched at: at their usual ends, or on the bars you chose."""
        if self.limits.mode == "steady":
            return self.songs[a]["tempo"]["bpm"], self.songs[b]["tempo"]["bpm"]
        if (a, b) in self.shaped and self.matches[a, b]:
            return self.shaped[a, b][0]["bpm"], self.shaped[a, b][1]["bpm"]
        return self.songs[a]["tempo"]["last"], self.songs[b]["tempo"]["first"]

    # -------------------------------------------------------------- one join, in words

    def join(self, a, b, xa=0.0, xb=0.0, sa=0, sb=0, want=None, avoid=None):
        """Song a into song b as played: xa, xb how far each is moved for good (log percent), sa, sb its semitones.
        want: what you set yourself (bars, blend, bass, bpm), kept as it is where the limits let it. avoid: the blend of the join
        before: an effect is not suggested twice running.
        -> the join as the page and the timeline read it"""
        want, ds = want or {}, int(sb - sa) - int(DS[0])
        k, (pa, pb) = float(self.k[a, b]), self._paces(a, b)
        ma, mb, lean, over = self._meet(a, b, xa, xb, want)
        can = bool(self.matches[a, b] and np.isfinite(lean))
        first = self._as(a, b, ds, lean, want, "slow" if can else "fade", can)
        T = [self.songs[i]["tempo"]["trust"] for i in (a, b)]
        taken = parts.there(self.songs[a], self.songs[b])
        facts = dict(old=bool(self.beat[a]), new=bool(self.beat[b]), meets=can, trust=min(T), sing=first["sing"], by_hand=self.by_hand[a] or self.by_hand[b],
                     clash=first["ck"] > N.AGAINST or first["cc"] >= N.CLUTTER_SAID, strong=self._all_through(first, ds), jump=abs(float(self.estep[a, b])) > N.JUMP,
                     parts=taken, **(self._chances(a, b, first, ds) if taken else {}))
        styles = choose.styles(facts)
        if styles[0][0] == avoid and avoid in ("echo", "cut") and styles[1][0] != "fade":
            styles[:2] = styles[1::-1]
        filt = self._as(a, b, ds, lean, want, "filter", can) if can and "filter" in dict(styles) else None
        if styles[0][0] == "filter" and filt["cth"] >= max(N.THIN_SAID, first["cth"]):       # (it leaves thin songs hollow in the middle)
            styles = [("slow", "the filter sweep would leave the middle hollow"), *(x for x in styles if x[0] != "slow")]
        cant = {} if taken else {x: "both songs have to be prepared for it" for x in N.STEMS if x not in N.WHOLE}
        if not can:
            cant.update({x: "their beats would have to meet for it" for x in (*N.BLENDS, *N.STEMS, "xfade", "filter") if x not in cant and x != "quiet"})
        blend = want.get("blend") if want.get("blend") in OFF_BEAT or can or want.get("blend") == "quiet" else None
        refused = want.get("blend") if want.get("blend") in cant else None
        blend = styles[0][0] if refused or not blend else blend
        want = {x: v for x, v in want.items() if x not in ("take", "deck")} if refused else want      # (they were another kind's)
        if blend not in [x for x, _ in styles]:
            styles.append((blend, choose.PLAIN.get(blend, "one down as the other comes up")))
        every = {x: first if x == "slow" and can else filt if x == "filter" and can else self._as(a, b, ds, lean, want, x, can) for x, _ in styles if x != blend}
        J = every[blend] = self._as(a, b, ds, lean, dict(want, own=True), blend, can)
        o, r, place, on, total, dip, ck, cc, cth, rubs = (J[x] for x in ("o", "r", "place", "on", "total", "dip", "ck", "cc", "cth", "rubs"))
        ka, kb = moved(o["key"], sa), moved(r["key"], sb)
        far = int(steps_apart(ka["major"], kb["major"])) if ka and kb else 0
        ce, cs = float(self.energy[a, b]), float(self.apart[a, b])
        ctu = float(N.TUNING[1] * max(0, self.off_tune[a, b] - N.TUNING[0]) / (50 - N.TUNING[0])) if on else 0.0
        ck *= 1 if on or not self.cuts[a, b] else N.CUT_KEY
        moves = want.get("moves") if not over else None
        if blend == "drop" and not want.get("bpm") and not want.get("moves"):      # (it lands at its own speed)
            ma, mb, _, late = self._meet(a, b, xa, xb, dict(want, moves="a"))
            moves = None if late else "a"
        ct = J["base"]
        why = [dict(what="tempo", cost=ct, say=self._say_tempo(a, b, ma, mb, xa, xb, k, on, blend)),
               dict(what="key", cost=ck, say=_say_key(ka, kb, far, min(o["harmony"], r["harmony"]), on or not self.cuts[a, b])),
               dict(what="place", cost=max(0.0, total - ct - ck - ce - ctu - cs - (cth if cth >= N.THIN_SAID else 0.0) - (cc if cc >= N.CLUTTER_SAID else 0.0)
                                               - (J["hold"] if J["hold"] >= N.HOLD_SAID else 0.0)),
                    say=_say_place(o, r, place, on, blend, J["sing"])),
               dict(what="energy", cost=ce, say=_say_energy(float(self.estep[a, b])))]
        if ctu > 0.02:
            why.append(dict(what="tuning", cost=ctu, say=f"tuned {self.off_tune[a, b]:.0f} cents apart, which sounds sour over long chords"))
        if cth >= N.THIN_SAID:
            why.append(dict(what="thin", cost=cth, say=_say_thin(dip)))
        if J["hold"] >= N.HOLD_SAID:
            why.append(dict(what="beat", cost=J["hold"], say=_say_hold(*J["whose"], place["swap"] or place["bars"] / 2)))
        if cc >= N.CLUTTER_SAID:
            why.append(dict(what="clutter", cost=cc, say=_say_clutter(clutter.where(rubs[1][ds]), place["bars"])))
        if cs:
            why.append(dict(what="style", cost=cs, say="the styles are far apart"))
        if refused:
            why.append(dict(what="limit", cost=0.0, say=f"the one you chose can't be made: {cant[refused]}"))
        if J["told"]:
            why.append(dict(what="bass", cost=0.0, say=J["told"]))
        if over and not want.get("bpm"):
            why.append(dict(what="limit", cost=0.0, say=f"the {'first' if want['moves'] == 'a' else 'second'} can't go all the way to the other's tempo inside its limit, so they meet halfway instead"))
        elif over:
            why.append(dict(what="limit", cost=0.0, say=f"{float(want['bpm']):.1f} bpm would take one of them past its limit, so they meet halfway instead"))
        for x in why:
            x["cost"] = round(x["cost"], 3)
            x["size"] = "small" if x["what"] in ("bass", "limit") else size(x["cost"], N.SIZES)      # (facts, not faults)
        why.sort(key=lambda x: -x["cost"])
        played = lambda m: float(np.exp(m / 100))
        own, taken = J["own"], bool(place["hand"])
        take = int(own.get("take") or 0) if blend not in desk.ONE_WAY else 0
        deck = {x: m for x, m in (own.get("deck") or {}).items() if x in desk.controls(blend, taken)}
        return dict(a=self.ids[a], b=self.ids[b], on=on, word=J["word"], chosen=want.get("blend") is not None and not refused, cost=round(total, 3), blend=blend,
                    bass=J["bass"], take=take, deck=deck or None, controls=list(desk.controls(blend, taken)), takes=blend not in desk.ONE_WAY, does=desk.say(blend, take, taken),
                    style=self.style[a][b], dip=dip, clutter=clutter.where(rubs[1][ds], rubs[2]) if rubs else None, **place, count=k if on else 1.0,
                    glide=int(want["glide"]) if on and want.get("glide") is not None else None, moves=(moves or "both") if on else None, cant=cant,
                    styles=[dict(blend=x, bars=every[x]["place"]["bars"], word=every[x]["word"], say=say) for x, say in styles],
                    tempo=dict(a=round(pa * played(xa), 2) if self.beat[a] else None,
                               b=round(pb * played(xb), 2) if self.beat[b] else None,
                               meet=round(pa * played(ma), 2) if on else None,
                               change_a=round(pct(ma), 2) if on else 0.0, change_b=round(pct(mb), 2) if on else 0.0,
                               pitch=None if not on else "follows" if max(abs(ma), abs(mb)) <= N.FOLLOWS else "held"),
                    keys=dict(a=ka and ka["name"], b=kb and kb["name"], unsure=bool(not ka or not kb or min(ka["sure"], kb["sure"]) < N.UNCLEAR)),
                    voices=dict(a=o["voice"], b=r["voice"]), why=why)

    @staticmethod
    def _all_through(J, ds):
        """Do the two sing, or clash, all the way through this join?"""
        sung, key, share = N.ALL_THROUGH
        return min(J["o"]["voice"] or 0, J["r"]["voice"] or 0) >= sung or bool(J["ck"] >= key and J["rubs"] and np.mean(J["rubs"][1][ds] >= N.RUB_HEARD) >= share)

    def _meet(self, a, b, xa, xb, want):
        """(this song's change at the join, the next one's, the cost, whether the tempo you set was past a limit)"""
        gap = float(self.gap[a, b])
        ma, mb, lean = (float(v) for v in meet(gap, xa, xb, self.cap_out[a], self.cap_in[b]))
        if not want.get("bpm") and want.get("moves") in ("a", "b") and self.matches[a, b] and np.isfinite(lean):      # (one of them does all of it)
            m = gap + xb if want["moves"] == "a" else xa
            if abs(m) <= self.cap_out[a] and abs(m - gap) <= self.cap_in[b]:
                return m, m - gap, float(bend(m - xa) + bend(m - gap - xb)), False
            return ma, mb, lean, True
        if not want.get("bpm") or not self.matches[a, b]:
            return ma, mb, lean, False
        m = float(lp(want["bpm"])) - float(lp(self._paces(a, b)[0]))              # (a meeting tempo you set: it stands, inside the limits)
        m -= 100 * np.log(2) * round(m / (100 * np.log(2)))
        if abs(m) <= self.cap_out[a] and abs(m - gap) <= self.cap_in[b]:
            return m, m - gap, float(bend(m - xa) + bend(m - gap - xb)), False
        return ma, mb, lean, True

    def _keys(self, a, b):
        """[places, ds]: what the keys cost in one join, at every pair of stretches."""
        if (a, b) not in self._known:
            self._known[a, b] = self._at(np.array([a]), np.array([b]))[2][0]
        return self._known[a, b]

    def _as(self, a, b, ds, lean, want, blend, can):
        """The join a -> b with this blend: where it lies and what it costs. want: what you set of its place (own: its bass too).
        -> dict(o, r: the stretches; place; on; total; dip; rubs, _clutter()'s; ck, cc, cth: what keys, chords and a hole cost; sing; bass; told)"""
        on, k, shaped = can and blend not in ON_A_LINE, float(self.k[a, b]), (a, b) in self.shaped
        spot = None if shaped and want.get("out") is not None else self._spot(a, b, ds, blend, want, k, on)
        costs = float(self.on[a, b, ds]), float(self.off[a, b, ds])
        if spot:
            shaped = blend == "drop"
            o, r = spot
            *costs, key, guess = (float(x[ds]) for x in self._price(a, b, o, r))
            ck = key
        elif shaped:
            o, r, key, guess = self.shaped[a, b]
            ck, guess = float(key[ds]), float(guess[ds])
        else:
            w = int(self.which[0 if on else 1][a, b, ds])
            o, r = self.outs[a][w // self.most], self.ins[b][w % self.most]
            ck, slot = float(self._keys(a, b)[w, ds]), self.slot[a, b]
            q = int(min(o["voice"] or 0, r["voice"] or 0) > N.SINGING or ck > N.AGAINST or self.by_hand[a] or self.by_hand[b])
            guess = float(self.thin[slot, w] + self.hold[q][slot, w]) + (float(self.busy[q][slot, w, ds - self.shifts[0]]) if ds in self.shifts else 0.0)
        total = costs[0] + lean if on else costs[1]
        base = lean + float(self.hand[a, b]) if on else N.FREELY[blend] if can else float(self.offbase[a, b])
        total += 0.0 if on else base - float(self.offbase[a, b])      # (what the beats cost: nothing is held against a blend that needs none)
        sing = min(o["voice"] or 0, r["voice"] or 0) > N.SINGING
        taken = blend in N.STEMS and parts.there(self.songs[a], self.songs[b]) and (on or blend == "quiet")
        place = self._bars(a, o, r, k, on, blend, (sing or ck > N.AGAINST) and not taken or self.by_hand[a] or self.by_hand[b], want, shaped)
        place.update(out_s=self.songs[a]["bars"][place["out"]] if on else place["out_s"], into_s=r["start"])
        own = want if want.get("own") else {}
        bass = bool(own.get("bass", on and (blend in N.BLENDS or blend == "xfade" or taken)))
        place["swap"], told = self._swap(a, b, place, k, own) if on and bass and not taken else (None, None)
        place.update(hand=None, bridge=None, voice=None, music=None, drums=None, mute=None, who=None, ways=None, one=None)
        if taken:
            told = self._take(a, b, ds, place, k, blend, own, ck)
            off_ = 1 - (N.CUT_KEY + (1 - N.CUT_KEY) * (0 if not on else parts.pitched(place["hand"], place["bars"])))
            total -= ck * off_ + (N.VOICES * (o["voice"] or 0) * (r["voice"] or 0)) + (self._too_short(o, r, k, a) if blend == "drop" and on else 0.0)
            ck, sing, total = ck * (1 - off_), False, max(0.0, total)
        dip, rubs = (self._dip(a, b, place, k, blend), self._clutter(a, b, place, k, blend)) if on else (None, None)
        # (the place is final now: what was reckoned for all of them, exactly)
        dip = None if taken and (blend == "quiet" or place["hand"].get("bare") or place["mute"]) else dip      # (there it is what was asked for)
        cth, cc = float(thin_cost(dip["level"], dip["high"])) if dip else 0.0, float(rubs[0][ds]) if rubs else 0.0
        hold, whose = self._flows(a, b, place, k, blend) if on else (0.0, None)
        total += cth + cc + hold - guess if on else 0.0
        return dict(o=o, r=r, base=base, word=word(total, not can), place=place, on=on, total=total, hold=hold, whose=whose, dip=dip, rubs=rubs, ck=ck, cc=cc, cth=cth, sing=sing, bass=bass, told=told, own=own)

    def _thin(self, A, B):
        """[pair, places]: what the hole in the middle of the joins A into B would cost on the beat, at every pair of stretches."""
        K, cost = self.most, np.zeros((len(A), self.most ** 2))
        for pair, place, m, c, (olds, x), (news, y) in self._places(A, B, [h is not None for h in self.heard]):
            old, new = band_gains("slow", m, after=N.DIP_AFTER)
            kept = band_gains("slow", m, None, N.DIP_AFTER)
            went = [_going(self.heard[s // K], self.outs[s // K][s % K], m) for s in olds]
            came = [_coming(self.heard[s // K], self.ins[s // K][s % K], m, c) for s in news]
            P, before = np.stack([w[0] for w in went]), np.array([w[1] for w in went])
            Q, after, deep = np.stack([w[0] for w in came]), np.array([w[1] for w in came]), np.array([w[2] for w in came])
            G, L = P * old, P * kept[0]
            H = np.where(deep[:, None, None], Q * new, Q * kept[1])
            X, Y = [[G.sum(2), L.sum(2)], [G[:, :, 2], L[:, :, 2]]], [H.sum(2), H[:, :, 2]]
            for part in range(0, len(pair), 20000):
                s, u, v = slice(part, part + 20000), x[part:part + 20000], y[part:part + 20000]
                dips = [worst_dip(_db(np.where(deep[v][:, None], X[q][0][u], X[q][1][u]) + Y[q][v]), before[u, q], after[v, q])[0] for q in (0, 1)]
                cost[pair[s], place[s]] = thin_cost(*dips)
        return cost

    def _places(self, A, B, known, held=False):
        """The joins A into B that can be on the beat, at every pair of stretches, those of one length together: (which pair, which
        place, bars, count, (the old songs' stretches, song * most + stretch; which of them each is), (the new songs')).
        held: only those longer than HELD_BARS, held to that."""
        key = tuple(known), held                                   # (asked for the holes, the chords and the beat: worked out once)
        if key not in self._listed:
            self._listed[key] = list(self._list(A, B, np.array(known, bool), held))
        return self._listed[key]

    def _list(self, A, B, known, held):
        K, (O, R) = self.most, self.regions
        want = np.array([min(long_bars(b), N.LONG_BARS[1]) if b else 0 for b in self.bar])
        ok = np.flatnonzero(self.matches[A, B] & known[A] & known[B] & (np.abs(self.gap[A, B]) <= self.cap_out[A] + self.cap_in[B] + 2 * N.FREE)) if len(A) else ()
        if not len(ok):
            return
        a, b, k = A[ok], B[ok], self.k[A[ok], B[ok]]
        there = (O["there"][a][:, :, None] * R["there"][b][:, None, :] > 0) & ~((O["loop"][a][:, :, None] > 0) & (R["loop"][b][:, None, :] > 0))
        long_ = np.maximum(1, np.minimum(np.minimum(O["bars"][a][:, :, None], R["bars"][b][:, None, :] * k[:, None, None]), want[a][:, None, None])).astype(int)
        if held:
            there, long_ = there & (long_ > N.HELD_BARS), np.minimum(long_, N.HELD_BARS)
        p, i, j = np.nonzero(there)
        if not len(p):
            return
        kinds, kind = _which(long_[p, i, j] * 8 + (2 * k[p]).astype(int))
        for n, (m, c) in enumerate((int(v) // 8, int(v) % 8 / 2) for v in kinds):
            at = np.flatnonzero(kind == n)
            yield ok[p[at]], i[at] * K + j[at], m, c, _which(a[p[at]] * K + i[at]), _which(b[p[at]] * K + j[at])

    def _busy(self, A, B, free=None):
        """[pair, places, shifts]: what the chords of the joins A into B cost where they rub, on the beat, at every pair of stretches.
        free: that, for the joins held to HELD_BARS."""
        K, cost = self.most, np.zeros((len(A), self.most ** 2, len(self.shifts)), np.float32) if free is None else free.copy()
        for pair, place, m, c, (olds, x), (news, y) in self._places(A, B, [t is not None for t in self.tunes], free is not None):
            old, new = (g[:, 1] for g in band_gains("slow", m))
            went = [np.stack(v) for v in zip(*(clutter.bars_of(self.tunes[s // K], _out_bars(self.outs[s // K][s % K], m)) for s in olds))]
            came = [np.stack(v) for v in zip(*(clutter.bars_of(self.tunes[s // K], _in_bars(self.ins[s // K][s % K], m, c)) for s in news))]
            turned = [clutter.up(came[0], int(DS[d])) for d in self.shifts]
            for part in range(0, len(pair), 20000):
                s, u, v = slice(part, part + 20000), x[part:part + 20000], y[part:part + 20000]
                both = clutter.together([w[u] for w in went], [w[v] for w in came], old, new)
                for n, chord in enumerate(turned):
                    cost[pair[s], place[s], n] = clutter.cost(clutter.worst(clutter.CLASH[went[0][u], chord[v]] * both))
        return cost

    def _flow(self, A, B, free=None):
        """[pair, places]: what a beat that stumbles as it carries the joins A into B costs. free: that, for the joins held to HELD_BARS."""
        K, cost = self.most, np.zeros((len(A), self.most ** 2)) if free is None else free.copy()
        for pair, place, m, c, (olds, x), (news, y) in self._places(A, B, [t is not None for t in self.beats], free is not None):
            old, new = (g[:, 1] for g in band_gains("slow", m, after=N.HOLD_AFTER))
            outs = [_out_bars(self.outs[s // K][s % K], m) for s in olds]
            went = [np.stack(v) for v in zip(*(_beat_at(self.beats[s // K], b, N.HOLD_AFTER) for s, b in zip(olds, outs)))]
            came = [np.stack(v) for v in zip(*(_beat_at(self.beats[s // K], _in_bars(self.ins[s // K][s % K], m + N.HOLD_AFTER, c)) for s in news))]
            for part in range(0, len(pair), 20000):
                s, u, v = slice(part, part + 20000), x[part:part + 20000], y[part:part + 20000]
                cost[pair[s], place[s]] = steady.cost(steady.worst(steady.heard([w[u] for w in went], [w[v] for w in came], old, new)[0])[0])
        return cost

    def _flows(self, a, b, p, k, blend="slow"):
        """One join's -> (what it costs that the beat stumbles, (whose, the first bar of it))"""
        n, loop = int(p["bars"]), p.get("loop")
        go, come = (loop if loop and loop["side"] == s else None for s in "ab")
        x = _beat_at(self.beats[a], _out_bars(dict(bar=p["out"], bars=n, natural=n, loop=go), n), N.HOLD_AFTER)
        y = _beat_at(self.beats[b], _in_bars(dict(bar=p["into"], bars=p["bars_b"], natural=p["bars_b"], loop=come), n + N.HOLD_AFTER, k))
        s, whose = steady.heard(x, y, *(g[:, 1 if not p.get("hand") else 2] for g in self._through(blend, p, n, N.HOLD_AFTER)))
        most, at = steady.worst(s)
        at = int(at)
        new = float((whose * s)[at:at + N.HOLD_BARS].sum()) > 0.5 * float(s[at:at + N.HOLD_BARS].sum())
        return float(steady.cost(most)), ("b" if new else "a", at)

    def _clutter(self, a, b, p, k, blend="slow"):
        """One join's -> (what chords that rub cost, [ds]; every bar's rub, [ds, bars]; every bar's two tunes at once, [bars]), or None: not known."""
        if self.tunes[a] is None or self.tunes[b] is None:
            return None
        n, loop = int(p["bars"]), p.get("loop")
        go, come = (loop if loop and loop["side"] == s else None for s in "ab")
        X = clutter.bars_of(self.tunes[a], _out_bars(dict(bar=p["out"], bars=n, natural=n, loop=go), n))
        Y = clutter.bars_of(self.tunes[b], _in_bars(dict(bar=p["into"], bars=p["bars_b"], natural=p["bars_b"], loop=come), n, k))
        both = clutter.together(X, Y, *(g[:, 1] for g in self._through(blend, p, n)))
        rubs = np.stack([clutter.rub(X, Y, int(d)) for d in DS]) * both
        return clutter.cost(clutter.worst(rubs)), rubs, clutter.tunes_at_once(X, Y) * both * (not p.get("hand"))

    def _dip(self, a, b, p, k, blend="slow"):
        """How thin one join gets, reckoned bar by bar -> dict(level, high: dB under the songs either side, for DIP_BARS bars or
        more; bar: where, counted from the start of the overlap; who: a or b, the one that is quiet there, or None), or None
        where the songs' bars aren't known that well."""
        X, Y = self.heard[a], self.heard[b]
        if X is None or Y is None:
            return None
        n, loop = int(p["bars"]), p.get("loop")
        go, come = (loop if loop and loop["side"] == s else None for s in "ab")
        P, before = _going(X, dict(bar=p["out"], bars=n, natural=n, loop=go), n)
        Q, after, _ = _coming(Y, dict(bar=p["into"], bars=p["bars_b"], natural=p["bars_b"], loop=come), n, k)
        old, new = self._through(blend, p, n, N.DIP_AFTER, p.get("swap", "usual"))
        A, B = P * old, Q * new
        level, at = worst_dip(_db(A.sum(1) + B.sum(1)), np.array(before[0]), np.array(after[0]))
        high, at2 = worst_dip(_db(A[:, 2] + B[:, 2]), np.array(before[1]), np.array(after[1]))
        i, q = (int(at), 0) if np.interp(level, *zip(*N.THIN)) >= np.interp(high, *zip(*N.THIN_HIGH)) else (int(at2), 1)
        quiet = [float(_db(Z[i].sum() if not q else Z[i, 2])) for Z in (P, Q)]
        under = [before[q] - quiet[0], after[q] - quiet[1]]
        # (past the bass change the new song carries it, before that the old one)
        side = "b" if i >= swap_bar(n) - 1 else "a"
        who = side if under["ab".index(side)] > N.QUIET else "b" if under[1] > N.QUIET else None
        return dict(level=round(float(level), 1), high=round(float(high), 1), bar=i, who=who, highs=bool(q))

    @staticmethod
    def _through(blend, p, n, after=0, swap="usual"):
        """What gets through of each song's lows, mids and highs, bar by bar: blends.band_gains(), or by the parts it is made of."""
        return parts.band_gains(p["hand"], n, after) if p.get("hand") else band_gains(blend, n, swap, after)

    # -------------------------------------------------------------- joins made of the songs' parts (parts.py), and places for them (places.py)

    def _found(self, i, end):
        """What there is at one end of a song: dict(drops, quiet)."""
        if (i, end) not in self._ends:
            f = self.songs[i]
            self._ends[i, end] = dict(drops=places.drops(f, end), quiet=places.quiet(f, end))
        return self._ends[i, end]

    def _chances(self, a, b, first, ds):
        """For choose.styles(): drop (a build in the first, a drop in the second, and that one not slower), quiet (the first's drums are gone for a
        while), round (its bars can go round), bridge (chords of the second fit where the two songs' don't)."""
        A, p, can = self.songs[a], first["place"], first["on"]
        return dict(drop=bool(can and self._found(a, "out")["drops"] and self._found(b, "in")["drops"] and self.gap[a, b] >= -0.5), quiet=bool(self._found(a, "out")["quiet"]),
                    round=bool(can and any(places.rounds(A, n, True) is not None for n in N.LOOP_BARS)), bridge=bool(can and p["bars"] and self._bridge(a, b, ds, p, float(self.k[a, b]))))

    def _spot(self, a, b, ds, blend, want, k, on):
        """The two stretches a blend that needs a place of its own goes over, or None: where the others do."""
        if blend not in ("drop", "loop", "quiet") or self.songs[a]["rows"] is None or self.songs[b]["rows"] is None:
            return None
        A, B, taken = self.songs[a], self.songs[b], parts.there(self.songs[a], self.songs[b])
        w = int(self.which[0 if on else 1][a, b, ds])
        o, r = self.outs[a][w // self.most], self.ins[b][w % self.most]
        flat = lambda x, rs: x if not x["loop"] else next((y for y in rs if not y["loop"]), x)       # (no bars that go round already)
        o, r = flat(o, self.outs[a]), flat(r, self.ins[b])
        if blend == "drop":
            if not on:
                return None
            d, e = (next((x for x, _ in self._found(i, end)["drops"]), None) or places.full(self.songs[i], end) for i, end in ((a, "out"), (b, "in")))
            if d is None or e is None:
                return None
            n = int(min(want.get("bars") or N.LENGTH["drop"], d, e * k))
            m = max(1, int(round(n / k)))
            return (stretch(A, d - n, n, "end"), stretch(B, e - m, m, "start")) if n >= 1 else None
        if blend == "loop":
            n = int(want.get("bars") or N.LENGTH["loop"])
            for L in N.LOOP_BARS:
                at = places.rounds(A, L, taken) if on and n % L == 0 and n > L else None
                if at is not None:
                    n = min(n, max(L, int(r["bars"] * k) // L * L))
                    x = stretch(A, at, L, "end")
                    return dict(x, bars=n, loop={"from": at, "bars": L} if n > L else None), r
            return None
        got = next((q for q in self._found(a, "out")["quiet"]), None)
        n = int(want.get("bars") or N.LENGTH["quiet"])
        return (stretch(A, got[0], min(got[1], n), "end"), r) if got and min(got[1], n) >= 8 else None

    def _take(self, a, b, ds, p, k, blend, own, ck):
        """The bars each part of a join changes on, into its place. -> what to say of it, or None"""
        n, mute = p["bars"], [x for x in parts.MUTES if x in (own.get("mute") or ())]
        p["mute"] = mute or None
        if not n:                                              # (off the beat: shares of it, not bars)
            p["hand"] = parts.lines(blend, None, mute=mute, take=own.get("take") or 0)
            return None
        A, B = (self.songs[i]["rows"]["voice"] for i in (a, b))
        loop = lambda s: p["loop"] if p["loop"] and p["loop"]["side"] == s else None
        sung = None
        if A is not None and B is not None:
            at = lambda V, i: V[i] if 0 <= i < len(V) else 0.0
            old, new = played(p["out"], n, loop("a")), played(p["into"], p["bars_b"], loop("b"))
            sung = [at(A, i) for i in old] + [0.0], [at(B, new[min(len(new) - 1, int(i / k))]) for i in range(n)] + [0.0]
        yours = {x: own.get("swap" if x == "bass" else x) for x in parts.PARTS}
        if blend == "stems":
            return self._share_out(a, b, ds, p, k, own, yours, ck)
        if blend == "chords" and "b music" not in mute:
            p["bridge"] = self._bridge(a, b, ds, p, k, True)
        p["hand"] = parts.lines(blend, n, ck > N.AGAINST, sung, yours, mute, own.get("take") or 0)
        self._known_by(p)
        if blend == "drop" and not (self._found(a, "out")["drops"] and self._found(b, "in")["drops"]):
            return "no build and drop were found in both, so it changes on a phrase line: put it where you hear them"
        if blend == "loop" and not p["loop"]:
            return "no bars of the first were found that go round well there, so it plays on"
        return None

    @staticmethod
    def _known_by(p):
        """The one bar each part's change is known by, into the join's place."""
        p.update(swap=parts.at(p["hand"]["bass"]), **{x: parts.at(p["hand"][x]) for x in ("voice", "music", "drums")})

    def _share_out(self, a, b, ds, p, k, own, yours, ck):
        """Whose voice, music, bass and drums are heard in the middle (ways.py): yours, or the best there is, into the join's place. -> what to say of it, or None"""
        n, went = p["bars"], []
        for i, at, r, loop in ((a, p["out"], 1.0, "a"), (b, p["into"], k, "b")):
            R, T, m = self.songs[i]["rows"], self.tunes[i], int(np.ceil(n / r))
            bars = played(at, m, p["loop"] if p["loop"] and p["loop"]["side"] == loop else None)
            bars += [bars[-1] + 1 + x for x in range(int(np.ceil(ways.AFTER / r)) + 1)]      # (and on from there: the bass has to land on something)
            bars = [bars[int(x / r)] for x in range(n + ways.AFTER)]
            row = lambda key, usual: np.array([R[key][x] if 0 <= x < len(R[key]) else 0.0 for x in bars], float) if R and R.get(key) is not None else np.full(len(bars), usual)
            tune = clutter.bars_of(T, bars) if T is not None and len(T["chord"]) else None
            loud = np.ones(len(bars)) if tune is None else np.clip(np.sqrt(tune[1] / max(1e-9, np.percentile(T["mid"], 90))), 0, 1)
            went.append((dict(voice=row("voice", 0.0), music=loud, bass=row("deep", 1.0), drums=row("drums", 1.0)), tune))
        (old, x), (new, y) = went
        rub = clutter.rub(x, y, int(DS[ds])) if x is not None and y is not None else np.zeros(n + ways.AFTER)
        clash, asked = float(rub[:n].mean()) > N.WAYS["clash"] or ck > N.AGAINST, own.get("who") == ways.ONE
        got = ways.ways((old, new), rub, n, clash, None if asked else own.get("who"))
        one = ways.one((old, new), n, clash, yours if asked else None)
        p["one"] = one if isinstance(one, str) else None       # (why it can't be, or None: it can)
        if asked and not p["one"]:
            p.update(who=ways.ONE, ways=[w["who"] for w in got], hand=one)
            self._known_by(p)
            return None
        it = next((w for w in got if w["who"] == own.get("who")), got[0])
        p.update(who=it["who"], ways=[w["who"] for w in got], hand=ways.lines(it["who"], it["at"], n, yours))
        self._known_by(p)
        if p["hand"].get("bare"):
            x = int(round(p["hand"]["bare"][1] - p["hand"]["bare"][0]))
            return f"the music of both is out for {x} bar{'' if x == 1 else 's'}: voice, bass and drums carry it over"
        return f"one part at a time can't be done here: {p['one']}" if asked else None

    def clashes(self, a, b, ds, p, k):
        """Is the music of the two better not heard at once in this join, over many bars? By their keys or by their chords, bar by bar. -> (that, what the chords cost)"""
        only = lambda x: {i: v[0, 0] for i, v in _regions(1, [[x]], 1).items()}
        o, r = stretch(self.songs[a], p["out"], p["bars"], "end"), stretch(self.songs[b], p["into"], p["bars_b"], "start")
        ck = float(self._costs(only(o), only(r), k, self.cuts[a, b], self.bar[a])[2][ds])
        rubs = self._clutter(a, b, p, k)
        cost = float(rubs[0][ds]) if rubs else 0.0
        return ck > N.AGAINST or cost >= N.CLUTTER_SAID, cost

    def _bridge(self, a, b, ds, p, k, any_=False):
        """The bars of the second song whose chords go best under the first where the two overlap: dict(from, bars), or None: none do, or none are needed.
        any_: the best there are, whatever they are like."""
        X, Y = self.tunes[a], self.tunes[b]
        if X is None or Y is None:
            return None
        n, m = int(p["bars"]), N.ROUND_BARS
        loop = p["loop"] if p["loop"] and p["loop"]["side"] == "a" else None
        old = clutter.bars_of(X, played(p["out"], n, loop))[0]
        heard, best = old[:max(1, 3 * n // 4)], None           # (its voice and bass are there so long)
        for s in range(p["into"], min(len(Y["chord"]) - m, p["into"] + 64) + 1, 1 if n < 8 else 4):
            chord, mid = Y["chord"][s:s + m], Y["mid"][s:s + m]
            if (chord == clutter.NONE).any() or mid.min() < 0.25 * np.median(Y["mid"]):
                continue
            rubs = float(clutter.CLASH[heard, clutter.up(chord, int(DS[ds]))[(np.arange(len(heard)) / k).astype(int) % m]].mean())
            if best is None or rubs < best[0] - 1e-6:
                best = rubs, s
        if best is None:
            return None
        lie = float(clutter.CLASH[heard, clutter.up(clutter.bars_of(Y, [p["into"] + int(i / k) for i in range(len(heard))])[0], int(DS[ds]))].mean())
        return {"from": int(best[1]), "bars": m} if any_ or best[0] <= N.ROUND_FITS[0] and best[0] <= lie - N.ROUND_FITS[1] else None

    def _too_short(self, o, r, k, a):
        """What was held against a short overlap, where there is none to hear."""
        return float(np.interp(min(o["bars"], r["bars"] * k) * self.bar[a], [x for x, _ in N.SHORT], [y for _, y in N.SHORT]))

    def _swap(self, a, b, p, k, want):
        """The bar of the overlap on which the bass has changed hands (None: it doesn't: the old song's leaves with it), and what
        to say where that isn't the usual phrase line. A swap to a song that has no bass yet leaves a hole."""
        n, usual = p["bars"], swap_bar(p["bars"])
        if "swap" in want:
            return want["swap"] if want["swap"] is None else min(n, max(0, want["swap"])), None
        A, B = (self.songs[i]["rows"].get("deep") for i in (a, b))
        if A is None or B is None:
            return usual, None
        loop = lambda side: p["loop"] if p["loop"] and p["loop"]["side"] == side else None
        old = [A[i] for i in played(p["out"], n, loop("a")) if i < len(A)]
        new = [B[i] for i in played(p["into"], p["bars_b"], loop("b")) if i < len(B)]
        near = lambda x, at: sum(x[int(at):int(at) + 4]) * 2 > len(x[int(at):int(at) + 4])       # (in most of the 4 bars from there)
        lines = [x for x in range(0, n, N.PHRASE)] + ([usual] if usual % N.PHRASE else [])
        has = [x for x in sorted(lines) if near(new, x / k)]
        gone = next((x for x in sorted(lines) if x <= usual and not any(near(old, y) for y in lines if x <= y <= usual)), None)      # (none from there on)
        if not has:
            return (usual, None) if gone is not None else (None, "the second has no bass there, so the first's leaves with it")
        if gone is not None and gone < usual:
            at = next((x for x in has if x >= gone), usual)
            if at < usual:
                return at, "the first has no bass there, so the second brings its own" + (f" from bar {at + 1}" if at else " from the start")
        at = next((x for x in has if x >= usual), None)
        if at is None:                                  # (it had some, and has none where it should take over)
            return None, "the second has no bass there, so the first's leaves with it"
        return at, None if at == usual else f"the second has no bass until bar {at + 1} of the overlap, so the first keeps its own that long"

    def _bars(self, a, o, r, k, on, blend, against, want, yours):
        """Where the overlap lies. out, into: the bar of each song it starts at; bars, bars_b: how long, in bars of each as they
        are heard; loop: the bars of one of them that go round to make it that long (times: how often they are played in all)."""
        bars = want.get("bars")
        if not on:
            yours = yours and want.get("out") is not None
            secs = 0.0 if blend in ("cut", "echo") else round(min(o["end"] - o["start"], r["end"] - r["start"], N.FADE_S[1]), 2)
            out = o["start"] if yours else o["end"] - secs
            bar = o["bar"] if yours or o["bar"] is None else int(o["bar"] + o["natural"]) if not secs else None      # (a loop is no use to it)
            return dict(out=bar, into=r["bar"], bars=None, bars_b=None, secs=secs, out_s=round(float(out), 3), loop=None, short=None)
        have = {"a": o["bars"], "b": r["bars"] * k}
        most = min(have.values())
        n = int(max(1, k, min(most, bars or most)))
        if not yours:                                 # (as long as it should be, or what there is)
            long_ = choose.length(blend, min(long_bars(self.bar[a]), N.HELD_BARS if against else N.LONG_BARS[1]))
            n = min(n, max(int(k), long_))
        short = None if yours or n >= long_ else min(have, key=have.get)
        nb, loop = max(1, int(round(n / k))), None
        out = o["bar"] if yours else o["bar"] + o["natural"] - n         # (as late as it can be: more of the first song)
        for side, x, m in (("a", o, n), ("b", r, nb)):
            if x["loop"] and m > x["natural"]:
                L = x["loop"]["bars"]
                times = (m - x["natural"]) / L + 1
                if times != int(times):               # (an odd length it can't be made of: without the rounds)
                    return self._bars(a, dict(o, bars=o["natural"], loop=None), dict(r, bars=r["natural"], loop=None), k, on, blend, against, want, yours)
                loop = {"side": side, "from": x["loop"]["from"], "bars": L, "times": int(times)}
                if side == "a":
                    out = o["bar"]
        return dict(out=int(out), into=int(r["bar"]), bars=n, bars_b=nb, secs=None, loop=loop, short=short)

    def _say_tempo(self, a, b, ma, mb, xa, xb, k, on, blend):
        A, B = self.songs[a]["tempo"], self.songs[b]["tempo"]
        if not (self.beat[a] and self.beat[b]):
            return ("neither has a steady beat, so there is nothing to line up" if not (self.beat[a] or self.beat[b]) else
                    f"the {'second' if self.beat[a] else 'first'} has no steady beat to match")
        if self.meter[a] != self.meter[b]:
            return f"one counts {self.meter[a]} beats to a bar, the other {self.meter[b]}"
        pa, pb = self._paces(a, b)
        ta, tb = f"{pa * np.exp(xa / 100):.0f}", f"{pb * np.exp(xb / 100):.0f}"
        if not on:
            need = needs(float(self.gap[a, b]), self.cap[a], self.cap[b], self.cap_out[a] + self.cap_in[b])
            return f"{ta} into {tb}: {need}" if need else f"{ta} into {tb}: nothing has to line up"
        w = (f"both at {ta}" if ta == tb else f"{ta} into {tb}")
        if k != 1:
            w = f"{ta} into {tb}, counted at {'double' if k == 2 else 'half'} time"
        da, db = abs(pct(ma - xa)), abs(pct(mb - xb))
        if max(da, db) >= 0.25:
            at = f"meet at {pa * np.exp(ma / 100):.1f}"
            w += f": {at}, {da:.1f}% each" if abs(da - db) < 0.15 else f": {at}, {da:.1f}% for the first and {db:.1f}% for the second"
        hand = [n for n, t in (("first", A), ("second", B)) if t["grid"] == "loose"]
        if hand:
            w += "; " + ("both are" if len(hand) == 2 else f"the {hand[0]} is") + " played by hand, so the beat has to be followed"
        return w


def _which(x):
    """(the values there are in x, small whole numbers; which of them each is)"""
    there = np.flatnonzero(np.bincount(x))
    at = np.zeros(there[-1] + 1, int)
    at[there] = np.arange(len(there))
    return there, at[x]


def _db(x):
    return 10 * np.log10(np.asarray(x) + 1e-9)


def _heard(s):
    """[bars, 3]: the power of a song's lows, mids and highs in every bar, against its own loudness; None: not known."""
    R = s["rows"]
    return None if R is None or not R.get("bands") else 10 ** (np.array(R["bands"], float).T / 10)


def _side(X, bars):
    """How loud a song is over some bars of it, as it is when it is there: (overall, highs), the fuller bars of them."""
    a, z = max(0, bars[0]), min(len(X), bars[-1] + 1)
    P = X[a:z] if a < z else X[min(a, len(X) - 1)][None]
    x = np.sort(_db(np.stack([P.sum(1), P[:, 2]])))
    at = 0.75 * (x.shape[1] - 1)                                     # (np.percentile's 75th, without its overhead)
    i = int(at)
    x = x[:, i] + (at - i) * (x[:, min(i + 1, x.shape[1] - 1)] - x[:, i])
    return float(x[0]), float(x[1])


def _rounds(x):
    """A stretch's loop as it is played, or None."""
    L = x["loop"]
    return L and dict(L, times=L.get("times") or (x["bars"] - x["natural"]) // L["bars"] + 1)


def _out_bars(o, n):
    """The bars of the old song heard over the last n bars of a stretch of it."""
    return played(o["bar"] if o["loop"] else o["bar"] + o["natural"] - n, n, _rounds(o))


def _in_bars(r, n, k):
    """The bar of the new song that starts with, or in, each of n bars of the old one's."""
    bars = played(r["bar"], max(1, int(np.ceil(n / k))), _rounds(r))
    return [bars[int(i / k)] for i in range(n)]


def _beat_at(T, bars, past=0):
    """steady.stumbles() of a song at these bars, and `past` bars more in which it is no longer there."""
    i = np.clip(bars, 0, len(T[0]) - 1)
    return tuple(np.r_[x[i], np.zeros(past)] for x in T)


def _going(X, o, n):
    """The bars of a stretch heard while the old song leaves over n bars, and past it (nothing), and how loud it was before."""
    bars = _out_bars(o, n)
    start = bars[0]
    P = X[np.clip(bars, 0, len(X) - 1)]
    return np.r_[P, np.zeros((N.DIP_AFTER, 3))], _side(X, range(start - N.DIP_LOOK[0], max(start, 1)))


def _coming(X, r, n, k):
    """The bars of a stretch heard while the new song comes in over n bars of the old one's, and just after; how loud it is once
    it is there; and whether it has its bass by the time it is to take over."""
    m = max(1, int(np.ceil(n / k)))
    more = int(np.ceil(N.DIP_AFTER / k))
    bars = played(r["bar"], m + more, _rounds(r))
    P = X[np.clip(bars, 0, len(X) - 1)]
    after = _side(X, range(bars[m - 1] + 1, bars[m - 1] + 1 + N.DIP_LOOK[1]))
    at = int(swap_bar(n) / k)
    low = _db(P[at:at + 4, 0])
    Q = P if k == 1 else np.array([P[int(i / k):max(int(i / k) + 1, int((i + 1) / k))].mean(0) for i in range(n + N.DIP_AFTER)])       # (in bars of the old song's)
    return Q, after, bool(np.median(low) > -N.BASS_THERE[0] if len(low) else True)


def played(start, n, loop=None):
    """The bars of a song heard over n bars from bar `start`, one after the other, where some may go round."""
    if not loop:
        return list(range(start, start + n))
    a, z = loop["from"], loop["from"] + loop["bars"]
    seq = list(range(start, z)) + list(range(a, z)) * (loop["times"] - 1)
    return (seq + list(range(z, z + n)))[:n]


def needs(gap, capa, capb, room=None):
    """The fact that keeps two beats apart, or None if the limits let them meet. room: what is left of both limits where
    the songs are played by hand."""
    room = capa + capb if room is None else room
    if abs(gap) <= room + 1e-9 and room >= 0:
        return None
    if abs(gap) <= capa + capb:
        return f"their tempos wander where they would meet, which leaves too little of the {pct(max(capa, capb)):.0f}% limit"
    if min(capa, capb) < 0.01 < max(capa, capb):
        return f"one is to stay as it is, so the other needs {abs(pct(abs(gap))):.1f}%, the limit is {pct(max(capa, capb)):.0f}%"
    return f"needs {pct(abs(gap) / 2):.1f}% of each, the limit is {pct(min(capa, capb)):.0f}%"


def moved(key, s):
    """A key s semitones up."""
    if key is None:
        return None
    pc = (key["pc"] + int(s)) % 12
    return dict(key, pc=pc, name=key_label(pc, key["scale"]), camelot=camelot(pc, key["scale"]), major=(key["major"] + int(s)) % 12)


def _say_key(a, b, d, bare, over):
    if a is None or b is None:
        return "no key could be read for one of them"
    w = f"{a['name']} into {b['name']}: "
    if d == 0:
        w += "the same key" if a["scale"] == b["scale"] else "the same notes"
    elif a["pc"] == b["pc"]:
        w += "the same home note, major against minor"
    else:
        w += {1: "close, one note differs", 2: "two notes differ", 3: "three notes differ", 4: "they clash", 5: "they clash, a semitone apart",
              6: "they clash, as far apart as keys get"}[d]
    if d >= 2 and bare < N.BARELY:
        w += ", but one side has hardly any chords there"
    elif d >= 2 and not over:
        w += ", but they don't sound together"
    if min(a["sure"], b["sure"]) < N.UNCLEAR:
        w += " (one of these keys is unclear)"
    return w


def _say_thin(d):
    w = "dull" if d["highs"] else "thin"
    if d["who"] == "b":
        return f"{w} in the middle: the second is still in its quiet intro" + (", with hardly any highs" if d["highs"] else "")
    if d["who"] == "a":
        return f"{w} in the middle: the first has gone quiet before the second is there"
    return f"{w} in the middle: neither is full enough there to carry it"


def _say_hold(who, at, line):
    if who == "a":
        return "the first's beat falls apart before it has left"
    return "the second's beat falls apart " + ("as it takes over" if at + N.HOLD_BARS > line else "as it comes in")


def _say_clutter(r, n):
    if r is None:
        return "their chords rub a little"
    k, mid = r["to"] - r["from"], (r["from"] + r["to"]) / 2 / n
    if k >= 0.75 * n:
        return "their chords clash nearly all the way through"
    return f"their chords clash for {k} bar{'' if k == 1 else 's'} " + ("at the start" if mid < 0.3 else "at the end" if mid > 0.7 else "in the middle")


def _say_energy(d):
    if abs(d) <= N.ENERGY[0]:
        return "the energy carries on"
    return f"the energy {'lifts' if d > 0 else 'drops'}{' a lot' if abs(d) > 0.25 else ''}"


def _say_place(o, r, p, on, blend, both_sing):
    n = lambda k: f"{k} bar{'' if k == 1 else 's'}"
    w = f"{n(p['bars'])} together" + (f": all the room there is in the {'first' if p['short'] == 'a' else 'second'}" if p["short"] else "") if on else f"{p['secs']:.0f} seconds to fade over" if p["secs"] else "straight from one phrase into the next"
    names = [x for x in (o["section"] and f"the first's {o['section']}", r["section"] and f"the second's {r['section']}") if x]
    if names and (on or p["secs"]):
        w += ", over " + " and ".join(names)
    if p["loop"]:
        q = p["loop"]
        w += (f"; {n(q['bars'])} of the {'first' if q['side'] == 'a' else 'second'} (from bar {q['from'] + 1}) play {q['times']} times to make room")
    va, vb = o["voice"], r["voice"]
    if on or p["secs"]:
        if both_sing:
            w += "; both sing there"
        elif va is None or vb is None:
            w += "; not known if " + ("either sings" if va is None and vb is None else f"the {'first' if va is None else 'second'} sings") + " there"
        elif max(va, vb) < N.SILENT:
            w += "; no voice in the way"
        else:
            w += "; one voice at a time"
    if min(o["level"], r["level"]) < -12:
        w += "; one side is very quiet there"
    return w
