"""What kind of Mashup track a part is, and the fields each kind keeps (docs/plans/component-library.md, phase 1).

A part comes from the page as a dict with no kind stored: its kind is worked out from its fields, as the page's
BL.isRack, BL.isSkip, BL.isShot and kindOf (studio.js) do it, so a mix saved before any of this reads the same.

    kind_of(p)              STEM, BOUNCE, SHOT, PAD, RACK, SLICER, CHOPPER or SCHOP from a part's fields (None: an empty
                            slot)
    role_kind(role, p)      the same from the slot's role (what the export reads), the part's fields where the role is
                            not enough (a slicer of vocals is a chopper; a stem part may play a bounced file)
    track_name(role, p)     what a track is called when it has no name of its own (NAMES)
    KINDS[kind]             plays: the fields that make up what it plays (its render's cache key, where it has a list);
                            settings: its level and effects (in no render's cache key)

The kind names are the page's role names where it has one ("skip" for the Step Slicer, "vchop" for the Vocal Chopper,
kindOf's name; "schop" for Sample Chops). A vocal one-shot ("vox") is a SHOT: it plays and renders as one."""

STEM, BOUNCE, SHOT, PAD, RACK, SLICER, CHOPPER, SCHOP = "stem", "bounce", "oneshot", "pad", "rack", "skip", "vchop", "schop"
SHOT_ROLES = ("oneshot", "vox", "pad")    # (the slot roles that hold a SHOT or a PAD)
SLICERS = (SLICER, CHOPPER)               # (the kinds a slicer part is: role "skip")
# What each kind of track is called wherever the server names one (the Live set, a bounce): a song's stem by its role,
# the rest by kind. The page's list is BL.KIND (studio.js); tests/test_kind_names.py holds the two together.
NAMES = {RACK: "Drum rack", SLICER: "Step Slicer", CHOPPER: "Vocal Chopper", SCHOP: "Sample Chops", "drums": "Drums", "tops": "Tops", "bass": "Bass",
         "other": "Other", "vocals": "Vocals", "vox": "Vocal one-shot", SHOT: "One-shot", PAD: "Pad"}
STEM_SAMPLE = "stem:"                     # (a one-shot's sample that is a song's stem part turned into one: loops.shot_source)


def js_true(v):
    """JavaScript truthiness (an empty list or dict is true there)."""
    if v is None or v is False:
        return False
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return v == v and v != 0
    if isinstance(v, str):
        return v != ""
    return True


def is_rack(p):
    """A drum rack: pads on a step grid, no song part (BL.isRack)."""
    return bool(p) and p.get("track") is None and isinstance(p.get("pads"), list)


def is_skip(p):
    """A Step Slicer or a Vocal Chopper: layers of loops and a step sequence, no song part (BL.isSkip)."""
    return bool(p) and p.get("track") is None and isinstance(p.get("loops"), list)


def is_schop(p):
    """Sample Chops: sixteen bars of a song cut at its lines and played from a lane, no song part of its own (its
    song is under "song": the page's isSc)."""
    return bool(p) and p.get("track") is None and isinstance(p.get("lines"), list)


def is_shot(p):
    """A one-shot, vocal one-shot or pad track: a sample on a step pattern, no song part (BL.isShot)."""
    return bool(p) and p.get("track") is None and not isinstance(p.get("pads"), list) and js_true(p.get("sample"))


def _shot_track(p):
    every = max(1, int(p.get("every") or 1))
    a = p.get("loopA")
    return (a if type(a) is int and 1 <= a <= every else 1), every


def _shot_rule(p, step):
    rules = p.get("shotCond")
    rule = rules[step] if isinstance(rules, list) and 0 <= step < len(rules) else None
    if not isinstance(rule, dict):
        return {}
    out = {}
    ab = rule.get("ab")
    if ab in ("fill", "nofill"):
        out["ab"] = ab
    elif isinstance(ab, (list, tuple)) and len(ab) == 2:
        a, b = ab
        if type(a) is int and type(b) is int and b in (2, 3, 4, 8) and 1 <= a <= b:
            out["ab"] = [a, b]
    w = rule.get("w")
    if type(w) in (int, float) and 0 <= w < 1:
        out["w"] = w or 0
    return out


def _shot_fill(p):
    fill = p.get("shotFill")
    return fill if type(fill) is int and fill in (2, 4, 8) else 0


def _shot_seed(p):
    seed = p.get("shotSeed")
    return seed if type(seed) is int and 1 <= seed <= 2147483647 else 1


def _shot_draw(seed, step, pass_index):
    """Unsigned 32-bit draws shared with Studio. The chance sequence repeats every eight passes."""
    x = (seed ^ ((pass_index % 8 + 1) * 0x9E3779B9) ^ ((step + 1) * 0x85EBCA6B)) & 0xFFFFFFFF
    x = ((x ^ (x >> 16)) * 0x85EBCA6B) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 0xC2B2AE35) & 0xFFFFFFFF
    return (x ^ (x >> 16)) / 4294967296


def shot_feel(p):
    """Non-default playback controls, independent of the pattern’s conditional draws."""
    from math import isfinite
    out = {}
    for field, limit in (("shotSwing", .4), ("shotTime", 1.), ("shotDynamics", 1.)):
        amount = p.get(field)
        if type(amount) in (float, int) and amount > 0 and isfinite(amount):
            out[field] = min(limit, float(amount))
    seed = p.get("feelSeed")
    if ("shotTime" in out or "shotDynamics" in out) and type(seed) is int and 1 < seed <= 2147483647:
        out["feelSeed"] = seed
    return out


def feel_offset_gain(p, local_step, step_seconds, master_offset=0):
    """Timing in seconds and gain for a local step. Each pass uses the same two seeded draws."""
    feel = shot_feel(p)
    seed = feel.get("feelSeed", 1)
    swing, timing = feel.get("shotSwing", 0), feel.get("shotTime", 0)
    offset = master_offset
    if swing or timing:
        if local_step % 2:
            offset += swing * step_seconds
        if timing:
            offset += (2 * _shot_draw(seed, local_step, 0) - 1) * .012 * timing
        offset = max(-.45 * step_seconds, min(.45 * step_seconds, offset))
    gain = 1.
    if "shotDynamics" in feel:
        gain += (2 * _shot_draw(seed, local_step, 1) - 1) * .15 * feel["shotDynamics"]
    return offset, gain


def shot_plays(p, step, pass_index):
    """Test a lit step against track and step rules on the same zero-based absolute pattern pass."""
    a, b = _shot_track(p)
    if pass_index % b != a - 1:
        return False
    rule = _shot_rule(p, step)
    ab = rule.get("ab")
    if isinstance(ab, list):
        if pass_index % ab[1] != ab[0] - 1:
            return False
    elif ab:
        fill = _shot_fill(p)
        if (fill > 0 and (pass_index + 1) % fill == 0) != (ab == "fill"):
            return False
    return "w" not in rule or _shot_draw(_shot_seed(p), step, pass_index) < rule["w"]


def shot_phrase(p):
    """Return the repeat period and only the active extra fields, keeping legacy cache keys."""
    from math import lcm
    a, period = _shot_track(p)
    extra = {"loopA": a} if a > 1 else {}
    if p.get("shotCond"):
        steps = 16 * max(1, int(p.get("n") or 1))
        rules = [None] * steps
        fill, seed = _shot_fill(p), _shot_seed(p)
        has_fill = has_chance = False
        for step in map(int, p.get("steps") or ()):
            if not 0 <= step < steps:
                continue
            rule = _shot_rule(p, step)
            rules[step] = rule or None
            ab = rule.get("ab")
            if isinstance(ab, list):
                period = lcm(period, ab[1])
            elif ab:
                has_fill = True
            if rule.get("w"):
                has_chance = True
        if any(rules):
            extra["shotCond"] = rules
        if has_fill and fill:
            period = lcm(period, fill)
            extra["shotFill"] = fill
        if has_chance:
            period = lcm(period, 8)
            if seed != 1:
                extra["shotSeed"] = seed
    return period, extra


def shot_events(p):
    """Yield (absolute step, local step, hold steps, ends before silent turn) for one phrase."""
    width = 16 * max(1, int(p.get("n") or 1))
    period, _ = shot_phrase(p)
    steps = sorted(s for s in map(int, p.get("steps") or ()) if 0 <= s < width)
    turns = [[s for s in steps if shot_plays(p, s, k)] for k in range(period)]
    for k, turn in enumerate(turns):
        following = turns[(k + 1) % period]
        for i, local in enumerate(turn):
            last = i + 1 == len(turn)
            end = width + (following[0] if following else 0) if last else turn[i + 1]
            yield k * width + local, local, end - local, last and not following


def slicer_from(p):
    """The stem a slicer's layers play ("drums" when unset)."""
    return str(p.get("from") or "drums")


def slicer_kind(p):
    """A slicer part's kind: a slicer of vocals is a Vocal Chopper (skIsVC), any other stem a Step Slicer."""
    return CHOPPER if slicer_from(p) == "vocals" else SLICER


def is_stem_sample(sample):
    """Whether a one-shot's sample is a song's stem part turned into a one-shot ("stem:<track>:..."), not a library file."""
    return str(sample or "").startswith(STEM_SAMPLE)


def kind_of(p):
    """A part's kind from its fields alone (an old saved part has no kind stored). None: an empty slot, or one with
    nothing it could play. Where a part has the fields of two kinds (the page never makes one), a rack's pads come
    first, then a slicer's loops, then Sample Chops' lines, then a sample."""
    if not p:
        return None
    if p.get("track") is None:
        if is_rack(p):
            return RACK
        if is_skip(p):
            return slicer_kind(p)
        if is_schop(p):
            return SCHOP
        if is_shot(p):
            return PAD if p.get("stem") == "pad" else SHOT
        return BOUNCE if p.get("bounce") else None
    return BOUNCE if p.get("bounce") else STEM


def role_kind(role, p):
    """A slot's kind from its role (the page's MX.roles, or the part's "stem"), as the export and the play strip's
    renders choose by it: the role says rack, slicer, Sample Chops or one-shot; a slicer of vocals is a chopper; any other role is a
    song's stem, or a bounced file in its place."""
    p = p or {}
    if role == "rack":
        return RACK
    if role == "skip":
        return slicer_kind(p)
    if role == "schop":
        return SCHOP
    if role in SHOT_ROLES:
        return PAD if role == "pad" else SHOT
    return BOUNCE if p.get("bounce") else STEM


def track_name(role, p):
    """What a slot's track is called when the person gave it no name: its kind's name (a slicer of vocals is a Vocal
    Chopper, whatever its role), a song's stem by its role."""
    kind = role_kind(role, p)
    return NAMES[kind] if kind in SLICERS + (RACK, SCHOP) else NAMES.get(role) or str(role).capitalize()


# ---------------------------------------------------------------- what each kind keeps

# The fields of a render's cache key. A changed list renames every cached render of that kind (each must stay as it
# is: tests/test_kind_pins.py).
RACK_KEYS = ("n", "every", "swing", "human", "seed", "pads")
RACK_VARS = ("fill", "vary", "drift", "pseed")   # (the Variations: in a render's key only when set, so a rack without them hashes as before)
RACK_PAD_MORE = ("label", "flam", "tune", "start", "end", "decay", "choke", "takes", "pins", "order", "seed", "cond")   # (a pad's settings past the first ones: BL.rackMore)
SHOT_KEYS = ("sample", "steps", "every", "n", "trim", "warp", "fin", "fout", "off", "ct", "back", "hold", "gate", "pr")
# Optional playback fields retain legacy keys when unset.
SHOT_VARS = ("vel", "loopA", "shotCond", "shotFill", "shotSeed", "shotSwing", "shotTime", "shotDynamics", "feelSeed")
SKIP_KEYS = ("from", "loops", "seq", "res", "n")
SCHOP_KEYS = ("song", "lines", "lay", "cutby", "bar8", "braces", "way", "xfade", "adsr", "taps", "sbpm", "brbpm", "n",
              "trans", "ct", "coff", "pm", "fill", "vary", "drift", "pseed", "shotSwing", "shotTime", "shotDynamics", "feelSeed", "hitGroove")   # (schop.py's docstring says what each is)
SKIP_LAYER_KEYS = ("track", "bar0", "n", "k", "semis", "order")   # (a slicer layer's, as the render keeps it; "bounce" only when set)

# A track's level and effects: what the mixer and the export apply after the render (BLEND.fxFields and the rest).
MIX_SETTINGS = ("db", "mute", "eq", "eqOn", "eq8", "dly", "dt", "fb", "dlyOn", "rev", "revOn", "rvb", "fxOrder", "harm", "hk", "hup")

# plays: what tells one part of the kind from another (its render's key where it has a field list; else the fields the
# play strip's "same audio" compares, strip.same_audio). settings: what it keeps beside that (a one-shot's signature
# counts them too, as the page's does: BL.sameAudio).
KINDS = {
    STEM: dict(plays=("stem", "track", "bar0", "n", "k", "legacyLoop", "cond", "off", "ct", "cut", "xf", "pr", "fadein",
                      "fadeout", "back", "tenv", "tune", "lead"), settings=MIX_SETTINGS),
    BOUNCE: dict(plays=("bounce", "ct"), settings=MIX_SETTINGS),   # (loops.bounce_render: the file, your cents)
    SHOT: dict(plays=SHOT_KEYS + SHOT_VARS, settings=MIX_SETTINGS),
    PAD: dict(plays=SHOT_KEYS + SHOT_VARS, settings=MIX_SETTINGS),
    RACK: dict(plays=RACK_KEYS + RACK_VARS, pad=RACK_PAD_MORE, settings=MIX_SETTINGS),
    SLICER: dict(plays=SKIP_KEYS, layer=SKIP_LAYER_KEYS, settings=MIX_SETTINGS),
    CHOPPER: dict(plays=SKIP_KEYS, layer=SKIP_LAYER_KEYS, settings=MIX_SETTINGS),
    SCHOP: dict(plays=SCHOP_KEYS, settings=MIX_SETTINGS),
}
