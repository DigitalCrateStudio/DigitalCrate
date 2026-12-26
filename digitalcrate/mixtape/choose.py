"""Which kind of transition suits two songs: three to offer, best first, each with its reason (docs/plans/mixtape-transitions.md,
"Choosing a style"). The first row that is true wins. Of the kinds in that plan these are made so far: numbers.LENGTH's.

    styles(facts)  ->  [(blend, say), ...]
"""
from . import numbers as N

PLAIN = dict(slow="the new song grows under the old one before the bass changes over", filter="cleaner: each song has a part of the sound to itself",
             cut="lively: one stops and the other starts on the beat", echo="the old song dissolves into its echoes, so nothing has to match",
             fade="the two melt into each other", eq="highs, mids and lows change over one after the other, so nothing is there twice",
             bassline="both run together, and the bass goes from one to the other on the beat", loop="a few bars of the old song go round under the new one",
             stems="drums, bass, music and voice change hands one after the other", vocal="the new voice sings over the old song's music, then the music follows",
             acapella="the old voice sings on over the new song's music", chords="a few of the new song's bars that fit go round under the old voice",
             quiet="the old beat stops, and the new one starts after a breath", drop="the old song builds up, and the new one drops",
             weave="the parts of the new song come in one by one while the old one's still play")


def styles(f):
    """f: dict(old, new: whether each has a beat; meets: whether the limits let the beats run together; trust: how far the worse of the two
    beat grids is to be trusted, 0..1; sing: both do; clash: the keys or the chords do; strong: one of the two all the way through; by_hand; jump: a big step in energy;
    parts: both are prepared, so they can be taken apart; and then drop, quiet, round, bridge, sings: Table._chances)"""
    had = f.get if f.get("parts") else lambda k: None
    over = lambda *also: [x for x in also if x][:1]
    if not f["old"] and not f["new"]:
        got = ("fade", "neither has a beat, so there is nothing to line up"), ("echo", "the old song ends sooner, in its echoes"), ("cut", "no overlap at all")
    elif not f["old"] or not f["new"]:
        got = ("fade", "only one has a beat, so it is faded over the other"), (
            ("echo", "stops the old beat and lets it ring") if f["old"] else ("cut", "the new beat starts at once")), (
            ("cut", "no overlap at all") if f["old"] else ("echo", "the old song ends sooner, in its echoes"))
    elif not f["meets"] and had("parts"):
        got = ("quiet", "the old beat has gone before the new one starts, so they don't have to fit"), ("echo", "hides that the beats don't fit"), ("cut", "quicker: the change is the point")
    elif not f["meets"]:
        got = ("echo", "hides that the beats don't fit"), ("cut", "quicker: the change is the point"), ("fade", "both beats are heard at once for a while")
    elif f["trust"] < N.SHAKY:
        got = ("echo", "the beat isn't certain, and this needs none"), ("cut", "no overlap that could drift apart"), ("slow", "only if the bars line up: check the first beat")
    elif (f["sing"] or f["clash"]) and had("parts"):
        clash = f["clash"]
        got = ("stems", "the voices never meet, and the chords only for a moment" if clash and f["sing"] else "the keys or chords clash, so the music is together only for a moment" if clash else
               "both sing there, and this way one voice follows the other"), *(
            over(clash and had("bridge") and ("chords", "a few of the new song's bars that do fit go round first"), not clash and ("vocal", "the new voice comes first, over the old song's music"),
                 had("round") and ("loop", "only drums and bass of the old song go on, so nothing clashes"))), ("filter", "less of both is heard at once")
        got += (("echo", "nothing sounds together, so nothing clashes"),) if len(got) < 3 else ()
    elif f["sing"] or f["clash"]:
        slow = "slow", "both voices are heard for a while" if f["sing"] else "the keys or chords clash for a while"
        filt = "filter", "both sing there, and this keeps them further apart" if f["sing"] else "the keys or chords clash, and less of both is heard at once"
        # (not first unless it has to be: nobody has judged it by ear yet)
        got = *((filt, slow) if f["strong"] else (slow, filt)), ("echo", "the first voice is gone before the second is there" if f["sing"] else "nothing sounds together, so nothing clashes")
    elif f["by_hand"]:
        got = ("slow", "kept short, as a beat played by hand drifts"), ("filter", PLAIN["filter"]), ("cut", "no time to drift apart")
    elif f["jump"] and had("drop"):
        got = ("drop", "makes the most of the jump: one builds up, the other drops"), ("slow", "the step in energy comes with the bass change"), ("stems", PLAIN["stems"])
    elif f["jump"]:
        got = ("slow", "the step in energy comes with the bass change"), ("cut", "makes the jump the point"), ("echo", "a breath before the jump")
    elif had("parts"):
        old, new = f["sings"]
        got = ("slow", PLAIN["slow"]), ("stems", PLAIN["stems"]), *over(had("drop") and ("drop", PLAIN["drop"]), new and ("vocal", PLAIN["vocal"]), old and ("acapella", PLAIN["acapella"]), ("filter", PLAIN["filter"]))
    else:
        got = ("slow", PLAIN["slow"]), ("filter", PLAIN["filter"]), ("cut", PLAIN["cut"])
    return list(got)


def length(blend, bars):
    """How many bars a blend on the beat lasts by itself, where a slow one would last so many."""
    return min(bars, N.LENGTH[blend])
