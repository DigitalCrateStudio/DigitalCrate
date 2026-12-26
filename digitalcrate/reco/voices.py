"""Which songs' vocals stems have a voice in them, and the voices you kept (mix/dice.py, mix/singers.py; the switch: reco.live, voices).

Every separated song has a vocals stem, sung in or not: what the separator found that was most like a voice, a trumpet or the leftovers of a synth.
A stem's activity is measured against its own loudness, so 30 dB of nothing counts as singing all through. The deal liked such stems: it landed on
one 30% of the time, though they are a fifth of the songs (429 songs, 26 mixes, Dec 2026).

    there(track, meta)      False when the stem holds almost no voice: nearer to an instrument than to singing by the sound model (singing.json: a
                            direction in CLAP space), very far under the rest of the song, or well under it with little that sounds sung, or never pitched
    Voices(con).none        the songs without one. A voice you kept always is one
    Voices(con).places      the voices you kept that can be dealt again: {track: [{at: s of the song or None, hearted, mixes}]}
    far(semis)              what a shift costs a voice, beyond what it costs any part: nothing within a semitone, then FAR_COST a semitone

The rule for no voice catches 9 of 57 songs whose vocals were turned down and 2 of 43 kept, and lets quiet singers through (a harder one, everything
12 dB under, caught 13 and 4); it was set on these same songs.

Tried and left out: a lean toward voices that sound like those you kept. It separated kept songs from refused ones a little (AUC 0.69 [0.55, 0.79],
no artist on both sides), but heard blind in four mixes it dealt no better voices (1 yes, 1 maybe, 2 no against 3, 2, 3 without it). What decided
most was the voice's mood against the mix. In that test every yes was within a semitone of its own pitch. Held notes, whole words and how clean
the stem is told nothing."""
import json
from pathlib import Path

import numpy as np

LEVEL, FAR, SUNG, VOICED = -12.0, -20.0, 0.1, 0.02      # (dB under the rest: with little that sounds sung (SUNG), or whatever it sounds like)
FAR_COST = 0.75
KINDS = ("Vocals", "Vocal Atmospheres")
_VOICED, _MADE = {}, {}
_DIR = None


def _direction():
    global _DIR
    if _DIR is None:
        from .. import config as C
        d = json.loads(Path(__file__).with_name("singing.json").read_text())
        _DIR = np.asarray(d["direction"], float) if d["model"] == C.CLAP_MODEL else np.zeros(0)
    return _DIR


def _voiced(track):
    """The share of the song its vocals stem is pitched, from its contour; None while that isn't tracked."""
    from ..mix import core
    from ..mix.render import CONTOUR_V
    f = core.DIR / f"t{int(track)}" / f"vocals-f0v{CONTOUR_V}.npy"
    try:
        at = f.stat().st_mtime_ns
        if _VOICED.get(f, (0,))[0] != at:
            _VOICED[f] = at, float((np.load(f) > 0).mean())
        return _VOICED[f][1]
    except (OSError, ValueError):
        return None


def there(track, meta):
    level = meta.get("level") or {}
    rest = [level[s] for s in ("drums", "bass", "other") if level.get(s) is not None]
    under = level["vocals"] - 10 * np.log10(sum(10 ** (v / 10) for v in rest)) if level.get("vocals") is not None and rest else 0.0
    if under < FAR:
        return False
    v = _voiced(track)
    if v is not None and v < VOICED:
        return False
    from ..mix.dice import _emb
    e, d = _emb(track, "vocals"), _direction()
    sung = float(e @ d) if len(d) and np.any(e) else None
    return sung is None or not (sung < 0 or under < LEVEL and sung < SUNG)


def kept(con):
    """What you kept a voice of -> ({song: {bar it was used from, or None (all of it): the mixes}}: vocals stems in saved mixes, alone or in a chopper;
    {sample: the mixes it is in}, every kind of sample; the favorites' paths; {song: the bars of its vocals you hearted}: Layers)"""
    songs, paths = {}, {}

    def rows(q):
        try:
            return con.execute(q).fetchall()
        except Exception:      # (a table this library doesn't have yet)
            return []
    for name, text in map(tuple, rows("SELECT name, state FROM stem_mixes")):
        use = lambda t, bar, name=name: songs.setdefault(int(t), {}).setdefault(bar, set()).add(name)
        try:
            st = json.loads(text)
        except (TypeError, ValueError):
            continue
        for src in [st, *(x for x in st.get("snaps") or [] if isinstance(x, dict))]:
            for p in (src.get("slots") or {}).values():
                if not isinstance(p, dict):
                    continue
                if p.get("stem") == "vocals" and p.get("track") is not None:
                    use(p["track"], p.get("bar0") or 0)
                for q in (p.get("loops") or []) if p.get("from") == "vocals" else []:
                    if q and q.get("track") is not None and not q.get("bounce"):
                        use(q["track"], None if (q.get("n") or 0) > 16 else q.get("bar0") or 0)
                if p.get("sample"):
                    paths.setdefault(str(p["sample"]), set()).add(name)
    hearts, loved = {str(p) for (p,) in map(tuple, rows("SELECT path FROM favorites"))}, {}
    for (text,) in map(tuple, rows("SELECT part FROM mash_layers WHERE fav=1")):
        try:
            p = json.loads(text)
        except (TypeError, ValueError):
            continue
        if p.get("stem") == "vocals" and p.get("track") is not None and not p.get("bounce"):
            loved.setdefault(int(p["track"]), set()).add(p.get("bar0") or 0)
        elif p.get("sample"):
            hearts.add(str(p["sample"]))
    return songs, paths, hearts, loved


def _starts(con, paths):
    """Where in its song each sample starts (s) -> {path: s}"""
    out = {}
    for i in range(0, len(paths), 400):
        some = paths[i:i + 400]
        out.update({p: float(s) for p, s in map(tuple, con.execute(f"SELECT path, start FROM samples WHERE path IN ({','.join('?' * len(some))})", some)) if s is not None})
    return out


def said(place):
    """Why a kept voice is offered, in a few words."""
    n = place["mixes"]
    return "you hearted it" if place["hearted"] else f"used in {'one' if n == 1 else n} of your mixes"


class Voices:
    def __init__(self, con, lib):
        from .items import Items
        songs, used, hearts, loved = kept(con)
        paths = set(used) | hearts
        items = Items(con) if paths else None      # (a library may have no samples yet)
        meta = {p: items._samples()["meta"].get(p) or {} for p in paths}
        paths = sorted(p for p, m in meta.items() if m.get("category") in KINDS)
        self.songs = set(songs) | set(loved) | {meta[p]["track"] for p in paths}
        self.places = {}
        for t in {*songs, *loved}:
            if t in lib and "vocals" in lib[t]["stems"]:
                nb, use, hearted = len(lib[t]["bars"]), songs.get(t, {}), loved.get(t, set())
                self.places[t] = [dict(at=None if b is None else float(np.interp(b, np.arange(nb), lib[t]["bars"])), hearted=b in hearted, mixes=len(use.get(b, ())))
                                  for b in dict.fromkeys([*use, *sorted(hearted)])]
        start = _starts(con, [p for p in paths if meta[p]["track"] in lib and "vocals" in lib[meta[p]["track"]]["stems"]])
        for p, at in start.items():
            self.places.setdefault(meta[p]["track"], []).append(dict(at=at, hearted=p in hearts, mixes=len(used.get(p) or ())))
        self.none = {t for t, m in lib.items() if "vocals" in m["stems"] and t not in self.songs and not there(t, m)}     # (a voice you kept is one)

    def about(self):
        return dict(kept=len(self.places), without=len(self.none))


def far(semis):
    return FAR_COST * max(0, abs(semis) - 1)


def voices(con, lib):
    """Voices, made again when a mix is saved, a voice hearted (or not any more) or a song prepared."""
    from ..mix.dice import _sig
    try:
        hearts = tuple(con.execute("SELECT COUNT(*), SUM(fav), MAX(updated_at) FROM mash_layers").fetchone())
    except Exception:      # (no Layers yet)
        hearts = None
    key = (_sig(con, "stem_mixes", "favorites", "samples"), hearts, len(lib), id(lib))
    if _MADE.get("key") != key:
        _MADE.update(key=key, made=Voices(con, lib))
    return _MADE["made"]
