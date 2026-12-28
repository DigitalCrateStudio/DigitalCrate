"""The Mixtape as an Ableton Live set: a track per song, its clips tied to the corrected beats, the tempo as automation on the Main track
and nowhere else. Where everything is comes from the timeline, and what a join does from its controls (desk.curves): its faders, knobs and filters, a
take's or moved by hand, become automation on devices you can change. als.write_mashup writes it.

    laid(x, T, feats)    all of it but the sound: dict(songs, tempo, locators, heard)
    write(x, T, feats, get, by_part, folder, name, said)    the set and its files in a folder of their own -> what was written

Live's beats are the timeline's. Its clock starts at the timeline's beat 0, up to a bar before the first sound: start_s is how much. By a bounce, Live
runs a rising tempo late, 4 ms or so for every 3 bpm, and hardly makes it up when the tempo falls: all songs alike, so nothing is heard of it.
A song with a join made of the songs' parts is a group: the song as it is where it plays whole, and its voice, music, bass and drums on tracks of their own
around the join, each going by its own line of it (parts.gains, parts.filters). Where the app stretches a song far, its own sound of the join lies on a
muted track, "As heard".
"""
import shutil

import numpy as np

from .. import als
from . import desk, numbers as N, parts, preview as P
from .preview import SR
from .timeline import Tempo

ENV_START = -63072000  # (Live's far-before-the-start time: an envelope's first event, its starting value)
NEAR_S = 0.001         # seconds a song may be off its beats for a clip to need fewer warp markers
# How far a fade (dB), a knob (dB) and a filter (octaves) drawn in straight pieces may be from the app's curve; and one that follows a move played by hand:
# fewer points there, for it to be changed by hand in Live (a hand trembles more than this)
NEAR, BY_HAND = dict(gain=0.1, db=0.25, hz=1 / 12), dict(gain=0.5, db=0.5, hz=1 / 3)
FLOOR = 0.01           # (a fade: down to -40 dB; under that, by as much as there)
HP_OPEN = N.CUT_HZ[0]
LEAST = -15.0          # dB: as far down as a band of EQ Eight goes
SWEPT = 10.0, 22000.0  # Hz: how far EQ Eight's cutoffs go; there they let everything through ...
HEARD = 30.0, 15000.0  # ... and from here on they are heard
OWN = N.FOLLOWS        # % off its recorded speed up to which a stretch plays like tape: the pitch moves by less than anyone hears
SEAM = 0.5             # beats before a bar line at which a song goes from one warp mode to the other: little happens there (as in whole.pieces)
MIDDLE = 16            # beats a stretch of its own needs
AROUND = N.AROUND      # bars of a join as heard, either side
WHOLE = 16             # beats a song has to be whole for between two joins made of its parts, or it stays in them
OVER_S = 0.004         # seconds the song and its parts are both there where one hands over to the other: Live fades a clip's edges over about so long
PAD_S = 8.0            # seconds a part's file goes on past its clips, either side
PART_NAMES = dict(voice="Voice", music="Music", bass="Bass", drums="Drums")
FAR = 4.0              # % of stretch from which the app's own sound of a join is there to compare
ADDS = 0.5             # dB a part comes out louder of Live's Complex, its kicks above all: by the bounces of three songs, 0.3 to 0.8 in the middle
PEAK = -1.0            # dBFS no join goes over
MB_S = 0.09            # MB a second of a song takes as a 16-bit FLAC, about ...
PARTS_AS = 2.4         # ... and its four parts together so many times that
TAKES = 0.010          # seconds before the beat at which bars go back to their start: the beat itself is clear of Live's short fade at a clip's edge
# The echo's tone (als.echoes) gets duller, echo by echo, once the song has stopped: from what it is on the way up to these, a bell (dB) and a high cut (Hz)
ECHO_TONE = ((13.8, 2650.0), (15.0, 2250.0))
NAMES = dict(slow="Slow blend", xfade="Crossfade", filter="Filter sweep", echo="Echo out", cut="Cut", fade="Long fade", eq="EQ blend", bassline="Bass swap", loop="Loop",
             stems="Stems", chords="Chord loop", quiet="Breakdown", drop="Drop swap")     # (as the page calls them)


def _fewest(x, y, near):
    """The places of the fewest points that straight lines can go through and stay near all the others. near(i, v): how far v is from the
    i-th, 1 being the most it may."""
    keep, todo = {0, len(x) - 1}, [(0, len(x) - 1)]
    while todo:
        a, z = todo.pop()
        if z - a < 2:
            continue
        i = np.arange(a + 1, z)
        far = near(i, y[a] + (y[z] - y[a]) * (x[i] - x[a]) / max(x[z] - x[a], 1e-12))
        k = int(np.argmax(far))
        if far[k] > 1:
            keep.add(a + 1 + k)
            todo += [(a, a + 1 + k), (a + 1 + k, z)]
    return sorted(keep)


# ------------------------------------------------------------------ a song's clips

def _ties(marks, line, zero):
    """[(the song's second, beat, the set's second)] of a piece's markers. Past its last bar line, or without bars, a song goes on at its
    own speed whatever the tempo does: a tie on every beat there, where the tempo moves."""
    out = []
    for (b0, s0, k0, t0), (b1, s1, k1, t1) in zip(marks[:-1], marks[1:]):
        out.append((s0, k0, t0))
        if None in (b0, b1) and abs((line.sec((k0 + k1) / 2) + zero) - (t0 + t1) / 2) > 1e-4:
            ks = np.arange(np.floor(k0) + 1, k1 - 1e-3)
            ts = np.array([line.sec(k) for k in ks]) + zero
            out += [(s0 + (s1 - s0) * (t - t0) / (t1 - t0), k, t) for k, t in zip(ks, ts)]
    return np.array(out + [tuple(marks[-1][1:])], float)


def _bent(ties, a, z):
    """The most a song is off its recorded speed between two beats, in %, two bars at a time."""
    s, k, t = ties.T
    at = np.linspace(a, z, max(2, int(round((z - a) / 8)) + 1))
    return float(np.max(np.abs(np.diff(np.interp(at, k, s)) / np.maximum(np.diff(np.interp(at, k, t)), 1e-9) - 1)) * 100)


def _clips(song, f, line, zero, came, goes):
    """The song in clips: [dict(start, end: beats of the arrangement; from, to, markers, mode, semis: als._song_clip's)]. came, goes: the
    timeline's joins either side of it."""
    out, m, turns = [], song["markers"], []
    if f["tempo"]["grid"] == "none" and not song["semis"] and abs((m[-1][1] - m[0][1]) / max(m[-1][3] - m[0][3], 1e-9) - 1) < 1e-4:
        s0, s1 = m[0][1], m[-1][1]                                     # (no beat to tie to: it plays at its own speed from its place on)
        return [dict(start=m[0][2], end=m[-1][2], mode=None, semis=0, markers=[(s0, 0.0), (s1, m[-1][2] - m[0][2])], to=s1, **{"from": s0})]
    lo = came["end"]["beat"] + came["glide"]["b"] if came and came["on"] else m[0][2]
    hi = goes["start"]["beat"] - goes["glide"]["a"] if goes and goes["on"] else m[-1][2]
    for i, (a, z) in enumerate(song["parts"]):
        part = m[a:z + 1]
        ties = _ties(part, line, zero)
        first, last = part[0][2], part[-1][2]
        if last - first < 1e-6:
            continue
        # beats along the clip are the song's own, from its first bar line: every clip of a song has the same ones
        b, k = next(((v[0], v[2]) for v in part if v[0] is not None), (0, first))
        shift = (float(f["beats"][b]) * song["count"] if len(f["beats"]) else 0.0) - k
        cuts = [first] + [c - SEAM for c in (lo, hi) if lo < hi and first + MIDDLE <= c <= last - 1] + [last]
        runs = []
        for c0, c1 in zip(cuts[:-1], cuts[1:]):
            if c1 - c0 < 1e-6:
                continue
            mode = "pro" if song["semis"] or _bent(ties, c0, c1) > OWN else "repitch"
            if runs and runs[-1][2] != mode and c1 - c0 < MIDDLE and mode == "repitch":
                mode = "pro"
            if runs and runs[-1][2] == mode:
                runs[-1][1] = c1
            else:
                runs.append([c0, c1, mode])
        speed = np.gradient(ties[:, 0], ties[:, 1]) if len(ties) > 1 else np.ones(1)
        few = ties[_fewest(ties[:, 1], ties[:, 0], lambda i, v: np.abs(v - ties[i, 0]) / (NEAR_S * np.maximum(speed[i] / max(np.median(speed), 1e-9), 1)))]
        marks = [(float(s), float(k + shift)) for s, k, _ in few]
        out += [dict(start=float(c0), end=float(c1), mode=mode, semis=song["semis"], markers=marks, **{"from": float(c0 + shift)}) for c0, c1, mode in runs]
        if i:
            turns.append(len(out) - len(runs))
    for i in turns:                                                    # (a little before the beat, where both sides lead up to the same one)
        d = min(TAKES * line.at(out[i]["start"]) / 60, (out[i - 1]["end"] - out[i - 1]["start"]) / 2)
        out[i - 1]["end"] -= d
        out[i].update(start=out[i]["start"] - d, **{"from": out[i]["from"] - d})
    return out


# ------------------------------------------------------------------ a song in its parts

def _windows(clips, came, goes):
    """The beats between which a song is there in its parts: [(from, to)]. clips: _clips'. came: the beat from which all of its parts are whole again after the join
    at its front, goes: the one up to which they still are before the join at its end (_stands), or None: that join isn't made of parts. In between it is one
    clip: stretched one by one, four parts lose what they share (_shared), and one song is lighter to play than four."""
    first, last = clips[0]["start"], clips[-1]["end"]
    a, z = (None if v is None else float(np.clip(v, first, last)) for v in (came, goes))
    if a is not None and z is not None:
        return [(first, a), (z, last)] if z - a >= WHOLE else [(first, last)]
    if a is not None:
        return [(first, a if last - a >= WHOLE else last)]
    return [(z if z - first >= WHOLE else first, last)]


def _stands(moves, new):
    """The beat up to which (from which: new) nothing is done to any part of a song in a join: its parts at their full, no filter on them. moves: _part_controls'."""
    moved, at = dict(gain=lambda v: v < 0.98, lift=lambda v: v > 1.02, hp=lambda v: v > HEARD[0], lp=lambda v: v < HEARD[1]), []
    for m in moves.values():
        for what, ev in m.items():
            k, v = np.array(ev).T
            on = np.flatnonzero(moved[what](v))
            if len(on):
                i = min(on[-1] + 1, len(k) - 1) if new else max(on[0] - 1, 0)
                at.append(k[i])
    return (max(at) + SEAM if new else min(at) - SEAM) if at else None


def _shared(y, clips, moves):
    """How much louder (dB) a song's parts have to be where each goes through a stretcher of its own: what they share (a stem is never quite clean) adds up in
    step in the song, and as two strangers do then: up to 1 dB is missing, on average. What the stretcher adds itself (ADDS) comes off that.
    y: its parts (8, n), from the second the clips count from."""
    P_, lost = y.reshape(4, 2, -1), []
    for c in clips:
        if c["mode"] != "complex":
            continue
        (a, z), n = _seconds(c), max(1, int(round((c["end"] - c["start"]) / 4)))
        at = np.linspace(a, z, n + 1)
        for i in range(n):
            k = c["start"] + (i + 0.5) * (c["end"] - c["start"]) / n
            g = [float(np.interp(k, *np.array((moves.get(p) or dict(gain=[(0.0, 1.0)]))["gain"]).T)) for p in parts.PARTS]
            if sum(v > 0.5 for v in g) > 1:
                x = [v * w[:, int(at[i] * SR):int(at[i + 1] * SR)] for v, w in zip(g, P_)]
                own, all_ = sum(float((v ** 2).mean()) for v in x), float((sum(x) ** 2).mean())
                if all_ > 1e-7:
                    lost.append(10 * np.log10(all_ / own))
    return float(np.clip(np.mean(lost or [0.0]), 0, 2.5)) - ADDS if any(c["mode"] == "complex" for c in clips) else 0.0


def _split(clips, windows, line):
    """A song's clips as they lie on its own track, where it is whole, and in each window, where its parts are -> ([clip], [[clip], ...]). What begins at such a place
    is there OVER_S early: Live fades the one out as it fades the other in."""
    whole, there = [], [[] for _ in windows]
    turns = sorted({k for w in windows for k in w} - {clips[0]["start"]})
    for c in clips:
        cuts = [c["start"], *(k for k in turns if c["start"] < k < c["end"] - 1e-6), c["end"]]
        for a, z in zip(cuts[:-1], cuts[1:]):
            w = next((i for i, (x, y) in enumerate(windows) if x - 1e-6 <= (a + z) / 2 < y), None)
            early = OVER_S * line.at(a) / 60 if any(abs(a - k) < 1e-6 for k in turns) else 0.0
            at = lambda k: c["from"] + (k - c["start"] if c["mode"] else line.sec(k) - line.sec(c["start"]))  # noqa: B023
            d = dict(c, start=a - early, end=z, **{"from": at(a - early)})
            if not c["mode"]:
                d["to"] = at(z)
            elif w is not None and d["mode"] == "pro":                 # (eight of them at once: Complex sounds as good, by a bounce, and is lighter)
                d["mode"] = "complex"
            (whole if w is None else there[w]).append(d)
    return whole, there


def _seconds(c):
    """(from, to): the seconds of its file a clip plays."""
    if not c["mode"]:
        return c["from"], c["to"]
    s, k = np.array(c["markers"]).T
    at = lambda v: float(s[0] + (v - k[0]) * (s[1] - s[0]) / (k[1] - k[0]) if v < k[0] else s[-1] + (v - k[-1]) * (s[-1] - s[-2]) / (k[-1] - k[-2]) if v > k[-1] else np.interp(v, k, s))
    return at(c["from"]), at(c["from"] + c["end"] - c["start"])


def _cut_out(clips, secs):
    """The stretch of the song some clips need -> (its first second, its last, the clips as they play it from a file that is only that)"""
    a, z = max(0.0, min(_seconds(c)[0] for c in clips) - PAD_S), min(secs, max(_seconds(c)[1] for c in clips) + PAD_S)
    out = []
    for c in clips:
        if not c["mode"]:
            out.append(dict(c, to=c["to"] - a, markers=[(0.0, 0.0), (z - a, (z - a) * 2)], **{"from": c["from"] - a}))
            continue
        s, k = np.array(c["markers"]).T
        at = lambda v: float(k[0] + (v - s[0]) * (k[1] - k[0]) / (s[1] - s[0]) if v < s[0] else k[-1] + (v - s[-1]) * (k[-1] - k[-2]) / (s[-1] - s[-2]) if v > s[-1] else np.interp(v, s, k))  # noqa: B023
        out.append(dict(c, markers=[(0.0, at(a)), *((float(x - a), float(y)) for x, y in zip(s, k) if a + 1e-3 < x < z - 1e-3), (z - a, at(z))]))
    return a, z, out


def _go_round(p, line, zero):
    """The new song's bars that go round under the old voice (its music alone; parts.bridge), as clips: each time round one."""
    r, own, out = p["join"]["bridge"], p["songs"]["b"]["bars"], []
    (s, e), m, semis = p["over"], int(p["join"]["bridge"]["bars"]), p["songs"]["b"]["semis"]
    k = [line.beat(v + p["at"] - zero) for v, _ in p["lines"]["b"] if s - 0.01 <= v <= e + 0.01]
    for i in range(0, len(k) - 1, m):
        n = min(m, len(k) - 1 - i)
        marks = [(float(own[r["from"] + q]), float(k[i + q])) for q in range(n + 1)]
        speed = (marks[-1][0] - marks[0][0]) / (line.sec(k[i + n]) - line.sec(k[i]))
        d = TAKES * line.at(k[i]) / 60 if i else 0.0                    # (as _clips does)
        if out:
            out[-1]["end"] -= d
        out.append(dict(start=k[i] - d, end=k[i + n], mode="complex" if semis or abs(speed - 1) * 100 > OWN else "repitch", semis=semis, markers=marks, **{"from": k[i] - d}))
    return out


def _part_controls(p, line, zero):
    """What a join made of parts does -> ({part: _of_part} of the old song, of the new, and of the new song's bars that go round, or None)"""
    s, e = p["over"]
    t = P._steps(int(round(p["secs"] * SR)))
    t = t[(t >= s - 0.02) & (t <= e + (0.05 if p.get("bars") else 8.0))]
    k, G, deck = np.array([line.beat(v + p["at"] - zero) for v in t]), parts.gains(p, t), p["join"].get("deck") or {}

    def of(part, q, g, close=NEAR):
        g = np.clip(np.where(g < 1e-4, 0, g), 0, 1)
        out = dict(gain=[(float(k[0]), 1.0 - q)] * (part != "round") + _drawn(k, g, "gain", close) + [(float(k[-1]), float(q and part != "round"))])
        for kind, hz in parts.filters(p, t, part, bool(q)).items():     # (as far open as the app has them is as far as EQ Eight goes)
            open_ = SWEPT[kind == "lowpass"]
            hz = np.where(hz >= 21000, open_, hz) if kind == "lowpass" else np.where(hz <= 15, open_, hz)
            if (hz != open_).any():
                out["lp" if kind == "lowpass" else "hp"] = _drawn(k, np.clip(hz, *SWEPT), "hz")
        up = parts.lift(p, t) if part == "drums" else None
        if up is not None:
            out["lift"] = _drawn(k, 10 ** (up / 20), "gain")
        return out
    old, new = ({x: of(x, q, G[x][q], BY_HAND if isinstance(deck.get(x), list) or isinstance(deck.get(x), dict) and deck[x].get("auto") else NEAR) for x in parts.PARTS} for q in (0, 1))
    return old, new, of("round", 1, parts.bridge_level(p, t)) if p["join"].get("bridge") else None


# ------------------------------------------------------------------ the joins

def _far(j):
    """What there is to say of a join that is stretched far, or None"""
    far = max(abs(j["tempo"]["change_a"] or 0), abs(j["tempo"]["change_b"] or 0)) if j["on"] else 0.0
    return f"it is stretched by {far:.0f}%, and Live's stretch sounds different" if far > FAR else None


def look(x):
    """What a judged Mixtape would come to, without making anything: dict(plain: as write() says it, mb: about)"""
    long = lambda j, more: 240 * ((j["bars"] or 0) + more) / j["tempo"]["meet"] if j["on"] else (j["secs"] or 0) + 2.5 * more
    told = [(j, w) for j in x["joins"] if (w := _far(j))]
    plain = [dict(a=j["a"], b=j["b"], blend=j["blend"], why=w) for j, w in told]
    secs = sum(long(j, 2 * AROUND) for j, _ in told) + sum(2 * PARTS_AS * (long(j, 12) + 2 * PAD_S) for j in x["joins"] if j.get("hand"))      # (both songs' parts)
    return dict(plain=plain, mb=round(sum(s["duration"] or 0 for s in x["songs"]) * MB_S + secs * MB_S))


def _drawn(k, v, kind, close=NEAR):
    """A control's values v at beats k in the fewest points straight lines can follow it with: [(beat, value)]"""
    if kind == "hz":                                                   # (however Live goes from one point to the next, by Hz or by octaves: near in both)
        o = np.log2(v)
        at = _fewest(k, o, lambda i, w: np.abs(w - o[i]) / (close["hz"] / 2))
        keep = set(at)
        for a, z in zip(at[:-1], at[1:]):                              # (straight in Hz between two points an octave apart is a twelfth of one off)
            n = int(np.ceil(abs(o[z] - o[a]) - 1e-6))
            keep.update(int(np.clip(np.searchsorted(k, k[a] + (k[z] - k[a]) * q / n), a, z)) for q in range(1, n))
        at = sorted(keep)
    elif kind == "gain":
        at = _fewest(k, v, lambda i, w: np.abs(w - v[i]) / (np.maximum(v[i], FLOOR) * (10 ** (close["gain"] / 20) - 1)))
    else:
        at = _fewest(k, v, lambda i, w: np.abs(w - v[i]) / close["db"])
    return [(float(k[i]), float(v[i])) for i in at]


def _controls(p, line, zero):
    """What a join of whole songs does, from its controls (desk.curves) -> two dicts, of the old song and the new: gain [(beat, gain)]; low (Hz), mid,
    high (dB), hp, lp (Hz) [(beat, value)] where it has them; stages: of hp and lp; and echo, the old one's: dict(send, step, tone, feedback)"""
    c, (s, e), out = desk.curves(p), p["over"], []
    t, echo = c["t"], p["join"]["blend"] == "echo"
    from_ = P._echo_start(p)[0] if echo else s
    i = np.flatnonzero((t >= min(from_, s) - 0.02) & (t <= e + 0.02))
    t, k = t[i], np.array([line.beat(v + p["at"] - zero) for v in t[i]])
    v = {name: y[i] for name, y in c["v"].items()}
    within, deck = (t >= s) & (t < e), p["join"].get("deck") or {}
    close = lambda name: BY_HAND if isinstance(deck.get(name), list) or isinstance(deck.get(name), dict) and deck[name].get("auto") else NEAR
    for side, loud in (("a", c["old"][i]), ("b", c["new"][i])):
        g = np.where(loud < 1e-4, 0, np.clip(loud, 0, 1))
        got = dict(gain=_drawn(k, g, "gain", close("x")), stages=c["stages"])
        low = v.get(side + "l")
        if low is not None and not echo and (low < 1).any():
            got["low"] = _drawn(k, desk.hertz("l", low), "hz", close(side + "l"))
        for name, band in (("mid", "m"), ("high", "h")):
            y = v.get(side + band)
            if y is not None and (y < 1).any():
                got[name] = _drawn(k, -N.DESK["kill"] * (1 - y), "db", close(side + band))
        for name in ("hp", "lp"):                                      # (open is out of the way: as far as EQ Eight's cutoff goes. They are there while the two overlap)
            y = v.get(side + name)
            if y is not None and (y[within] > 0).any():
                hz, open_ = np.clip(desk.hertz(name, y), *SWEPT), SWEPT[0 if name == "hp" else 1]
                w = np.flatnonzero(within)
                got[name] = _drawn(k[w], np.where(y[w] > 0.001, hz[w], open_), "hz", close(side + name)) + ([(float(k[w[-1]]) + 4, open_)] if side == "b" else [])      # (opens over a bar: a jump could click)
        out.append(got)
    if echo:
        E, b, before = desk.echo(p["join"]), P._echo_start(p)[1], t < s
        send = np.where(before & (t >= from_), 2 * v["echo"] * E["wet"], 0)
        w = np.flatnonzero(before)
        step, turn, first = int(b * E["beats"] * SR) / SR, E["dull"] / 4500, als.echo_tone(E["feedback"])
        out[0]["echo"] = dict(send=_drawn(k[w], send[w], "gain", close("echo")) + [(float(k[w[-1]]), 0.0)], low=_drawn(k[w], -N.DESK["kill"] * (1 - v["al"][w]), "db", close("al")), step=step, feedback=E["feedback"], dull=E["dull"],
                              tone=[(float(line.beat(s + p["at"] - zero + (n + 0.5) * step)), g, hz * turn) for n, (g, hz) in enumerate((first, *ECHO_TONE))])
    return out


def _follow(events, more):
    """Events after those there are; at one place, as Live keeps a step: what was, then what is. (A song that starts to go out before it is all
    there does so from where it has got to.)"""
    for e in more:
        if events and e[0] < events[-1][0] - 1e-9:
            continue
        if not (events and abs(events[-1][0] - e[0]) < 1e-9 and abs(events[-1][1] - e[1]) < 1e-9):
            events.append(e)


def laid(x, T, feats):
    """x: the Mixtape as judged; T: its timeline. -> dict(
        songs    [{track, name, title, gain, clips, blend: als.blend_devices' (gain, hp: its low knob), mid, high (dB), hp, lp: (first stage, second
                  stage) (Hz), echo: _controls' and its cut, or None; and with a join made of parts windows: _windows; parts: {part: {gain, hp, lp
                  (Hz), lift (a gain)}}, round: the same with its clips, or None}]: what moves, [(beat, value)]
        tempo    [(beat, bpm)]
        locators [(beat, name)]
        joins    [{a, b, word, blend, why: what sounds different in Live, or None; from, to: the seconds
                  that "As heard" has of it}]
        start_s  the seconds of Live's clock before the first sound)"""
    line, zero = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1]
    songs, joins = [], []
    for n, (s, g) in enumerate(zip(T["songs"], x["songs"])):
        f = feats[s["track"]]
        came, goes = T["joins"][n - 1] if n else None, T["joins"][n] if n < len(T["joins"]) else None
        songs.append(dict(track=s["track"], title=f["title"] or f"song {s['track']}", name=" - ".join(v for v in (f["artist"], f["title"]) if v) or f"song {s['track']}",
                          gain=10 ** (float(g.get("gain") or 0) / 20), clips=_clips(s, f, line, zero, came, goes),
                          gains=[], low=[], mid=[], high=[], hp=([], []), lp=([], []), echo=None, parts={}, windows=[], round=None))
    ends = [0.0] + [(a["end"]["sec"] + b["start"]["sec"]) / 2 for a, b in zip(T["joins"][:-1], T["joins"][1:])] + [T["length"]]
    stands = {}
    for n, (j, jt) in enumerate(zip(x["joins"], T["joins"])):
        p = P.place(x, feats, j["a"], j["b"], T=T)
        if j.get("hand"):
            *both, more = _part_controls(p, line, zero)
            for q, (got, song) in enumerate(zip(both, songs[n:n + 2])):
                stands[n + q, q] = _stands(got, bool(q)) or jt["end" if q else "start"]["beat"]
                for part, moves in got.items():
                    for what, ev in moves.items():
                        _follow(song["parts"].setdefault(part, {}).setdefault(what, []), ev)
            if more:
                songs[n + 1]["round"] = dict(more, clips=_go_round(p, line, zero))
        for q, (got, song) in enumerate(zip(_controls(p, line, zero) if not j.get("hand") else (), songs[n:n + 2])):
            g = [(got["gain"][0][0], 1.0 - q)] + got["gain"] + [(got["gain"][-1][0], float(q))]
            if got.get("echo"):                                        # (the song stops, its echoes go on: a cut of its own, beside them)
                song["echo"] = dict(got["echo"], cut=g)
            else:
                _follow(song["gains"], g)
            for name, rest in (("low", HP_OPEN), ("mid", 0.0), ("high", 0.0)):
                if got.get(name):
                    _follow(song[name], ([(got[name][0][0], rest)] if not q else []) + got[name] + ([(got[name][-1][0], rest)] if q else []))
            for name, rest in zip(("hp", "lp"), SWEPT):
                if got.get(name):
                    for v in song[name][:got["stages"]]:               # (12 dB a stage: the second band moves only in a join that has two)
                        _follow(v, ([(got[name][0][0], rest)] if not q else []) + got[name])
        bars = [(max(AROUND, desk.echo(j)["bars"] + 1) if j["blend"] == "echo" and not i else AROUND) * T["songs"][n + i]["bar"] * 60 / jt["bpm"] for i in (0, 1)]
        joins.append(dict(a=j["a"], b=j["b"], word=j["word"], blend=j["blend"], why=_far(j),
                          **{"from": max(ends[n], jt["start"]["sec"] - bars[0]), "to": min(ends[n + 1], jt["end"]["sec"] + bars[1])}))
    first = lambda ev: [(ENV_START, ev[0][1])] + ev if ev else None
    for n, s in enumerate(songs):
        if (n, 0) in stands or (n, 1) in stands:
            s["windows"] = _windows(s["clips"], stands.get((n, 1)), stands.get((n, 0)))
        s["blend"] = dict(gain=first(s.pop("gains")) or [(ENV_START, 1.0)], hp=first(s.pop("low")), lp=None)
    where = [(T["songs"][0]["start"]["beat"], f"1 {songs[0]['title']}")] + [
        (jt["start"]["beat"], f"{n + 2} {songs[n + 1]['title']} ({j['word'] + ', ' if j['word'] != 'Off the beat' else 'off the beat, '}{NAMES[j['blend']]})")
        for n, (j, jt) in enumerate(zip(x["joins"], T["joins"]))]
    return dict(songs=songs, joins=joins, tempo=[(float(k), float(v)) for k, _, v in T["tempo"]], locators=where, beats=T["beats"], start_s=-float(zero))


# ------------------------------------------------------------------ the set

def _named(d, name):
    als._set(d, "UserName", name)
    return d


def _knobs(name, bands):
    """An EQ Eight of moving bands -> (the device, [(parameter, events)]). bands: [(mode, Hz, Q, "Gain" or "Freq", events)]. A gain that goes under the
    -15 dB of an EQ Eight's band is shared by two of them (at -24 dB within 1.5 dB of one)."""
    first = lambda ev: [(ENV_START, ev[0][1])] + ev
    all_ = []
    for mode, hz, q, what, ev in bands:
        two = 2 if what == "Gain" and min(v for _, v in ev) < LEAST else 1
        all_ += [(mode, hz, q, what, [(k, v / two if what == "Gain" else v) for k, v in ev])] * two
    d = _named(als.eq8([(mode, ev[0][1] if what == "Freq" else hz, ev[0][1] if what == "Gain" else 0.0, q) for mode, hz, q, what, ev in all_]), name)
    return d, [(d.find(f"Bands.{i}/ParameterA/{what}"), first(ev)) for i, (*_, what, ev) in enumerate(all_)]


def _moving(s):
    """What a song's joins move beside its level and its low knob, as devices: ([devices], [(parameter, events)]) for als.write_mashup. In the order the app has
    them, each only where it moves."""
    devs, moves = [], []

    def add(name, bands):
        d, m = _knobs(name, bands)
        moves.extend(m)
        return d
    eq = [(mode, hz, q, "Gain", s[k]) for k, mode, hz, q in (("mid", 3, N.BELL_HZ, N.BELL_Q), ("high", 5, N.SHELF_HZ, 0.7071)) if s[k]]
    if eq:
        devs.append(add("Blend EQ", eq))
    sweep = [(mode, 0.0, 0.7071, "Freq", ev) for k, mode in (("hp", 1), ("lp", 6)) for ev in s[k] if ev]
    if sweep:
        devs.append(add("Filter sweep", sweep))
    if s["echo"]:
        e = s["echo"]
        low, (delay, tone) = add("Echo lows", [(2, N.CUT_HZ[1], 0.7071, "Gain", e["low"])]), als.echoes(e["feedback"], secs=e["step"], dull=e["dull"])
        cut, send = _named(als.utility(1.0), "Echo cut"), _named(als.utility(0.0), "Echo send")
        devs.append(als.rack([("Song", [low, cut], 1.0), ("Echoes", [send, delay, tone], 1.0)], name="Echo out"))
        for el, ev in ((cut, e["cut"]), (send, e["send"])):
            moves.append((el.find("Gain"), [(ENV_START, ev[0][1])] + ev))
        for i, what in enumerate(("Gain", "Freq")):
            moves.append((tone.find(f"Bands.{i}/ParameterA/{what}"), [(ENV_START, e["tone"][0][i + 1])] + [(v[0], v[i + 1]) for v in e["tone"]]))
    return devs, moves


def _file(f, y):
    """y as a 16-bit FLAC -> what to play it at to have it as loud as it was: a decoded MP3 can go over full scale, and is kept that much
    lower rather than cut off."""
    import soundfile as sf
    top = float(np.abs(y).max(initial=0.0))
    down = top * 32768 / 32766 if top * 32768 > 32766 else 1.0
    f.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(f), (y / np.float32(down)).T, SR, subtype="PCM_16", format="FLAC")
    return down


def folder_for(under, name):
    """A new folder of that name; "name 2" where there is one already: an earlier set is never written over."""
    under.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        d = under / (name if n == 1 else f"{name} {n}")
        try:
            d.mkdir()
            return d
        except FileExistsError:
            n += 1


def _part_track(label, moves, clips, **more):
    """The track of one part of a song."""
    devs, moving = [], []
    sweep = [(mode, 0.0, 0.7071, "Freq", moves[k]) for k, mode in (("hp", 1), ("lp", 6)) if moves.get(k) for _ in range(2)]       # (24 dB, as the app has them)
    if sweep:
        d, moving = _knobs("Filter sweep", sweep)
        devs.append(d)
    if moves.get("lift"):
        d = _named(als.utility(1.0), "Lift")
        devs.append(d)
        moving = moving + [(d.find("Gain"), [(ENV_START, moves["lift"][0][1])] + moves["lift"])]
    return dict(label=label, clips=clips, blend=dict(gain=[(ENV_START, moves["gain"][0][1])] + moves["gain"], hp=None, lp=None), moving=(devs, moving), **more)


def _song_tracks(n, s, secs, line, by_part, dest, title):
    """A song with parts: (the clips it plays whole, the tracks of its parts). title: for its files."""
    whole, there = _split(s["clips"], s["windows"], line)
    lay, out = {part: [] for part in parts.PARTS}, []

    def keep(y, name, k):
        f = dest / "Parts" / f"{title} - {name}{f' {k}' if k > 1 else ''}.flac"
        return f, _file(f, y) * s["gain"]
    for k, clips in enumerate(there, 1):
        a, z, clips = _cut_out(clips, secs)
        y = by_part(s["track"], a, z)
        up = 10 ** (_shared(y, clips, s["parts"]) / 20)
        for i, part in enumerate(parts.PARTS):
            if np.abs(y[2 * i:2 * i + 2]).max(initial=0.0) > 1e-4:     # (nobody sings there: no clip)
                f, gain = keep(y[2 * i:2 * i + 2], PART_NAMES[part], k)
                lay[part] += [dict(c, file=f, gain=gain * (up if c["mode"] == "complex" else 1), label=f"{s['title']}, {PART_NAMES[part].lower()}") for c in clips]
    if s["round"]:
        a, z, clips = _cut_out(s["round"]["clips"], secs)
        i = 2 * parts.PARTS.index("music")
        f, gain = keep(by_part(s["track"], a, z)[i:i + 2], "Music, going round", 1)
        out.append(_part_track(f"{n} Music, going round", s["round"], [dict(c, file=f, gain=gain, label=f"{s['title']}, bars that go round") for c in clips]))
    return whole, out + [_part_track(f"{n} {PART_NAMES[part]}", s["parts"].get(part) or dict(gain=[(0.0, 1.0)]), lay[part]) for part in parts.PARTS]


def write(x, T, feats, get, by_part, under, name, said=lambda done, of: None):
    """get(track, from, to), by_part(the same): a song's sound, whole and in its parts. said: told how far it is, and may raise to stop it.
    Everything lies in one new folder under `under`, named after the Mixtape. -> dict(dest, als, songs, mb, turned_down (dB), start_s, plain: the
    joins that sound different in Live yet: [{a, b, blend, why}])"""
    from ..export import _safe
    L = laid(x, T, feats)
    name = _safe(name.strip() or "Mixtape")[:120]
    dest = folder_for(under, name)
    line, zero, steps, done = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1], len(L["songs"]) + len(L["joins"]), 0
    try:
        tracks, groups, top, heard = [], [], 0.0, []
        for n, s in enumerate(L["songs"], 1):
            said(done, steps)
            title, secs, look_ = f"{n:02d} {_safe(s['name'])[:100]}", float(feats[s["track"]]["duration"]), dict(color=(n * 5) % 14)
            clips, more = _song_tracks(n, s, secs, line, by_part, dest, title) if s["windows"] else (s["clips"], [])
            if clips:                                                  # (else it is in its parts all the way)
                y = get(s["track"], 0.0, secs)
                f = dest / "Songs" / f"{title}.flac"
                gain, top = _file(f, y) * s["gain"], max(top, float(np.abs(y).max(initial=0.0)) * s["gain"])
                del y
                clips = [dict(c, file=f, gain=gain, label=s["title"]) for c in clips]
            done += 1
            own = dict(blend=s["blend"], moving=_moving(s))            # (what its other joins do: to all of it)
            if more:
                look_["group"] = len(groups)
                groups.append(dict(label=f"{n} {s['name']}", color=look_["color"], folded=True, **(own if len(s["blend"]["gain"]) > 1 or own["moving"][0] else {})))
                tracks += [dict(label=f"{n} Song", clips=clips, **look_)] * bool(clips) + [dict(t, **look_) for t in more]
            else:
                tracks.append(dict(label=f"{n} {s['name']}", clips=clips, **own, **look_))
        for n, (j, jt) in enumerate(zip(L["joins"], T["joins"]), 1):
            said(done, steps)
            span = jt["start"]["sec"] - j["from"], j["to"] - jt["end"]["sec"]
            y = P.mix(P.sides(x, feats, j["a"], j["b"], by_part if x["joins"][n - 1].get("hand") else get, span=tuple(map(float, span)), T=T))
            top, done = max(top, float(np.abs(y).max(initial=0.0))), done + 1
            if j["why"]:
                f = dest / "As heard" / f"{n:02d} to {n + 1:02d}.flac"
                gain, k = _file(f, y), [float(line.beat(j[e] - zero)) for e in ("from", "to")]
                heard.append(dict(file=f, gain=gain, start=k[0], end=k[1], mode=None, to=y.shape[1] / SR, markers=[(0.0, 0.0), (y.shape[1] / SR, k[1] - k[0])],
                                  label=f"{n} to {n + 1} as heard", **{"from": 0.0}))
        down = min(1.0, 10 ** (PEAK / 20) / max(top, 1e-6))
        tracks += [dict(label="Interludes", clips=[], color=21), dict(label="As heard", clips=heard, color=26, mute=True)]
        main = dict(devices=[_level(down)]) if down < 1 else None
        f = als.write_mashup(dest, dest.name, tracks, L["tempo"][0][1], L["beats"], L["locators"], tempo=L["tempo"], main=main, groups=groups)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)                        # (ours alone: made a moment ago)
        raise
    return dict(dest=str(dest), als=f.name, songs=len(L["songs"]), mb=round(sum(v.stat().st_size for v in dest.rglob("*") if v.is_file()) / 1e6),
                turned_down=round(20 * float(np.log10(down)), 1), start_s=round(L["start_s"], 4), plain=look(x)["plain"])


def _level(gain):
    return _named(als.utility(gain), "Mixtape level")


def room(x):
    """Bytes the set of a judged Mixtape takes at the most."""
    return int(sum(s["duration"] or 0 for s in x["songs"]) * SR * 4 + len(x["joins"]) * 120 * SR * 4 + look(x)["mb"] * 1e6)
