"""The covers of the website: record sleeves that show what you do with a feature. A few big shapes, one idea each, to be understood without the title.

A square of 100 by 100. The waveforms in them are real (site/covers.json: loops and songs of the free demo library).
Classes: a, b, c: inks; s: the one piece that changes, in a color of its own (each drawing's colors are the app's: look.css); g: the ground; h: the other ground, of a cover in two halves.
A piece in a group .m moves to its place from (--x, --y) when the cover is pointed at (look.css); the drawing at rest is the finished one.
"""
import json
from math import cos, pi, sin
from pathlib import Path

SHAPES = Path(__file__).resolve().parent.parent / "site" / "covers.json"


def rect(x, y, w, h, c):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" class="{c}"/>'


def few(peaks, n, low=.18):
    """The peaks in n heights of `low` to 1."""
    k = len(peaks) / n
    v = [sum(q) / len(q) for q in (peaks[int(i * k):max(int(i * k) + 1, int((i + 1) * k))] for i in range(n))]
    a, b = min(v), max(v)
    return [low + (1 - low) * (x - a) / ((b - a) or 1) for x in v]


def moved(inner, x, y, k=0):
    return f'<g class="m" style="--x:{x:.1f}px;--y:{y:.1f}px;--k:{k}">{inner}</g>'


def chop(S):
    """Above, a voice; below, on the other ground, its four pieces in another order and at other heights, like notes."""
    p, bar, step, gap = few(S["voice"], 12), 4.6, 6.4, 2.4
    at = lambda n: 11 + n * (3 * step + gap)
    piece = lambda i, x, y, h: "".join(rect(x + j * step, y - p[i * 3 + j] * h / 2, bar, p[i * 3 + j] * h, "s" if i == 2 else "a") for j in range(3))
    top = "".join(piece(i, at(i), 25, 34) for i in range(4))
    low = "".join(moved(piece(i, at(n), y, 24), at(i) - at(n), 74 - y, n) for n, (i, y) in enumerate(((2, 66), (0, 82), (3, 70), (1, 78))))
    return top + rect(0, 50, 100, 50, "h") + low


def fit(S):
    """A sound with a gap in it, and above the gap the piece that goes there: its heights go on where the row breaks off."""
    p, step = few(S["song_b"], 11, .2), 80 / 10.72
    bar = lambda i, y, c: rect(10 + i * step, y - p[i] * 23, step * .72, p[i] * 46, c)
    return "".join(bar(i, 64, "a") for i in range(11) if not 4 <= i < 8) + moved("".join(bar(i, 33, "s") for i in range(4, 8)), 0, -14)


def _quarter(k, c, rings, out=0.0):
    """A quarter of a record: solid, with grooves of the ground in it. k: 0 at the top right, on clockwise."""
    a = -pi / 2 + k * pi / 2
    x, y = 50 + out * cos(a + pi / 4), 50 + out * sin(a + pi / 4)
    pt = lambda r, t: f"{x + r * cos(t):.2f} {y + r * sin(t):.2f}"
    band = lambda r0, r1, c: f'<path class="{c}" d="M{pt(r1, a)}A{r1} {r1} 0 0 1 {pt(r1, a + pi / 2)}L{pt(r0, a + pi / 2)}A{r0} {r0} 0 0 0 {pt(r0, a)}z"/>'
    return band(6, 40, c) + "".join(band(r, r + t, "g") for r, t in rings)


def build(S):
    """One record, made of quarters of four."""
    return (_quarter(0, "a", ((15, 1.3), (20, 1.3), (25, 1.3), (30, 1.3), (35, 1.3))) + _quarter(1, "b", ((18, 4.2), (29, 4.2))) + _quarter(2, "c", ((15, 1.6), (18.5, 1.6), (33, 1.6)))
            + moved(_quarter(3, "s", ((21, 2.6), (30, 1.3)), 5), -14, -14))


def mix(S):
    """Two songs in one another's gaps: one gets smaller while the other grows."""
    n, step = 6, 80 / 11.86
    a, b = few(S["song_a"], n, .8), few(S["song_b"], n, .8)
    bar = lambda k, h, c: rect(10 + k * step, 50 - h / 2, step * .86, h, c)
    old = "".join(bar(2 * i, max(5, 80 * a[i] * (1 - i / (n - 1))), "a") for i in range(n))
    return old + moved("".join(bar(2 * i + 1, max(5, 80 * b[i] * i / (n - 1)), "s") for i in range(n)), 14, 0)


def live(S):
    """Above, three sounds as one mix; below, on the other ground, each on a line of its own, to go on with."""
    out, w, gap = rect(0, 50, 100, 50, "h"), 23.4, 4.9
    for i, (k, c) in enumerate((("drums", "a"), ("bass", "b"), ("voice", "s"))):
        x, p = 10 + i * (w + gap), few(S[k], 4, .3)
        out += "".join(rect(x + j * w / 3.72, 27 - v * 17, w / 3.72 * .72, v * 34, c) for j, v in enumerate(p))
        y, line = 61.5 + i * 13.5, few(S[k], 13, .2)
        out += moved("".join(rect(10 + j * 80 / 12.72, y - v * 5.2, 80 / 12.72 * .72, v * 10.4, c) for j, v in enumerate(line)), 0, 9, i)
    return out


DRAWINGS = dict(chop=chop, fit=fit, build=build, mix=mix, live=live)


def draw(name):
    return DRAWINGS[name](json.loads(SHAPES.read_text()))
