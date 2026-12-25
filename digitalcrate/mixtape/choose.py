"""Which kind of transition suits two songs: three to offer, best first, each with its reason (docs/plans/mixtape-transitions.md,
"Choosing a style"). The first row that is true wins. Of the kinds in that plan these are made so far: numbers.LENGTH's.

    styles(facts)  ->  [(blend, say), ...]
"""
from . import numbers as N

PLAIN = dict(slow="the new song grows under the old one before the bass changes over", filter="cleaner: each song has a part of the sound to itself",
             cut="lively: one stops and the other starts on the beat", echo="the old song dissolves into its echoes, so nothing has to match",
             fade="the two melt into each other")


def styles(f):
    """f: dict(old, new: whether each has a beat; meets: whether the limits let the beats run together; trust: how far the worse of the two
    beat grids is to be trusted, 0..1; sing: both do; clash: the keys or the chords do; strong: one of the two all the way through; by_hand; jump: a big step in energy)"""
    if not f["old"] and not f["new"]:
        got = ("fade", "neither has a beat, so there is nothing to line up"), ("echo", "the old song ends sooner, in its echoes"), ("cut", "no overlap at all")
    elif not f["old"] or not f["new"]:
        got = ("fade", "only one has a beat, so it is faded over the other"), (
            ("echo", "stops the old beat and lets it ring") if f["old"] else ("cut", "the new beat starts at once")), (
            ("cut", "no overlap at all") if f["old"] else ("echo", "the old song ends sooner, in its echoes"))
    elif not f["meets"]:
        got = ("echo", "hides that the beats don't fit"), ("cut", "quicker: the change is the point"), ("fade", "both beats are heard at once for a while")
    elif f["trust"] < N.SHAKY:
        got = ("echo", "the beat isn't certain, and this needs none"), ("cut", "no overlap that could drift apart"), ("slow", "only if the bars line up: check the first beat")
    elif f["sing"] or f["clash"]:
        slow = "slow", "both voices are heard for a while" if f["sing"] else "the keys or chords clash for a while"
        filt = "filter", "both sing there, and this keeps them further apart" if f["sing"] else "the keys or chords clash, and less of both is heard at once"
        # (not first unless it has to be: nobody has judged it by ear yet)
        got = *((filt, slow) if f["strong"] else (slow, filt)), ("echo", "the first voice is gone before the second is there" if f["sing"] else "nothing sounds together, so nothing clashes")
    elif f["by_hand"]:
        got = ("slow", "kept short, as a beat played by hand drifts"), ("filter", PLAIN["filter"]), ("cut", "no time to drift apart")
    elif f["jump"]:
        got = ("slow", "the step in energy comes with the bass change"), ("cut", "makes the jump the point"), ("echo", "a breath before the jump")
    else:
        got = ("slow", PLAIN["slow"]), ("filter", PLAIN["filter"]), ("cut", PLAIN["cut"])
    return list(got)


def length(blend, bars):
    """How many bars a blend on the beat lasts by itself, where a slow one would last so many."""
    return min(bars, N.LENGTH[blend])
