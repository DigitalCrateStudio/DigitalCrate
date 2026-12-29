"""A Step Slicer as something to play in Live (export slicers="chops"): a Drum Rack with a Simpler per chop, and a MIDI
clip that plays the slicer's sequence.

The model (the page's, see loops._skip_shape): the cycle is n bars of res steps a bar; seq[s] is the layer (loop) that
plays step s, or a rest; that layer's order[s] (when it has one) is which of its own chops sits there (-1: none),
else the chop is its own step s. One pad per distinct (layer, chop[, reversed]) used, its Simpler playing that slice of
the layer's rendered loop, and one note per lit step.

The slicer's per-pass variation, in Live 12's own terms (p.cond[s] = {w, ab, fx, fw, fxn}, any of it missing):
  w         a step's chance (0..1, 1 when missing): the note's Probability (Live 12 MIDI note attribute).
  (a step's chance missing plays the first other layer that sounds at that step, as a second note at 1 - w.)
  fx, fw    a step's stutter or reverse, with the chance fw (1 when missing) that it plays in place of the plain step: two
            notes, the plain one at w x (1 - fw) and the effect's at w x fw. Live's own file format for a Play One
            probability group was not found in any file of Live 12 (its set files hold an empty NoteProbabilityGroups
            only), so the two are written as complementary Probabilities, which is not exactly Play One: they are
            independent chances (both can sound, or neither).
  ab        "A:B" ([a, b], a counted from 1): the step plays on pass a of every b, "fill" on pass k where k % F == F - 1 for
            the track's Fill every F (as the slicer plays it: slicetune.skip_step_pass), "nofill" on all the others. Live has no such condition, so the clip is written for P passes (passes) and the notes that
            do not play on a pass are left out of it.
  fxn       how many repeats a stutter has (default 4); the repeats are short notes in the step.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

from .. import config as C
from . import slicetune
from .kinds import CHOPPER, feel_offset_gain, shot_feel, slicer_kind

STUTTER_N = 4
# How loud a Simpler plays by velocity: a straight line in dB, 0.4 dB a step at Vel > Vol 100% and in proportion under it, turning about
# velocity 70 (a bounce from Live 12: a tone at eight velocities and 100, 50 and 25%, none more than 0.01 dB off the line).
VEL_DB, VEL_MID = 0.4, 70
CHOP_VEL = 0.5     # Sample Chops' Vel > Vol: 0.2 dB a step, down to 25 dB under full
CHOP_VOL = -CHOP_VEL * VEL_DB * (127 - VEL_MID)   # dB: the Simpler's Volume with it (-11.4), so that velocity 127 is the chop as it is
NOTE_VEL = 100


def _cond(p, s):
    """Step s's condition as a dict ({} when it has none): the track's own (acond) under the step's own."""
    ac = slicetune.skip_cond_clean(p.get("acond"))
    if ac:
        own = _cond(dict(p, acond=None), s)
        return slicetune.skip_cond_merge(ac, slicetune.skip_cond_clean(own) if own else None) or {}
    c = p.get("cond")
    try:
        x = c.get(s, c.get(str(s))) if isinstance(c, dict) else c[s] if isinstance(c, (list, tuple)) and s < len(c) else None
    except (TypeError, IndexError):
        x = None
    return x if isinstance(x, dict) else {}


def _ab_cond(p, s):
    """Step s's A:B or fill condition alone as the resolver reads it ({"ab": [a, b] | "fill" | "nofill"}), or None. Its
    Probability and effect are written as Live's own, not drawn here."""
    return slicetune.skip_cond_clean({"ab": _cond(p, s).get("ab")})


def _track(p):
    """The track's Variations as the resolver reads them, with the fill (Fill every 0|2|4|8) and the seed only."""
    t = slicetune.skip_track(p)
    return {"fill": t["fill"], "seed": t["seed"]}


def passes(p):
    """How many passes the clip is written for: slicetune.skip_passes of the steps' A:B conditions and the track's Fill
    every (the audio render and the slicer's playback count them the same), at most 8 (1 when none). The audio render
    plays the same cycle P times round."""
    steps = max(1, int(p.get("n") or 1)) * max(1, int(p.get("res") or 16))
    effs = [{"fx": [e for e in slicetune.skip_fx_list(_cond(p, s)) if e.get("ab")]} for s in range(steps)]   # (an effect's own loops count too)
    return slicetune.skip_passes([_ab_cond(p, s) for s in range(steps)] + [slicetune.skip_cond_clean(e) for e in effs], _track(p), steps)


def _plays(p, s, t):
    """Whether step s's A:B or fill condition lets it play on pass t (0-based): slicetune.skip_step_pass, where a fill is
    pass k with k % F == F - 1 for the track's Fill every F."""
    c = _ab_cond(p, s)
    if c is None:
        return True
    tr = _track(p)
    return slicetune.skip_step_pass(c, tr["seed"], t, s, tr["fill"])["plays"]


def _sounds(q):
    """Whether a layer has audio to play: a song's bars, or a bounce (a library loop, which may have no song)."""
    return bool(q.get("bounce")) or q.get("track") is not None


def _chance(x, default=1.0):
    try:
        return max(0.0, min(1.0, float(default if x is None else x)))
    except (TypeError, ValueError):
        return default


def empty_map(y, steps, frm):
    """Which of a layer's chops are empty (silent) in its loop y (2, N): loops.skip_empty, the page's skEmpty
    (studio.js). -> [bool] * steps (True: empty)"""
    from .loops import skip_empty
    return skip_empty(y, frm, steps)


def plan(p, ok=None, *, bpm=120):
    """The slicer's clip as a plan: {steps, res, P, beats, hits: [{t (beat), len (beats), layer, chop, step, kind, prob}]},
    for the passes' P. kind: "" the chop, "rev" its reversed pad, "stut" its stutter's pad (a repeat is the chop again,
    on a pad of its own so it never doubles the plain note). A rest, a layer with no loop, a chop taken out (-1) and a
    step whose chance is 0 play nothing.
    ok(layer, step): whether that layer sounds at that step (not silent: the page's skOk). With it, a step whose chance w
    is under 1 also has a second note on the first other layer that sounds there, at 1 - w: where the chance misses,
    the slicer plays that layer (skAlt). Two independent Probabilities, not a Play One group."""
    from .loops import _skip_shape
    n, res, loops, seq, frm = _skip_shape(p)
    steps = n * res
    P = passes(p)
    seed = _track(p)["seed"]
    sb = 4.0 / res   # (a step in beats)
    hits = []

    def chop_at(i, s):
        o = loops[i].get("order")
        return o[s] if o else s

    for t in range(P):
        for s in range(steps):
            i = seq[s] if s < len(seq) else None
            if isinstance(i, bool) or not isinstance(i, (int, np.integer)) or not 0 <= i < len(loops) or not _sounds(loops[i]):
                continue
            i = int(i)
            c = chop_at(i, s)
            if c < 0:
                continue
            x = _cond(p, s)
            if not _plays(p, s, t):
                continue
            w = _chance(x.get("w"))
            if w <= 0:
                continue
            effs = [e for e in (slicetune.skip_fx_clean(e) for e in slicetune.skip_fx_list(x)) if e and slicetune.skip_ab_on(e.get("ab"), t, _track(p)["fill"])]   # (its effects this pass: each on its own passes, at its own chance)
            t0 = (t * steps + s) * sb
            plain = w
            for e in effs:
                if e["fx"] in ("reverse", "stutter"):   # (these take the plain step's place when they come)
                    plain *= 1 - _chance(e.get("fw"))
            if plain > 0:
                hits.append(dict(t=t0, len=sb * 0.98, layer=i, chop=c, step=s, kind="", prob=plain))
            for e in effs:
                fw = _chance(e.get("fw"))
                if fw <= 0:
                    continue
                if e["fx"] == "repeat":   # (the hit again on the next step, where that rests: an extra note at the effect's chance)
                    if s + 1 < steps and not (s + 1 < len(seq) and isinstance(seq[s + 1], (int, np.integer)) and not isinstance(seq[s + 1], bool) and seq[s + 1] >= 0):
                        hits.append(dict(t=(t * steps + s + 1) * sb, len=sb * 0.98, layer=i, chop=c, step=s + 1, kind="", prob=w * fw))
                elif e["fx"] == "reverse":
                    hits.append(dict(t=t0, len=sb * 0.98, layer=i, chop=c, step=s, kind="rev", prob=w * fw))
                elif e["fx"] == "stutter":
                    try:
                        k = max(2, min(16, int(e.get("fxn") or STUTTER_N)))
                    except (TypeError, ValueError):
                        k = STUTTER_N
                    for j in range(k):
                        hits.append(dict(t=t0 + j * sb / k, len=sb / k * 0.9, layer=i, chop=c, step=s, kind="stut", prob=w * fw))
            if w < 1 and ok is not None:   # (the chance misses: another layer that sounds here plays instead)
                q = next((q for q in slicetune.skip_alt_order(seed, t, s, len(loops))
                          if q != i and _sounds(loops[q]) and chop_at(q, s) >= 0 and ok(q, s)), None)
                if q is not None:
                    hits.append(dict(t=t0, len=sb * 0.98, layer=q, chop=chop_at(q, s), step=s, kind="", prob=1 - w))
    hits = _felt(p, hits, seq, steps, sb, bpm, P)
    return dict(steps=steps, res=res, P=P, beats=P * n * 4.0, hits=hits)


def _felt(p, hits, seq, steps, sb, bpm, passes):
    """Fit subdivisions between shifted grid edges. Strength belongs to the whole run."""
    from .loops import _skip_feel
    F = _skip_feel(p, steps)
    local = shot_feel(p)
    if not F and not local:
        return hits
    rate = bpm / 60
    edges = [feel_offset_gain(local, s, sb / rate) for s in range(steps)]
    line = [j if isinstance(j, int) and not isinstance(j, bool) else -1 for j in (list(seq[:steps]) + [-1] * steps)[:steps]]
    at = {}
    if F or local.get("shotDynamics"):
        for s0, length, _, vel in slicetune.skip_feel_runs(line, F or dict(acc=[0] * steps, accAmt=0)):
            for s in range(s0, s0 + length):
                at[s] = vel * edges[s0][1]
    for h in hits:
        s = h["step"]
        if s in at or local.get("shotDynamics"):
            h["vel"] = max(1, min(127, round(NOTE_VEL * at.get(s, edges[s][1]))))
        if local.get("shotSwing") or local.get("shotTime"):
            start = edges[s][0] * rate
            end = edges[(s + 1) % steps][0] * rate
            fraction = h["t"] / sb - np.floor(h["t"] / sb + 1e-9)
            h["t"] = (h["t"] + start + fraction * (end - start)) % (passes * steps * sb)
            h["len"] *= 1 + (end - start) / sb
    return hits


def _layer_audio(p, i, bpm, groove=None, key=None):
    """Layer i's loop as the audio render plays it (loops.skip_layer, which skip_loop plays: rendered at the tempo,
    level-matched, its Transients; a bounced layer, the bounce at the tempo and in the key), a (2, N) float32; None when
    it cannot be rendered. The second value says whether its chops come in step order (a sung loop): never for a Step
    Slicer, whose chops are its loop's own (a drawn melody is a Vocal Chopper's: build_chopper)."""
    from . import loops as L
    n, res, loops, seq, frm = L._skip_shape(p)
    y, _ = L.skip_layer(loops[i], frm, n, bpm, key or p.get("key"), groove, L.clean_tenv(p.get("tenv")))
    return y, False


def simpler(path, dest, start, end, name, reverse=False, release=4):
    """A Simpler (Live's own default preset, a sample part from one of its factory presets) playing frames start..end of
    a WAV under dest, once per note (Classic mode, no loop, a short release, 4 ms unless given, so a short note ends cleanly), at 0 dB with
    the velocity changing nothing. reverse: Simpler's own Reverse. -> the OriginalSimpler element"""
    import re
    import xml.etree.ElementTree as ET
    import soundfile as sf
    from .. import ableton, als
    x, part = ableton._simpler_templates()
    info = sf.info(str(path))
    root = ET.fromstring(x.split("?>", 1)[1])
    dev = root[0] if root.tag == "Ableton" else root
    pe = ET.fromstring(part)
    ref = pe.find("SampleRef")   # (the preset's own reference, pointed at our file; where it was found is not ours to keep)
    als._sample_ref(ref, path, dest)
    for c in list(ref.find("SourceContext") if ref.find("SourceContext") is not None else ()):
        ref.find("SourceContext").remove(c)
    als._set(pe, "Name", name)
    als._set(pe, "SampleStart", int(start)); als._set(pe, "SampleEnd", int(end))
    als._set(pe, "SustainLoop/Start", int(start)); als._set(pe, "SustainLoop/End", int(end)); als._set(pe, "SustainLoop/Mode", 0)
    als._set(pe, "ReleaseLoop/Start", int(start)); als._set(pe, "ReleaseLoop/End", int(end))
    wm = pe.find("SampleWarpProperties/WarpMarkers")
    for c in list(wm):
        wm.remove(c)
    for e in pe.iter("UserOnsets"):
        for c in list(e):
            e.remove(c)
    parts = dev.find("Player/MultiSampleMap/SampleParts")
    for c in list(parts):
        parts.remove(c)
    parts.append(pe)
    als._set(dev, "Player/Reverse/Manual", "true" if reverse else "false")
    als._set(dev, "Globals/PlaybackMode", 0)
    als._set(dev, "Player/LoopModulators/LoopOn/Manual", "false")
    als._set(dev, "VolumeAndPan/Volume/Manual", 0)
    als._set(dev, "VolumeAndPan/VolumeVelScale/Manual", 0)
    als._set(dev, "VolumeAndPan/Envelope/ReleaseTime/Manual", release)
    als._set(dev, "UserName", name)
    lp = dev.find("LastPresetRef")
    if lp is not None:
        for c in list(lp):
            lp.remove(c)
        ET.SubElement(lp, "Value")
    return dev


def chop_velocity(v):
    """The velocity that plays a note of Sample Chops at its strength v (its sound times v / 127), to 0.1 dB; under 7 it is as quiet
    as velocity goes, 25 dB down."""
    return max(1, min(127, int(round(127 + 20 * np.log10(v / 127) / (CHOP_VEL * VEL_DB)))))


def _chop_simpler(path, dest, start, end, name, env, semis=0):
    """simpler(), with Sample Chops' envelope ({a, dc, s, r}, seconds and 0..1: schop.clean_adsr, straight lines as the
    mixer's), its Transpose at semis (played faster or slower, as tape) and the velocity setting how loud it is."""
    from .. import als
    dev = simpler(path, dest, start, end, name, release=round(env["r"] * 1000, 3))
    at = "VolumeAndPan/Envelope/"
    for k, v in (("AttackTime", env["a"] * 1000), ("DecayTime", env["dc"] * 1000)):
        als._set(dev, f"{at}{k}/Manual", round(max(0.1, v), 3))
    als._set(dev, f"{at}SustainLevel/Manual", max(0.0003162277571, env["s"]))
    for k in ("AttackSlope", "DecaySlope", "ReleaseSlope"):
        als._set(dev, f"{at}{k}/Manual", 0)
    als._set(dev, "Pitch/TransposeKey/Manual", int(semis))
    als._set(dev, "VolumeAndPan/VolumeVelScale/Manual", CHOP_VEL)
    als._set(dev, "VolumeAndPan/Volume/Manual", round(CHOP_VOL, 3))
    return dev


def build_schop(p, bpm, parts, reg, dest, *, passes=None, pass_offset=0):
    """Sample Chops' pads and notes: a pad for each chop the lane plays, one for every pitch it plays it at. The first is on
    the chop's own key (C3 + its place among the sixteen; its own pitch before a note's), the others, and a chop cut
    another way in a later section, on the keys after those. A pad's Simpler plays the song's sixteen bars with the part's
    envelope; a moved chop plays its own piece of the song or, as tape, the same file with the Simpler's Transpose set
    (21 semitones at most, of the 48 it has); one that loops plays a file with its rounds written out, long enough for the
    longest note. A note's strength is in its velocity (chop_velocity). A note lasts until its chop is let go (schop.lane_notes:
    the next note at the latest), so its release rings on under the next chop as in the mixer. The clip holds as many times
    round the lane as its rules take (schop.lane_passes, or as said), each note where Feel puts it; one that comes before
    the clip begins starts with it. Uneven strengths can go over full: such a part's pads are that much louder, its
    velocities lower.
    -> (notes [(beat, pad note, beats, velocity, probability)], beats)"""
    import soundfile as sf
    from ..export import _safe
    from . import schop as SC
    song = p.get("song") or {}
    base = _safe("Sample Chops - " + " - ".join(x for x in (song.get("artist"), song.get("title")) if x))[:56]
    way, fade, env = SC.chop_ways(p)
    coff, lane = SC.chop_shifts(p)[2], SC.lane_hits(p, bpm, passes, pass_offset)
    beats, over = SC.lane_bars(p) * 4.0 * (passes or SC.lane_passes(p)), 1 + 0.15 * shot_feel(p).get("shotDynamics", 0)
    mix, times, moved = SC.chops_mix(p, bpm), SC.chop_times(p, SC.sample_bpm(p, bpm)), SC.moved_chops(p, bpm, lane)

    def keep(y):
        f = parts / f"{base} {hashlib.sha1(np.ascontiguousarray(y).tobytes()).hexdigest()[:8]}.wav"
        if not f.exists():
            sf.write(str(f), y.T, C.SR, subtype="FLOAT")
        return f

    longest = max([SC.SC_LANE * 240.0 / bpm] + [h[3] for h in lane])
    pads = {}
    for j, move in sorted({(j, move) for _, j, move, *_ in lane}, key=lambda x: (x[1] != coff[x[0]], x)):   # (first the chops at their own pitch: their own keys)
        rate, src, c = SC.chop_rate(p, move), mix, times[j]
        if (j, move) in moved:
            src, at = moved[j, move]
            c = SC.moved_times(c, at, C.SR)
        if way in ("loop", "pong"):
            n = int(np.ceil((longest + env["r"]) * rate * C.SR))
            f, a, b = keep(SC.chop_audio(src, C.SR, c, way, fade, n).astype(np.float32)), 0, n - 1
        else:
            f, a = keep(src), int(round(c["a"] * C.SR))
            b = min(src.shape[1], int(round((c["b"] + env["r"] * rate) * C.SR)) + 1) - 1
        semis = move if SC.as_tape(p, move) else 0
        k = (str(f), a, b, semis, tuple(sorted(env.items())), over)
        if k not in reg["keys"]:
            own = (j, "own") not in reg["keys"]
            note = 60 + j if own else max([60 + SC.SC_KEYS - 1] + [x["note"] for x in reg["pads"]]) + 1
            if own:
                reg["keys"][j, "own"] = note
            if note <= 127:
                nm = f"chop {j + 1}" + (f" {move:+d} st" if move else "")
                reg["pads"].append(dict(name=nm, file=f, note=note, gain=over, mute=False,
                                        device=lambda f=f, a=a, b=b, nm=nm, semis=semis: _chop_simpler(f, dest, a, b, nm, env, semis)))
            reg["keys"][k] = note if note <= 127 else None
        pads[j, move] = reg["keys"][k]
    notes = []
    for s, j, move, off, vel, late, gain in lane:
        t0, t1 = s / 4 + late * bpm / 60, s / 4 + (late + off) * bpm / 60
        if pads[j, move] is not None:
            notes.append((max(0.0, t0), pads[j, move], min(t1, beats) - max(0.0, t0) if late else min(off * bpm / 60, beats - s / 4), chop_velocity(vel * gain / over), 1.0))
    return notes, beats


def _fixed_plan(p, empty, passes, pass_offset, *, bpm=120):
    """Use the audio renderer’s seeded decisions and local note times for this pass range."""
    from . import loops as L
    n, res, layers, seq, _ = L._skip_shape(p)
    steps, sb = n * res, 4.0 / res
    var = L._skip_vars(p, steps)
    track = slicetune.skip_track(var)
    count = passes or slicetune.skip_passes(var.get("cond"), track, steps)
    line = [j if isinstance(j, int) and not isinstance(j, bool) else -1
            for j in (seq[:steps] + [-1] * steps)[:steps]]
    state = dict(track, seq=line, cond=var.get("cond"),
                 layers=[dict(order=q.get("order"), em=empty.get(i, [True] * steps))
                         for i, q in enumerate(layers)])
    hits = []
    for k in range(count):
        r = slicetune.skip_repeats(slicetune.skip_vary(state, k + pass_offset), state)
        notes = []
        for step, i in enumerate(r["seq"]):
            if i not in empty:
                continue
            order = r["orders"][i] or layers[i].get("order")
            chop = order[step] if order else step
            if chop < 0:
                continue
            fx = r["fx"][step]
            stutter = slicetune.skip_fx_of(fx, "stutter")
            repeat = stutter["n"] if stutter else 1
            kind = "rev" if slicetune.skip_fx_of(fx, "reverse") else "stut" if stutter else ""
            for j in range(repeat):
                notes.append(dict(t=(k * steps + step + j / repeat) * sb, len=sb / repeat * (.9 if stutter else .98),
                                  layer=i, chop=chop, step=step, kind=kind, prob=1., decay=.8 ** j))
        for h in _felt(p, notes, r["seq"], steps, sb, bpm, count):
            h["vel"] = max(1, round(h.get("vel", NOTE_VEL) * h.pop("decay")))
            hits.append(h)
    return dict(steps=steps, res=res, P=count, beats=count * n * 4., hits=hits)


def build(p, bpm, parts, reg, dest, groove=None, key=None, label="", *, passes=None, pass_offset=0, fixed=False):
    """A slicer slot's pads and notes. reg: the track's {pads, keys, files} shared by every section it plays in (a chop
    of the same loop is one pad). The layers' loops are written under parts. -> (notes [(beat, pad note, beats, velocity,
    probability)], beats), notes only for pads that could be made (a layer that cannot be rendered plays nothing)."""
    if slicer_kind(p) == CHOPPER:   # (a Vocal Chopper: its own pads, its chops)
        return build_chopper(p, bpm, parts, reg, dest, groove=groove, key=key,
                             passes=passes if fixed else None, pass_offset=pass_offset if fixed else 0, fixed=fixed)
    import soundfile as sf
    from ..ableton import BASE_NOTE
    from ..export import _safe
    from . import loops as L
    n_, res_, loops_, _seq, frm = L._skip_shape(p)
    steps = n_ * res_
    base = " - ".join(x for x in (p.get("artist"), p.get("title")) if x) or "Step Slicer"
    audio, empty = {}, {}
    for i, q in enumerate(loops_):
        if not _sounds(q):
            continue
        gain = None
        if fixed:
            y, gain = L.skip_layer(q, frm, n_, bpm, key or p.get("key"), groove, L.clean_tenv(p.get("tenv")))
            if y is None:
                raise ValueError(f"Cannot render Step Slicer layer {i + 1} for fixed MIDI. Check the source media.")
            tuned = False
        else:
            y, tuned = _layer_audio(p, i, bpm, groove, key)
        if y is None:
            continue
        h = hashlib.sha1(y[:, ::97].tobytes()).hexdigest()[:8]
        f = parts / (_safe(f"Slicer - {base}")[:56] + f" L{i + 1} {h}.wav")
        if not f.exists():
            sf.write(str(f), y.T, C.SR, subtype="FLOAT")
        audio[i] = (f, y.shape[1], tuned)
        empty[i] = empty_map(y / gain if gain else y, steps, frm)

    def ok(q, s):   # (a layer sounds at a step: its chop there is not empty; one with no audio does not)
        if q not in audio:
            return False
        o = loops_[q].get("order")
        c = s if audio[q][2] else (o[s] if o else s)
        return c >= 0 and not empty[q][c]

    pl = _fixed_plan(p, empty, passes, pass_offset, bpm=bpm) if fixed else plan(p, ok, bpm=bpm)
    notes = []
    for h in pl["hits"]:
        i, kind = h["layer"], h["kind"]
        if i not in audio:
            continue
        f, N, tuned = audio[i]
        cc = h["step"] if tuned else h["chop"]   # (a sung loop comes cut in step order: the chop is the step it plays in)
        k = (str(f), cc, kind)
        if k not in reg["keys"]:
            note = BASE_NOTE + len(reg["pads"])
            if note > 127:
                if fixed:
                    raise ValueError("Fixed MIDI needs more pads than this track allows. Render this pattern as audio.")
                reg["keys"][k] = None
            else:
                a, b = int(round(cc * N / steps)), int(round((cc + 1) * N / steps)) - 1
                nm = f"L{i + 1} chop {cc + 1}" + {"rev": " rev", "stut": " stutter"}.get(kind, "")
                reg["pads"].append(dict(name=nm, file=f, note=note, gain=1.0, mute=False,
                                        device=(lambda f=f, a=a, b=b, nm=nm, rev=kind == "rev": simpler(f, dest, a, b, nm, rev))))
                reg["keys"][k] = note
        if reg["keys"][k] is not None:
            notes.append((h["t"], reg["keys"][k], h["len"], h.get("vel", NOTE_VEL), h["prob"]))
    return notes, pl["beats"]


def build_chopper(p, bpm, parts, reg, dest, groove=None, key=None, *, passes=None, pass_offset=0, fixed=False):
    """A Vocal Chopper's pads and notes (vchop.chop_plan: its P passes resolved, so the notes carry its chances, plays,
    Vary, Drift and effects): one pad per chop as a hit sings it (its tuned note, or its tape-style shift) and kind ("",
    "rev" its reversed pad, "stut" its stutter's), its Simpler playing that chop of the material (written once under
    parts) or, tuned or moved, its own file of it; one note per hit, its run's length, probability 1 (a stutter's
    repeats short notes in it). -> (notes [(beat, pad note, beats, velocity, probability)], beats)"""
    import soundfile as sf
    from ..ableton import BASE_NOTE
    from ..export import _safe
    from . import vchop as V
    pl = V.chop_plan(p, bpm, groove, key, passes=passes, pass_offset=pass_offset)
    if fixed and pl is None:
        raise ValueError("Cannot render Vocal Chopper for fixed MIDI. Check the source media.")
    if fixed and pl is not None and not pl["hits"]:
        return [], pl["P"] * pl["n"] * 4.0
    if pl is None or not pl["hits"]:
        return [], max(1, int(p.get("n") or 1)) * 4.0
    base = " - ".join(x for x in (p.get("artist"), p.get("title")) if x) or "Vocal Chopper"
    mat, N, cyc, sig = pl["mat"], pl["N"], pl["cyc"], pl["meta"]["sig"]
    mf = parts / (_safe(f"Chopper - {base}")[:56] + f" {sig[:8]}.wav")
    if not mf.exists():
        sf.write(str(mf), mat.T, C.SR, subtype="FLOAT")
    sb, cache, notes = 4.0 / pl["res"], {}, []
    for h in pl["hits"]:
        kind = "rev" if slicetune.skip_fx_of(h["fx"], "reverse") else "stut" if slicetune.skip_fx_of(h["fx"], "stutter") else ""
        nt = h.get("note0") or h["note"]   # (in Live a hit is its note as it starts: its own, bent by the wheel's line there)
        tag = f"t{float(nt['tgt']):g}" if nt["tgt"] is not None else f"r{float(nt['shift']):g}" if nt["shift"] else ""
        k = (str(mf), h["A"], h["B"], tag, kind)
        if k not in reg["keys"]:
            own = not kind and nt is h["note"] and (h["j"], "own") not in reg["keys"]   # (a chop as it sings: on its own key, C3 + j)
            note = 60 + h["j"] if own else max(60 + len(pl["chops"]), BASE_NOTE + len(reg["pads"]), max([60 + len(pl["chops"]) - 1] + [x["note"] for x in reg["pads"]]) + 1)
            if own:
                reg["keys"][(h["j"], "own")] = note
            if note > 127:
                if fixed:
                    raise ValueError("Fixed MIDI needs more pads than this track allows. Render this pattern as audio.")
                reg["keys"][k] = None
            else:
                if tag or pl["words"]:   # (a word: evened with the others in its own file)
                    z = V.chop_audio(cache, mat, pl["f0"], pl["hop"], h["A"], h["B"], nt, pl["mode"]) * np.float32(h.get("even", 1))
                    f = parts / (_safe(f"Chopper - {base}")[:48] + f" {sig[:6]} c{h['j'] + 1} {tag}{'w' if pl['words'] else ''}.wav")
                    if not f.exists():
                        sf.write(str(f), z.T, C.SR, subtype="FLOAT")
                    a, b = 0, max(1, z.shape[1]) - 1
                else:
                    f, a, b = mf, h["A"], max(h["A"] + 1, h["B"]) - 1
                nm = f"chop {h['j'] + 1}" + (f" {V.note_name(nt['tgt'])}" if nt["tgt"] is not None else
                                             f" {nt['shift']:+g} st" if nt["shift"] else "") + {"rev": " rev", "stut": " stutter"}.get(kind, "")
                reg["pads"].append(dict(name=nm, file=f, note=note, gain=1.0, mute=False,
                                        device=(lambda f=f, a=a, b=b, nm=nm, rev=kind == "rev", ms=round(V.WORD_CUT * 1000) if pl["words"] else 4: simpler(f, dest, a, b, nm, rev, ms))))
                reg["keys"][k] = note
        if reg["keys"][k] is None:
            continue
        t0, D = (h["k"] * cyc + h["s0"]) * sb, h["L"] * sb
        if "startBeat" in h:
            t0 = (h["k"] * cyc * sb + h["startBeat"]) % (cyc * pl["P"] * sb)
            D = h["endBeat"] - h["startBeat"]
            if pl["words"]:
                if h["late"]:   # (backwards: it ends where the next begins)
                    long = V.chop_audio(cache, mat, pl["f0"], pl["hop"], h["A"], h["B"], nt, pl["mode"]).shape[1] / C.SR * float(bpm) / 60
                    t0, D = (t0 + max(0.0, D - long)) % (cyc * pl["P"] * sb), min(D, long)
                if D < 0.02 * float(bpm) / 60:
                    continue
        vel = max(1, min(127, int(round(h.get("vel", NOTE_VEL)))))   # (Generate's feel: its accent; it lasts as long as its note)
        if kind == "stut":
            r = int((h["fx"] or {}).get("n") or STUTTER_N)
            for i in range(r):
                notes.append((t0 + i * D / r, reg["keys"][k], D / r * 0.9, vel, 1.0))
        else:
            notes.append((t0, reg["keys"][k], D * 0.98, vel, 1.0))
    return notes, pl["P"] * pl["n"] * 4.0
