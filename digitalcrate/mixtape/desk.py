"""A transition as the faders and knobs of a mixer: what each does along it, the takes a kind comes in, and what you move by hand.

    controls(blend, taken)     the ones a kind has. x: the crossfader; a…, b…: the old song's and the new one's low (l), mid (m), high (h),
                               high-pass (hp) and low-pass (lp); echo; or, for songs taken apart (taken), a fader each for parts.PARTS
    moved(p)                   does this join do anything but its kind's usual? Else the sound is made as it always was (preview.py, parts.py)
    curves(p)                  where each control stands along the join, and how loud that makes the two songs
    mix(p), volumes, lows      the same as sound, and as curves for a picture; tones: its mids and highs too
    faders(p, t, G)            a join in parts: how loud each part is, with your moves on top
    places, narrow, echo       what a take makes of the recipes in numbers.py
    say(blend, take, taken)    a take in a few words
    live(p)                    what the page needs to make the same sound itself, so that what you move is heard at once (static/mixtape-live.js)

Everything stands between 0 and 1. A fader: 0 the old song, 1 the new one, 1/2 both. Low, mid, high: 1 whole, 0 gone. High- and low-pass: 0
open, 1 shut. A join has `take`, a number: 0 is the usual one, any other is drawn from its number, and always the same. That is what moves the
controls by itself, until you do. And `deck`, yours: {control: [[where, value], ...]: played along it, where: a share of the join; or {at: value,
auto: such points, or none}: held there, what it would do by itself (the take's, or what you had played) waiting until it is let}. The rest
stays with the take. A take, too, has its places as shares, so all of it stretches with the join.
"""
import numpy as np

from .. import config as C
from . import numbers as N
from .blends import _curve, _halves

PARTS = ("voice", "music", "bass", "drums")
SHOWN = dict(slow=("al", "x", "bl"), xfade=("al", "x", "bl"), loop=("al", "x", "bl"), bassline=("al", "x", "bl"), fade=("x",), echo=("al", "echo"), cut=(),
             eq=("al", "am", "ah", "x", "bl", "bm", "bh"), filter=("al", "ahp", "alp", "x", "bl", "bhp", "blp"))
FADERS = ("x", *PARTS)
ONE_WAY = ("cut", "drop")      # these come in one take: everything happens on a line
MOST = 9999                    # the highest number of a take
POINTS = 2000                  # what is played by hand has no more points than this, a control


def controls(blend, taken=False):
    return PARTS if taken else SHOWN.get(blend, ())


def moved(p, blend=None):
    j = p["join"]
    return blend in (None, j["blend"]) and bool(j.get("take") or j.get("deck")) and p["over"][1] - p["over"][0] >= (0.05 if j["blend"] != "echo" else -1)


def _rng(blend, take):
    return np.random.RandomState(int(take) * 7919 % 2 ** 31 + sum(map(ord, blend)))


# ------------------------------------------------------------------ the takes of whole songs

_ramp = lambda u, a, b, k=1.0: np.clip((u - a) / max(b - a, 1e-6), 0, 1) ** k
_line = lambda u, *points: np.interp(u, *zip(*points))
_meet = lambda u: _line(u, (0, 0), (0.1, 0.5), (0.9, 0.5), (1, 1))
PACES = (1.0, ""), (0.55, ", most of it early"), (1.9, ", most of it late")
STEPS = (0, ""), (1, ", a step each bar"), (2, ", a step every 2 bars"), (4, ", a step every 4 bars")


def _stairs(u, n, g):
    """Places along a join of n bars, gone to g bars at a time: a short climb, then a rest."""
    if not g:
        return u
    q = u * n / g
    k = np.floor(q)
    return np.minimum(1, (k + np.minimum(1, (q - k) * g * 8)) * g / n)


def _filters(shape, u, L, n, k, d):
    """The filter sweeps. L: the line the bass changes on; k: the pace, d: how deep."""
    before = u < L
    if shape == 0:
        return dict(x=_meet(u), ahp=0.95 * d * _ramp(u, 0, 0.95, k), blp=0.85 * (1 - _ramp(u, 0.05, 0.95, k)))
    if shape == 1:
        return dict(x=np.where(before, _line(u, (0, 0), (L / 2, 0.34), (L, 0.5)), _line(u, (L, 0.62), (min(1, L + 0.12), 1), (1.001, 1))),
                    ahp=0.6 * d * _ramp(u, L * 0.4, L, k), alp=0.6 * d * _ramp(u, L * 0.4, L, k), bhp=0.55 * before, blp=0.3 * before * (1 - u / L))
    if shape == 2:
        return dict(x=_meet(u), alp=0.98 * d * _ramp(u, 0, 0.9, k), bhp=0.85 * (1 - _ramp(u, 0, L, k)))
    if shape == 3:
        return dict(x=_meet(u), ahp=0.95 * d * _ramp(u, 0, 0.95, k) * (0.35 + 0.65 * (u * n / 4 % 1)), blp=0.8 * (1 - _ramp(u, 0, L)))
    if shape == 4:
        shut = before & (u * n % 4 < 3)
        return dict(x=_meet(u), bhp=0.62 * shut, blp=0.6 * d * shut, ahp=0.95 * _ramp(u, L, 1, k))
    return dict(x=_line(u, (0, 0), (L * 0.6, 0.42), (L, 0.5), (max(L, 0.94), 0.5), (1, 1)), blp=0.62 * d * before, ahp=0.95 * _ramp(u, max(L, 1 - 6 / n), 1, k))


FILTERS = ("The old one thins out from the bottom, the new one opens from it", "The old one narrows from both sides, and it all opens on the bass", "The old one goes under water, the new one comes down on top of it",
           "The old one thins out in waves, a little further each time", "The new one peeks through every fourth bar, then takes over", "Nothing moves until late, then the old one is swept away")


def _early(L, at, low):
    """The crossfader of a slow blend: up to `low` by `at` (a share of the way to the line), level at the line, and gone at the end."""
    return lambda u, end=0.6: _line(u, (0, 0), (L * at, low), (L, 0.5), (min(0.95, L + (1 - L) * 0.6), end), (1, 1))


def _slows(shape, u, L, n):
    if shape == 0:
        return _early(L, 0.3, 0.42)(u)
    if shape == 1:
        return _early(L, 0.8, 0.26)(u)
    if shape == 2:                                             # (it comes forward over four bars, and steps back)
        return _early(L, 0.5, 0.36)(u) * np.where(u < L, 0.55 + 0.45 * (u * n / 4 % 1), 1)
    if shape == 3:                                             # (every other two bars one of them leads, over the eight before the line)
        lead = (u >= L - 8 / n) & (u < L)
        return np.where(lead, np.where((L - u) * n % 4 > 2, 0.28, 0.6), _early(L, 0.5, 0.3)(u))
    return _early(L, 0.25, 0.3)(u, 0.52)


SLOWS = ("The new one is up early, and both play for long", "The new one stays low until just before the bass changes", "The new one comes forward and steps back, four bars at a time",
         "The two take turns every two bars before the bass changes", "The new one waits low, and the old one stays to the very end")


def _turns(u, L, n):
    """Cut from one to the other and back, a bar each, for the four bars before the line."""
    return (u >= L - 4 / n) & (u < L) & ((L - u) * n % 2 > 1)


def _crosses(shape, u, L, n, k):
    if shape == 0:
        return _ramp(u, 0, 1, k)
    if shape == 1:                                             # (quick through the middle)
        return 0.5 + 0.5 * np.sign(2 * u - 1) * np.abs(2 * u - 1) ** (0.4 if k < 1 else 0.6)
    if shape == 2:
        return np.where((u >= L - 4 / n) & (u < L), 1.0 * _turns(u, L, n), np.where(u < L, 0.42 * _ramp(u, 0, L, k), _line(u, (L, 0.7), (1, 1))))
    return np.where(np.abs(2 * u - 1) < 0.5, 0.5, _line(u, (0, 0), (0.25, 0.5), (0.75, 0.5), (1, 1)))


CROSSES = ("One goes down as the other comes up", "Slowly at both ends, and quick through the middle", "Cut from one to the other and back before it goes over", "Both level for the middle half")


def _basses(shape, u, L, n):
    """Where the new one has the bass before its line."""
    if shape == 0:
        return (u >= L - 4 / n) & (u < L - 3 / n)
    return (u >= L - 8 / n) & (u < L) & ((L - u) * n % 4 <= 2)


def _drawn(blend, take):
    """What a take of whole songs is -> (in words, f(u, L, n): {control: values}, the bars its bass takes to change hands). Two in a row are never the same kind of thing."""
    r = _rng(blend, take)
    pick = lambda l: l[r.randint(len(l))]
    (k, pace), (g, steps) = pick(PACES), pick(STEPS)
    if blend == "filter":
        shape, d = take % len(FILTERS), 0.72 + 0.28 * r.rand()
        k, pace = PACES[2] if k < 1 and shape < 2 else (k, pace)      # (early, there would be no bass for long)
        own = shape in (3, 4)                                  # (these have a step of their own)
        return FILTERS[shape] + ("" if own else steps) + ("" if shape == 4 else pace), lambda u, L, n: _filters(shape, u if own else _stairs(u, n, g), L, n, k, d), 1
    if blend == "eq":
        (first, second), (w, how) = (("h", "m"), ("m", "h"))[take % 2], ((0.03, ", each at once"), (0.12, ""), (0.3, ", slowly"))[take % 3]
        (at1, at2), name = pick(((0.2, 0.5), (0.35, 0.6), (0.15, 0.35), (0.5, 0.75))), dict(h="highs", m="mids")

        def f(u, L, n):
            out, knob = dict(x=_meet(u)), lambda g: 1 + 20 * np.log10(np.maximum(g, 0.1)) / N.DESK["kill"]
            for band, at in ((first, at1), (second, at2)):
                y = _ramp(u, at - w / 2, at + w / 2) * np.pi / 2       # (as one goes the other comes: together as loud as one)
                out["a" + band], out["b" + band] = knob(np.cos(y)), knob(np.sin(y))
            return out
        return f"The {name[first]} change hands {'early' if at1 < 0.3 else 'late' if at1 > 0.4 else 'first'}, then the {name[second]}{how}", f, pick((0.25, 2))
    if blend == "bassline":
        shape, (lo, hi) = take % 3, pick(((0.06, 0.94), (0.12, 0.88), (0.25, 0.75)))
        long = "both full nearly all the way" if lo < 0.1 else "both full for the middle of it"
        return ("The bass goes over for a bar, comes back, then goes for good", "The bass goes back and forth every two bars before it stays", "The bass goes over in one hit")[shape] + ", " + long, lambda u, L, n: dict(
            x=_line(u, (0, 0), (lo, 0.5), (hi, 0.5), (1, 1)), **(dict(swap=_basses(shape, u, L, n)) if shape < 2 else {})), 0.25
    if blend in ("xfade", "fade"):
        shape = take % (len(CROSSES) if blend == "xfade" else 2)
        k, pace = pick(PACES[1:]) if not g else (k, pace)
        plain = shape == 0
        return CROSSES[shape] + (steps + pace if plain else ""), lambda u, L, n: dict(
            x=_crosses(shape, _stairs(u, n, g) if plain else u, L, n, k), **(dict(swap=_turns(u, L, n)) if shape == 2 else {})), pick((0.25, 1, 4)) if plain else 0.25
    shape = (take - 1) % len(SLOWS)
    g, steps = (g, steps) if shape in (0, 1) else STEPS[0]
    return SLOWS[shape] + steps, lambda u, L, n: dict(x=_slows(shape, _stairs(u, n, g), L, n)), pick((0.25, 2, 4))


# ------------------------------------------------------------------ the takes of songs taken apart, and of the echo

# Other places for the parts to change hands at (numbers.STEMS). One voice and one bass at a time, as there
OTHER = dict(
    stems=(("The drums change early and stay narrow for long, the voice goes last", dict(drums=1 / 8, bass=1 / 2, music=(1 / 4, 5 / 8), voice=7 / 8)),
           ("The new voice leads, its drums and bass follow", dict(voice=1 / 4, drums=3 / 8, bass=5 / 8, music=(3 / 8, 7 / 8))),
           ("The music crosses first, then the drums, bass and voice", dict(music=(0, 3 / 8), drums=3 / 8, bass=5 / 8, voice=3 / 4)),
           ("Nothing changes until late, then all of it quickly", dict(drums=1 / 2, bass=3 / 4, music=(5 / 8, 7 / 8), voice=7 / 8))),
    vocal=(("The new voice is there almost at once, the rest soon after", dict(voice=1 / 8, music=(3 / 8, 5 / 8), bass=5 / 8, drums=5 / 8)),
           ("After the voice the bass changes, and the drums last", dict(voice=1 / 4, bass=1 / 2, music=(1 / 2, 3 / 4), drums=7 / 8)),
           ("The new voice sings over the old music for long", dict(voice=1 / 4, music=(3 / 4, 1), bass=7 / 8, drums=7 / 8))),
    acapella=(("The new music grows in slowly under the old voice", dict(music=(0, 1 / 2), bass=1 / 2, drums=1 / 4)),
              ("The old voice is alone over the new song almost at once", dict(music=(0, 1 / 8), bass=1 / 8, drums=1 / 8)),
              ("The new drums come first, its bass and music on a later line", dict(drums=1 / 8, music=(3 / 8, 1 / 2), bass=1 / 2))),
    loop=(("Its beat and its bass are gone together", dict(bass=1 / 2, drums=1 / 2, thin=(1 / 8, 1 / 2))),
          ("It goes round for longer before it thins out", dict(bass=5 / 8, drums=7 / 8, thin=(1 / 2, 3 / 4)))),
    bassline=(("The bass changes early, and the old one plays on over it", dict(voice=1 / 4, bass=1 / 4)),
              ("The bass changes late", dict(voice=3 / 4, bass=3 / 4)),
              ("The new one comes in all at once, the old one leaves slowly", dict(music=(1 / 2, 1, 0, 1 / 16), drums=(1 / 2, 1, 0, 1 / 16)))),
    chords=(("The new beat comes early, under the chords", dict(drums=3 / 8, bass=5 / 8, voice=3 / 4)),
            ("The beat waits, and lands with the bass", dict(drums=3 / 4, bass=3 / 4, voice=3 / 4))),
    quiet=(("The old music dies away, a breath, then the new one", dict(music=(0, 3 / 8, 5 / 8, 1))),
           ("Their music crosses all the way through", dict(music=(0, 1, 0, 1))),
           ("The new music is there at once, the old one fades under it", dict(music=(1 / 4, 1, 0, 1 / 8)))),
    weave=(("The drums change early and stay narrow for long", dict(drums=1 / 4, bass=2 / 3)),
           ("The new voice comes in before its beat", dict(voice=1 / 3, drums=1 / 2, bass=3 / 4)),
           ("The new music waits for the old one to thin out", dict(music=(1 / 6, 1 / 2, 1 / 3, 2 / 3)))))
SHIFTS = (-1 / 8, ", all a little earlier"), (1 / 8, ", all a little later"), (0, "")
NARROWED = dict(before=(4, 2, 8), hz=((200.0, 800.0), (120.0, 1200.0), (300.0, 600.0)), then=(0.25, 0.5, 0.1), low=(1800.0, 1200.0, 2600.0))
ECHOES = (0.5, "Half a beat apart"), (0.75, "Three quarters of a beat apart"), (1.0, "A beat apart"), (0.25, "A quarter of a beat apart")


def _other(blend, take):
    """(in words, the places of its parts)"""
    l, usual = OTHER.get(blend, ()), ("The usual places", {})
    if not l:
        return usual
    k = (int(take) - 1) % (len(l) + 1)
    said, at = (*l, usual)[k]
    if take > len(l):                                          # (they have all been there: from here on moved about as well)
        by, more = SHIFTS[_rng(blend, take).randint(2)]
        go = lambda v: tuple(go(x) for x in v) if isinstance(v, tuple) else v if v in (0, 1) else float(np.clip(v + by, 1 / 16, 15 / 16))
        at, said = {x: go(v) for x, v in {**{x: N.STEMS[blend][x] for x in PARTS}, **at}.items()}, said + more
    return said, at


def places(blend, take):
    """The recipe of a join in parts (numbers.STEMS) as this take has it."""
    return dict(N.STEMS[blend], **_other(blend, take)[1]) if take else N.STEMS[blend]


def narrow(join):
    """How the drums are narrowed until the bass changes (numbers.SQUEEZE) in this join's take. Whatever it is, they open on the drop."""
    if not join.get("take"):
        return N.SQUEEZE
    r = _rng(join["blend"], join["take"])
    return dict(N.SQUEEZE, **{k: l[r.randint(len(l))] for k, l in NARROWED.items()})


def echo(join):
    """How the old song rings on (numbers.ECHO) in this join's take."""
    if not join.get("take"):
        return N.ECHO
    r = _rng("echo", join["take"])
    return dict(N.ECHO, beats=ECHOES[int(join["take"]) % len(ECHOES)][0], bars=(4, 2, 8)[r.randint(3)], feedback=(0.6, 0.7, 0.8)[r.randint(3)], dull=(4500.0, 2500.0, 8000.0)[r.randint(3)])


def say(blend, take, taken=False):
    """What a take does, in a few words; None: it is the usual one."""
    if not take or blend in ONE_WAY:
        return None
    if taken:
        return _other(blend, take)[0]
    if blend == "echo":
        E = echo(dict(blend=blend, take=take))
        return f"{ECHOES[int(take) % len(ECHOES)][1]}, over its last {E['bars']} bars{', ringing on for long' if E['feedback'] > 0.7 else ''}"
    return _drawn(blend, take)[0]


# ------------------------------------------------------------------ where the controls stand

def law(x):
    """(old, new): how loud a fader at x has the two. In the middle both, evened out."""
    a, b = np.minimum(1, 2 * (1 - x)), np.minimum(1, 2 * x)
    even = np.maximum(1, np.sqrt(a ** 2 + b ** 2))
    return a / even, b / even


def stands(old, new):
    """Where a fader stands that has the two this loud."""
    return np.clip(0.5 + (np.asarray(new) - old) / 2, 0, 1)


def _by_hand(v, move, u, n, name):
    """A control's values with what you did to it. The old song's knobs come away from whole at the start, the new one's go back to it at the end, a
    fader does both: outside the join nothing is touched."""
    if move is None:
        return v
    ease, last = min(N.DESK["ease"] / n, 0.125), min(N.DESK["last"] / n, 0.0625)
    fader, old = name in FADERS or name == "echo", name[0] == "a"
    if isinstance(move, dict):
        w = np.ones(len(u))
        w = np.minimum(w, np.clip(u / ease, 0, 1)) if fader or old else w
        w = np.minimum(w, np.clip((1 - u) / ease, 0, 1)) if name != "echo" and not old else w
        return np.clip(v * (1 - w) + move["at"] * w, 0, 1)
    at, to = np.array(move, float).T
    w = np.where(u < at[0], 0.0, np.clip(1 - (u - at[-1]) / ease, 0, 1))
    w = np.minimum(w, np.clip((1 - u) / last, 0, 1)) if name != "echo" and not old else w
    return np.clip(v * (1 - w) + np.interp(u, at, to) * w, 0, 1)


def _on(pair, move, u, n, name):
    """(old, new) with the fader moved. What the blend does besides (a dip, both whole at once) fades as the fader leaves its place. -> (that, where it stands)"""
    was = stands(*pair)
    now = _by_hand(was, move, u, n, name)
    if move is None:
        return pair, was
    rest = np.maximum(0, 1 - 4 * np.abs(now - was))
    return tuple(np.clip(g + (b - w) * rest, 0, 1) for g, b, w in zip(law(now), pair, law(was))), now


def _share(p, t):
    """How far along the join seconds t are, 0..1. (An echo out has no overlap: its last bars.)"""
    from .preview import _echo_start
    s, e = p["over"] if p["join"]["blend"] != "echo" else (_echo_start(p)[0], p["over"][0])
    return np.clip((np.asarray(t, float) - s) / max(e - s, 1e-3), 0, 1)


def faders(p, t, G):
    """{part: (old, new)} with your moves on top."""
    deck, u = p["join"].get("deck") or {}, _share(p, t)
    return {k: _on(g, deck.get(k), u, p.get("bars") or 16, k)[0] for k, g in G.items()}


def curves(p, t=None):
    """-> dict(t: seconds; v: {control: where it stands}; old, new: how loud the two are; stages: of its filters). Whole songs."""
    from . import preview as P
    grid = P._steps(int(round(p["secs"] * P.SR)))
    j, u, n = p["join"], _share(p, grid), p.get("bars") or 16
    blend, take, deck, one = j["blend"], j.get("take") or 0, j.get("deck") or {}, np.ones(len(grid))
    v, pair, win = {}, None, P.handover(p)
    if win:
        x = np.clip((grid - win[0]) / max(win[1] - win[0], 1e-3), 0, 1)
        v.update(al=1 - x, bl=x)
    if blend == "echo":
        rise, E = P._echo_rise(p, grid)[0], echo(j)
        v.update(al=1 + E["low"] / N.DESK["kill"] * rise, echo=0.5 * rise)
    elif take and blend not in ONE_WAY:
        L = float(_share(p, win[1])) if win else P._halfway(p)[1]
        _, f, over = _drawn(blend, take)
        got = f(u, L, n)
        if win or blend == "filter":
            x = _ramp(u, L - min(over / n, L), L)
            x = np.where(got.pop("swap"), 1.0, x) if "swap" in got else x
            got.update(al=1 - x, bl=x)
        k = int(N.DESK["smooth"] * P.SR / P.STEP) | 1          # (nothing jumps: a filter would click)
        soft = lambda y: np.convolve(np.pad(np.asarray(y, float), k // 2, mode="edge"), np.ones(k) / k, "valid").clip(0, 1)
        v.update({name: soft(y * (N.DESK["reach"] if name[1:] in ("hp", "lp") else 1)) for name, y in got.items() if name != "x"})
        x = np.where(u <= 0, 0, np.where(u >= 1, 1, soft(got["x"])))
        pair = law(x)
    else:
        if blend == "filter":
            x = np.log(P._sweep(p, grid) / 20) / np.log(1000)
            v.update(ahp=x, blp=1 - x)
        elif blend in N.BLENDS:
            at, line = _halves(u, P._halfway(p)[1]), N.BLENDS[blend]
            v.update({side + band[0]: 1 + 20 * np.log10(_curve(line[who][band], at, 0.5)) / N.DESK["kill"] for side, who in (("a", "old"), ("b", "new")) for band in ("mid", "high")})
    pair = P._volumes(p, grid) if pair is None else pair
    # (outside the join each song is whole: its own controls are at rest there)
    rest = lambda name: 0.0 if name[1:] in ("hp", "lp") or name == "echo" else 1.0
    s, e = p["over"]
    for name in controls(blend):
        if name != "x":
            y = _by_hand(v.get(name, rest(name) * one), deck.get(name), u, n, name)
            v[name] = np.where(grid < s, rest(name), y) if name[0] == "a" and blend != "echo" else np.where(grid >= e, rest(name), y) if name[0] == "b" else y
    (old, new), x = _on(pair, deck.get("x") if "x" in controls(blend) else None, u, n, "x")
    v = {k: y for k, y in v.items() if k in controls(blend)} | (dict(x=x) if "x" in controls(blend) else {})
    if t is not None:
        read = lambda y: np.interp(t, grid, y)
        return dict(t=t, v={k: read(y) for k, y in v.items()}, old=read(old), new=read(new), stages=2 if take else 1)
    return dict(t=grid, v=v, old=old, new=new, stages=2 if take else 1)


# ------------------------------------------------------------------ as sound

def hertz(name, v):
    """Where the filter of a low, high-pass or low-pass control stands. (One that is all the way open is out of the way.)"""
    lo, hi = N.CUT_HZ
    return lo * (hi / lo) ** (1 - v) if name == "l" else np.where(v > 0.001, 20.0 * 1000.0 ** v if name == "hp" else 20000.0 * 1000.0 ** -v, 0 if name == "hp" else C.SR / 2)


def _chain(c, side):
    """[(what, its value at every step, how often)]: the filters one of the songs goes through, those that do nothing left out."""
    v, out = c["v"], []
    if side + "l" in v and (v[side + "l"] < 1).any():
        out.append(("highpass", hertz("l", v[side + "l"]), 2, False))
    for band, kind in (("m", "peaking"), ("h", "highshelf")):
        if side + band in v:
            db = np.round(-N.DESK["kill"] * (1 - v[side + band]), 2)
            if db.any():
                out.append((kind, db, 1, False))
    for name, kind in (("hp", "highpass"), ("lp", "lowpass")):
        if side + name in v and (v[side + name] > 0).any():
            out.append((kind, hertz(name, v[side + name]), c["stages"], True))      # (True: only while the two overlap)
    return out


def _make(kind, x):
    from ..mixfx import EQ_LP_Q_DB, biquad
    if kind in ("peaking", "highshelf"):
        hz = N.BELL_HZ if kind == "peaking" else N.SHELF_HZ
        return biquad(kind, C.SR, np.full(np.shape(x), hz) if np.ndim(x) else hz, **(dict(q=N.BELL_Q) if kind == "peaking" else {}), gain=x)
    got, off = np.array(biquad(kind, C.SR, np.clip(x, 5, C.SR / 2 - 100), q=EQ_LP_Q_DB)), np.asarray(x) <= 0 if kind == "highpass" else np.asarray(x) >= C.SR / 2
    return np.where(off, np.array([1.0, 0, 0]).reshape(1, 3, *[1] * np.ndim(x)), got)      # (all the way open: it lets everything through)


def mix(p):
    """The two sides of preview.sides() blended by the controls -> (2, n) float32, not limited."""
    from . import preview as P
    c, n, out = curves(p), p["a"].shape[1], np.zeros((2, p["a"].shape[1]), np.float32)
    s, e = (int(np.clip(x * P.SR, 0, n)) for x in p["over"])
    i, j = s // P.STEP, -(-e // P.STEP)
    for side, loud in (("a", c["old"]), ("b", c["new"])):
        y = p[side]
        for kind, x, times, during in _chain(c, side):
            if not during:
                for _ in range(times):
                    y = P._filter(y, lambda v, kind=kind: _make(kind, v), x)
            elif j > i:
                z = y[:, i * P.STEP:min(n, j * P.STEP)]
                for _ in range(times):
                    z = P._filter(z, lambda v, kind=kind: _make(kind, v), x[i:j])
                y = y.copy()
                y[:, i * P.STEP:min(n, j * P.STEP)] = z
        out += y * np.interp(np.arange(n) / P.SR, c["t"], loud).astype(np.float32)
    return out


# ------------------------------------------------------------------ for the page, which mixes the two itself while you move things

def live(p):
    """-> (dict for static/mixtape-live.js, whose sums are the ones here and in preview.py; {name: where it stands, a value every
    preview.STEP samples, with nothing moved}; the sounds, (channels, n): the two songs, or (old, new) by part and then the bars that go round)"""
    from . import parts as X, preview as P
    q, n = dict(p, join={**p["join"], "deck": None}), p["a"].shape[1]
    grid, taken, blend = P._steps(n), P.in_parts(p), p["join"]["blend"]
    how = dict(n=n, sr=P.SR, step=P.STEP, bars=p.get("bars") or 16, blend=blend, taken=taken, span=[float(x) for x in p["over"]], controls=list(controls(blend, taken)), stages=1,
               desk=N.DESK, cut=N.CUT_HZ, bell=[N.BELL_HZ, N.BELL_Q], shelf=N.SHELF_HZ)
    if taken:
        heard, more = X.layers(q)
        base = {part + side: g for part, pair in X.gains(q, grid).items() for side, g in zip("ab", pair)}
        return dict(how, ch=16 if more is None else 18), base, np.concatenate([heard[k, part] for k in (0, 1) for part in PARTS] + ([] if more is None else [more]))
    c = curves(q)
    if blend == "echo":
        (start, beat), E = P._echo_start(p), echo(p["join"])
        how.update(span=[float(start), float(p["over"][0])], echo=dict(E, apart=int(beat * E["beats"] * P.SR)))
    return dict(how, ch=4, stages=c["stages"]), dict(c["v"], a=c["old"], b=c["new"]), np.concatenate([p["a"], p["b"]])


# ------------------------------------------------------------------ as curves, for a picture

def volumes(p, t):
    c = curves(p, np.asarray(t, float))
    return c["old"], c["new"]


def tones(p, t, hz):
    """(old, new): how much of each song's sound at hz the controls let through at seconds t, 0..1."""
    c, z, out = curves(p, np.asarray(t, float)), np.exp(-2j * np.pi * hz / C.SR), []
    inside = (c["t"] >= p["over"][0]) & (c["t"] < p["over"][1])
    for side in "ab":
        y = np.ones(len(c["t"]))
        for kind, x, times, during in _chain(c, side):
            b, a = _make(kind, np.asarray(x, float))
            g = np.abs((b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)) ** times
            y = y * (np.where(inside, g, 1) if during else g)
        out.append(np.clip(y, 0, 1))
    return out


def lows(p, t):
    from .preview import LOW_HZ
    if p["join"]["blend"] == "echo":
        v = curves(p, np.asarray(t, float))["v"]["al"]
        return 10 ** (-N.DESK["kill"] * (1 - v) / 20), np.ones(len(t))
    return tones(p, t, LOW_HZ)


# ------------------------------------------------------------------ what the page may ask for

def checked(deck):
    """The moves of a request, as they are kept -> {control: points, or {at, auto}}; ValueError: they are nothing of the kind."""
    wrong = ValueError("the moves of a join are not in the form they should be")
    known = {*FADERS, "echo", *(s + k for s in "ab" for k in ("l", "m", "h", "hp", "lp"))}
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x)

    def played(m):
        if not (isinstance(m, list) and 1 < len(m) <= POINTS and all(isinstance(q, list) and len(q) == 2 and all(map(num, q)) for q in m) and all(a[0] <= b[0] for a, b in zip(m, m[1:]))):
            raise wrong
        return [[round(float(np.clip(x, 0, 1)), 5), round(float(np.clip(y, 0, 1)), 4)] for x, y in m]
    if not isinstance(deck, dict) or not set(deck) <= known:
        raise wrong
    out = {}
    for k, m in deck.items():
        if isinstance(m, dict) and set(m) <= {"at", "auto"} and num(m.get("at")):
            out[k] = dict(at=round(float(np.clip(m["at"], 0, 1)), 4), **({} if m.get("auto") is None else dict(auto=played(m["auto"]))))
        elif not num(m):                       # (a number: one saved before there was a hold; the take goes on)
            out[k] = played(m)
    return out
