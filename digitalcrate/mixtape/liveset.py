"""The Mixtape as an Ableton Live set: a track per song, its clips tied to the corrected beats, the tempo as automation on the Main track
and nowhere else. Where everything is comes from the timeline, and what a join does from its controls (desk.curves): its faders, knobs and filters, a
take's or moved by hand, become automation on devices you can change. als.write_mashup writes it.

    laid(x, T, feats)    all of it but the sound: dict(songs, tempo, locators, heard)
    write(x, T, feats, get, by_part, folder, name, said)    the set and its files in a folder of their own -> what was written

Live's beats are the timeline's. Its clock starts at the timeline's beat 0, up to a bar before the first sound: start_s is how much. By a bounce, Live
runs a rising tempo late, 4 ms or so for every 3 bpm, and hardly makes it up when the tempo falls: all songs alike, so nothing is heard of it.
A join made of the songs' parts is a plain blend for now, with the bass change in the same bars, and the app's own sound of it lies on a muted
track, "As heard".
"""
import shutil

import numpy as np

from .. import als
from . import desk, numbers as N, preview as P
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
SWEPT = 10.0, 22000.0  # Hz: how far EQ Eight's cutoffs go; there they let everything through
OWN = N.FOLLOWS        # % off its recorded speed up to which a stretch plays like tape: the pitch moves by less than anyone hears
SEAM = 0.5             # beats before a bar line at which a song goes from one warp mode to the other: little happens there (as in whole.pieces)
MIDDLE = 16            # beats a stretch of its own needs
AROUND = N.AROUND      # bars of a join as heard, either side
FAR = 4.0              # % of stretch from which the app's own sound of a join is there to compare
PEAK = -1.0            # dBFS no join goes over
MB_S = 0.09            # MB a second of a song takes as a 16-bit FLAC, about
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


# ------------------------------------------------------------------ the joins

def _plain(x, join):
    """(the Mixtape and the join as Live gets them, what that leaves out: None: nothing). A join of the songs' parts is a plain blend."""
    if not join.get("hand"):
        return x, join, None
    j = dict(join, hand=None, take=0, deck=None, bridge=None, bass=bool(join["on"]), blend="slow" if join["on"] else "fade")
    return dict(x, joins=[j if v is join else v for v in x["joins"]]), j, "it is made of the songs' parts"


def _far(j):
    """What there is to say of a join that is stretched far, or None"""
    far = max(abs(j["tempo"]["change_a"] or 0), abs(j["tempo"]["change_b"] or 0)) if j["on"] else 0.0
    return f"it is stretched by {far:.0f}%, and Live's stretch sounds different" if far > FAR else None


def look(x):
    """What a judged Mixtape would come to, without making anything: dict(plain: as write() says it, mb: about)"""
    told = [(j, w) for j in x["joins"] if (w := _plain(x, j)[2] or _far(j))]
    plain = [dict(a=j["a"], b=j["b"], blend=j["blend"], why=w) for j, w in told]
    secs = sum(240 * ((j["bars"] or 0) + 2 * AROUND) / j["tempo"]["meet"] if j["on"] else (j["secs"] or 0) + 20 for j, _ in told)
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
                  stage) (Hz), echo: _controls' and its cut, or None}]: what moves, [(beat, value)]
        tempo    [(beat, bpm)]
        locators [(beat, name)]
        joins    [{a, b, word, blend, plain: the blend it has in Live, why: what sounds different in Live, or None; from, to: the seconds
                  that "As heard" has of it}]
        start_s  the seconds of Live's clock before the first sound)"""
    line, zero = Tempo([(k, v) for k, _, v in T["tempo"]]), T["tempo"][0][1]
    songs, joins = [], []
    for n, (s, g) in enumerate(zip(T["songs"], x["songs"])):
        f = feats[s["track"]]
        came, goes = T["joins"][n - 1] if n else None, T["joins"][n] if n < len(T["joins"]) else None
        songs.append(dict(track=s["track"], title=f["title"] or f"song {s['track']}", name=" - ".join(v for v in (f["artist"], f["title"]) if v) or f"song {s['track']}",
                          gain=10 ** (float(g.get("gain") or 0) / 20), clips=_clips(s, f, line, zero, came, goes),
                          gains=[], low=[], mid=[], high=[], hp=([], []), lp=([], []), echo=None))
    ends = [0.0] + [(a["end"]["sec"] + b["start"]["sec"]) / 2 for a, b in zip(T["joins"][:-1], T["joins"][1:])] + [T["length"]]
    for n, (j, jt) in enumerate(zip(x["joins"], T["joins"])):
        as_, j2, why = _plain(x, j)
        p = P.place(as_, feats, j["a"], j["b"], T=T)
        for q, (got, song) in enumerate(zip(_controls(p, line, zero), songs[n:n + 2])):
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
        joins.append(dict(a=j["a"], b=j["b"], word=j["word"], blend=j["blend"], plain=j2["blend"], why=why or _far(j),
                          **{"from": max(ends[n], jt["start"]["sec"] - bars[0]), "to": min(ends[n + 1], jt["end"]["sec"] + bars[1])}))
    first = lambda ev: [(ENV_START, ev[0][1])] + ev if ev else None
    for s in songs:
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
        tracks, top, heard = [], 0.0, []
        for n, s in enumerate(L["songs"], 1):
            said(done, steps)
            y = get(s["track"], 0.0, float(feats[s["track"]]["duration"]))
            f = dest / "Songs" / f"{n:02d} {_safe(s['name'])[:100]}.flac"
            gain = _file(f, y) * s["gain"]
            lone = float(np.abs(y).max(initial=0.0)) * s["gain"]
            top, done = max(top, lone), done + 1
            del y
            tracks.append(dict(label=f"{n} {s['name']}", blend=s["blend"], moving=_moving(s), color=(n * 5) % 14, clips=[dict(c, file=f, gain=gain, label=s["title"]) for c in s["clips"]]))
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
        f = als.write_mashup(dest, dest.name, tracks, L["tempo"][0][1], L["beats"], L["locators"], tempo=L["tempo"], main=main)
    except BaseException:
        shutil.rmtree(dest, ignore_errors=True)                        # (ours alone: made a moment ago)
        raise
    return dict(dest=str(dest), als=f.name, songs=len(L["songs"]), mb=round(sum(v.stat().st_size for v in dest.rglob("*") if v.is_file()) / 1e6),
                turned_down=round(20 * float(np.log10(down)), 1), start_s=round(L["start_s"], 4), plain=look(x)["plain"])


def _level(gain):
    return _named(als.utility(gain), "Mixtape level")


def room(x):
    """Bytes the set of a judged Mixtape takes at the most."""
    return int(sum(s["duration"] or 0 for s in x["songs"]) * SR * 4 + len(x["joins"]) * 120 * SR * 4)
