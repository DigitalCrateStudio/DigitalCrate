"""Where the number of a marked place goes in a picture: beside it where nothing is written there, or else outside the picture, at the end of a line.

    place(marks, taken, w, h, tag)   marks and taken: boxes (left, top, width, height) in the picture's pixels; tag: the side of a number in them
                                     -> for each mark dict(side, at, line), or None where there is no room at all
side: l, t, r or b, where the number stands from its point `at` (x, y); line: (x0, y0, x1, y1) from the mark to the picture's edge, or None.
"""
GAP = 2     # the frame of a mark


def hit(a, b, by=0):
    return a[0] < b[0] + b[2] - by and b[0] < a[0] + a[2] - by and a[1] < b[1] + b[3] - by and b[1] < a[1] + a[3] - by


def cover(side, at, tag):
    """The square a number fills."""
    x, y = at
    return {"l": (x - tag, y, tag, tag), "r": (x, y, tag, tag), "t": (x - tag / 2, y - tag, tag, tag), "b": (x - tag / 2, y, tag, tag)}[side]


def ways(m, w, h, tag):
    """The places for a mark's number, the best first."""
    x, y, bw, bh = m
    yield "l", (x - GAP, y - GAP), None
    along = [x + bw * f for f in (.5, .2, .8)]
    for a in along:
        yield "t", (a, y - GAP), None
    yield "r", (x + bw + GAP, y - GAP), None
    for a in along:
        yield "b", (a, y + bh + GAP), None
    for f in (.75, .6, .45):     # in the marked place itself, where it is wide and empty
        if bh >= .8 * tag:
            yield "r", (x + bw * f, y + (bh - tag) / 2), None
    for a in along:
        yield "t", (a, 0), (a, 0, a, y - GAP)
    for a in along:
        yield "b", (a, h), (a, y + bh + GAP, a, h)
    for f in (.5, .2, .8):
        yield "l", (0, y + bh * f), (0, y + bh * f, x - GAP, y + bh * f)


def place(marks, taken, w, h, tag):
    # (something that holds a marked place and much more, such as a whole row that can be pressed, is ground, not writing)
    taken = [b for b in taken if not any(within(m, b) and b[2] * b[3] > 3 * m[2] * m[3] for m in marks)]
    out, tags, lines = [], [], []
    for i, m in enumerate(marks):
        # what a mark is around may be under its frame, not under a number: its own text counts too
        others = [b for j, b in enumerate(marks) if j != i]
        for side, at, line in ways(m, w, h, tag):
            c = cover(side, at, tag)
            inner = x_in(c, m)     # (a little higher than its line: over the edge of the next one, not its words)
            if c[0] < -tag - GAP or c[1] < -tag - GAP or c[0] + c[2] > w + 1 or c[1] + c[3] > h + tag + GAP:
                continue
            run = line and (min(line[0], line[2]) - 1, min(line[1], line[3]), max(2, line[2] - line[0]), max(2, line[3] - line[1]))
            if any(hit(c, b, 4 if inner else .5) for b in (*(b for b in taken if not (inner and within(m, b))), *others, *tags, *lines)):
                continue
            if run and any(hit(run, b, .5) for b in (*(b for b in taken if not within(b, m)), *others, *tags)):
                continue
            out.append(dict(side=side, at=at, line=line))
            tags.append(c)
            if run:
                lines.append(run)
            break
        else:
            out.append(None)
    return out


def x_in(c, m):
    """Is the number inside the mark, from side to side? (Then the button that is marked is under it; its text still counts.)"""
    return m[0] <= c[0] and c[0] + c[2] <= m[0] + m[2] and m[1] - 4 <= c[1] and c[1] + c[3] <= m[1] + m[3] + 4


def within(a, b):
    return b[0] - 3 <= a[0] and b[1] - 3 <= a[1] and a[0] + a[2] <= b[0] + b[2] + 3 and a[1] + a[3] <= b[1] + b[3] + 3


def size(w, css=24):
    """A number's side in a picture's own pixels: it is drawn 22 high whatever the picture's width, and a wide picture is drawn smaller."""
    return css * max(1, w / (990 if w > 800 else 585 if w > 410 else 330))


def shares(p, w, h):
    """A place in hundredths of the picture, as its file keeps it."""
    r = lambda v, of: round(100 * v / of, 2)
    x0, y0, x1, y1 = p["line"] or (0, 0, 0, 0)
    return dict(side=p["side"], at=[r(p["at"][0], w), r(p["at"][1], h)], line=[r(x0, w), r(y0, h), r(x1, w), r(y1, h)] if p["line"] else None)
