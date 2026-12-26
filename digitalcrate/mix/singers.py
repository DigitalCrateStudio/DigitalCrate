"""Voices for a Vocal Chopper in this mix, to hear and choose from: those you kept that suit it first, then what its deal would draw from (dice.pick)."""
import json
import time

import numpy as np

from .core import _db, _warn
from .prep import library
from .keys import target_key, _parts
from .cycles import stem_target
from .deals import _deal_ctx, _item, _oscon
from .dice import _candidates, kept_voices, scoring, used_songs, WORDS
from ..filecheck import CREDITS      # (what a transcriber writes where nobody sings)
from ..reco import log as RL
from ..reco.voices import said

LOOK = 0.3          # s: how long to look for whole words in songs not looked at before; the rest keep the bars they were scored on
PLACES = 3          # places of one kept song, at most


def chop_voices(state, slot=None, n=8, avoid=(), offset=0, bars=4):
    """-> {voices: [{track, bar0, n (bars), k, semis, artist, title, words (when known), kept, why}], more}: best first, no two of one song in a row.
    avoid: songs to leave out; offset: how many were shown already."""
    n, offset, bars = max(1, min(40, int(n))), max(0, int(offset)), max(1, min(16, int(bars)))
    lib, con = library(), _db()
    sco = scoring(con, "vocals")
    own, state = {int(p["track"]) for sid, _, p in _parts(state, lib) if sid.startswith(f"{slot}~")}, _without(state, slot)
    target = target_key(state, skip=slot, lib=lib)
    tgt = stem_target(state, bars, slot, lib, con)
    skip = {int(t) for t in avoid if str(t).isdigit()} | own | {int(p["track"]) for sid, _, p in _parts(state, lib) if sid != slot} | used_songs(state, con)
    held = kept_voices(state, slot, bars, lib, con, sco, target, tgt, skip)
    turns, count = [], {}
    for c, place in held:                      # (a song's best place first, its others after every song had a turn)
        if count.get(c[1], 0) < PLACES and not any(o[1] == c[1] and abs(o[2] - c[2]) < bars for _, o, _ in turns):
            count[c[1]] = count.get(c[1], 0) + 1
            turns.append((count[c[1]], c, place))
    turns.sort(key=lambda t: (t[0], -t[1][0]))
    found = [(c, place) for _, c, place in turns]
    seen = {c[1] for c, _ in found}
    rest = _candidates("vocals", state, lib, sco["taste"], target, np.asarray(sco["w"]), bars, skip | seen, slot=slot, plus=sco["plus"], con=con, tgt=tgt,
                       free_tempo=True, voices=sco.get("voices"))
    for c in sorted(rest, key=lambda c: -c[0]):
        if c[1] not in seen:
            seen.add(c[1])
            found.append((c, None))
    out, t0 = [], time.monotonic()
    for c, place in _apart(found)[offset:offset + n]:
        _, t, b, semis, _, k, _ = c
        m = lib[t]
        if (place is None or place["at"] is None) and time.monotonic() - t0 < LOOK:
            try:
                b = WORDS["bars"](t, b, bars, m["bars"])[0]
            except Exception:       # (its audio can't be read: the bars as scored)
                pass
        why = said(place) if place else "fits this mix, at its own pitch" if not semis else "fits this mix"
        at = lambda x: float(np.interp(x, np.arange(len(m["bars"])), m["bars"]))
        words = _sung(con, t, at(b), at(b + bars))
        out.append(dict(track=t, bar0=b, n=bars, k=k, semis=int(semis), artist=m["artist"], title=m["title"], kept=place is not None, why=why, **({"words": words} if words else {})))
    return dict(voices=out, more=len(found) > offset + n)


def _without(state, slot):
    """The mix without a chopper and the loops of it the page sends beside it (slot~0, slot~1...): what its voices are to suit."""
    return dict(state, slots={k: p for k, p in (state.get("slots") or {}).items() if k != slot and not str(k).startswith(f"{slot}~")})


def _apart(found):
    """In the same order, but no two of one song in a row while another can come between."""
    out, left = [], list(found)
    while left:
        i = next((i for i, (c, _) in enumerate(left) if not out or c[1] != out[-1][0][1]), 0)
        out.append(left.pop(i))
    return out


def _sung(con, track, a, b, most=10):
    """The words sung between a and b (s) of a song, as far as its samples were transcribed, or None."""
    try:
        rows = con.execute("SELECT s.start, w.words FROM words w JOIN samples s ON s.id = w.sample_id WHERE s.track_id=? AND s.start<? AND s.start+s.dur>?", (int(track), b, a)).fetchall()
    except Exception:      # (nothing transcribed in this library)
        return None
    best = []
    for start, text in map(tuple, rows):
        try:
            got = [str(w).strip() for w, u, v in json.loads(text or "[]") if start + float(u) >= a - 0.1 and start + float(v) <= b + 0.1 and str(w).strip()]
        except (TypeError, ValueError):
            continue
        if not CREDITS.search(" ".join(got)):
            best = max(best, got, key=len)
    return " ".join(best[:most]) + ("\u2026" if len(best) > most else "") if best else None


DID = ("next", "choose", "heart", "unheart")


def voice_log(state, slot, did, voice, instead=None, offered=(), semis=None):
    """What you did with a chopper's voices, with the mix you did it in, so a later choice can learn which voice suits which mix: next (this voice put
    in another's place, unheard), choose (picked from the list), heart, unheart. voice, instead: {track, bar0, n}; offered: the list it was picked
    from, as shown. -> the impression's id, or None when it couldn't be written (never an error: nothing waits for it)."""
    part = lambda v: _item("vocals", v["track"], v.get("bar0") or 0, v.get("n") or 4)
    try:
        if did not in DID or not isinstance(voice, dict) or voice.get("track") is None:
            return None      # (a bounced loop has no song's bars to name)
        lib, state = library(), _without(state, slot)
        ctx = _deal_ctx(state, slot, "vocals", int(voice.get("n") or 4), target_key(state, skip=slot, lib=lib), lib)
        ctx.update(did=did, kept=bool(voice.get("kept")), semis=voice.get("semis") if semis is None else semis)
        if isinstance(instead, dict) and instead.get("track") is not None:
            ctx["instead"] = RL.key(part(instead))
        shown = [dict(item=part(v), score=None, p=None, kept=bool(v.get("kept")), semis=v.get("semis")) for v in list(offered or ())[:40] if isinstance(v, dict) and v.get("track") is not None]
        con = _oscon()
        try:
            return RL.impression(con, "mashup.voices", ctx, shown, part(voice), dict(model="singers.chop_voices"))
        finally:
            con.close()
    except Exception as e:
        _warn("voice log", e)
        return None
