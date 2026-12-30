"""Every number the Mixtape engine judges by, in one place. They are guesses to be set by ear, on one scale of cost, "how
much would I mind": 0.1 a shrug, 0.3 heard by someone listening for it, 0.6 heard by most, 1 a clash.

Tempo changes are in log percent (score.lp): they add up, and up then down by the same amount is back where it was.
"""

# ---------------------------------------------------------------- limits (the caller sets them; these are the defaults)
TEMPO = 4.0            # % a song may be sped up or slowed down, at any moment. 3 to 4% is where a voice starts to sound
TEMPO_MOST = 15.0      # hurried; 8 is a turntable's whole range. Past 10 a song is heard to be another speed (Weave asks for
                       # 7 to start with: static/mixtape.js FAR)
KEY = 1                # semitones. One turns most clashes into neighbors; two change who is singing
KEY_MOST = 3

# ---------------------------------------------------------------- what a change costs
BEND = (0.01, 0.005)   # a song leaning d% toward its neighbor at a join, for a minute: a*d + b*d*d. 2%: 0.04, 4%: 0.12. The
                       # limit is what says "too far"; inside it a lean is a small thing (by ear: 3.7% each "worked great")
FREE = 2.0             # a whole song moved for good (drift, steady): nearly free up to here ...
LASTS = (0.02, 0.03)   # ... a*d, + b*(d - FREE)^2 above it. 2%: 0.04, 4%: 0.2, 6%: 0.6. Never quite free: nothing moves for nothing
DRIFTS = 0.3           # in mode drift that is what was asked for: so much of it counts
SEMIS = (0.0, 0.3, 0.7, 1.1)   # 1 semitone: worth it to turn a clash (0.9) into a neighbor (0.12), not to polish what works
STRETCHED = 0.01       # per % that has to be time-stretched instead of played faster like tape
FOLLOWS = 0.5          # % below which the pitch may follow the tempo (9 cents); above it the pitch is held
EARNS = 0.35           # a key shift has to make one end of its song better by this much: a clash undone, not a polish
WORSE = 0.05           # a key shift that makes either end of its song worse by this much is taken back

# ---------------------------------------------------------------- what a join costs
FIFTHS = (0.0, 0.12, 0.45, 0.75, 0.9, 1.0, 1.0)  # keys by steps round the circle of fifths: 1 one note differs, 5 a semitone, 6 a tritone
SAME_TONIC = 0.5       # C minor into C major: three steps on paper, but the home note stays
UNSURE = 0.35          # a key nobody could read: not free, not a clash
BARE = 0.2             # what is left of a key clash where one side has no chords playing (drums alone)
TUNING = (15.0, 0.3)   # two songs' tuning may be this many cents apart; at 50 (a quarter tone) it costs this
SHORT = ((8, 0.55), (16, 0.4), (24, 0.15), (32, 0.0))    # an overlap of only so many seconds (by ear: 14 to 21 s was too fast
                       # on nearly every one of ten pairs, 32 to 38 right on both of two)
LOOPED = 0.1           # bars that go round to make an overlap longer, against having the length in the song ...
LOOPED_OLD = 0.05      # ... and more for the old song's: it has been heard, and is known to go on
VOICES = 0.5           # two voices at once
VOICE_UNKNOWN = 0.5    # how much voice to expect where nobody listened for it
WEAK = 0.3             # each side's stretch, times how far it is from a good one (features.regions)
LEVEL = (6.0, 0.02)    # the two sides' levels, each against its own song: dB that pass, and the cost of each one more
LOOSE = 0.08           # a beat played by hand has to be followed (each)
UNTRUSTED = 0.15       # ... times how little its grid is trusted
COUNTED = 0.18         # one counted at double or half the other's: it lines up, but the feel changes
FADES = {2: 0.05, 1: 0.6}      # joined by ear, by how many of the two have no beat: a beat that stops and starts again
                       # between every two songs is worse than most matched joins, so songs without one end up together
CUT = 1.6              # two beats that can't be brought together: worse than nearly any matched join
FREELY = dict(cut=0.0, echo=0.0)     # those two where the beats would fit: nothing is wrong with them
CUT_KEY = 0.35         # how much of a key clash a cut leaves (nothing sounds together)
ENERGY = (0.08, 0.9, 1.3)      # a step in energy (0..1) that passes, the cost of the rest, and how much worse a drop is
# A hole in the middle: how far (dB) the sum of the two songs stays under the quieter of the songs either side. By ear, both joins
# that fell about 7 dB for 4 bars were "thin in the middle", under every blend. The first 2 to 3 dB are what blending does.
THIN = ((2.5, 0.0), (4, 0.1), (6, 0.4), (9, 0.7), (14, 1.0))
THIN_HIGH = ((6, 0.0), (10, 0.3), (16, 0.6))       # ... in the highs alone (they come and go more)
THIN_SAID = 0.08       # from this cost up it is given as a reason of its own (below, it is part of the place)
DIP_BARS = 3           # it has to last so many bars: a break of a bar or two is music
DIP_AFTER = 4          # bars past the overlap that count too: the old song has gone, and is the new one there?
DIP_LOOK = (8, 16)     # bars before and after a join over which the songs either side are measured
# Two songs in each other's way (clutter.py): how badly two chords rub, 0..1: with a note in common but from no one key; from one key with
# none in common (F over G minor: it passes); from no one key; the roots a semitone or a tritone apart, or two notes a semitone off
# By ear it is not proven: of three joins that bothered the listener it finds one, and it can't tell the better place in either pair
RUBS = dict(shared=0.4, neighbors=0.3, apart=0.7, far=1.0)
RUB_BARS = 4           # it is judged over the worst so many bars on end ...
CLUTTER = ((0.6, 0.0), (0.7, 0.08), (0.8, 0.12))     # ... and costs this, for the chords (two voices: VOICES): only a strong clash, and only enough
                       # to choose between two places that are as good. Chords that clash all through a slow blend come to 0.8
RUB_HEARD = 0.45       # a bar that rubs this much is part of the stretch that is pointed out ...
RUB_LEAST = 4          # ... if it lasts so many bars: one chord that passes is music
CLUTTER_SAID = 0.04    # ... from this cost up
# A beat that stumbles while it carries the join (steady.py): how alike a bar is to those around it, against what is usual in the song, from
# falling apart to fine; how alike its bars usually are, from telling nothing to telling all; how far off in length, from fine to stumbling;
# over how many bars on end; how long after the overlap it still counts; and what it costs: nothing until it is plain
STUMBLE = dict(alike=(0.25, 0.75), usual=(0.4, 0.7), length=(0.015, 0.05))
HOLD_BARS, HOLD_AFTER = 4, 8
HOLDS = ((0.5, 0.0), (0.65, 0.25), (0.9, 0.45))
HOLD_SAID = 0.05
QUIET = 5.0            # a song so many dB under what it is when it is there is quiet
WORDS = ((0.55, "Easy"), (1.2, "Works"), (99.0, "Rough"))      # up to this cost; joined without the beat: "Off the beat"
OFF = "Off the beat"

SIZES = ((0.45, "big"), (0.15, "some"), (0.05, "small"), (0.0, "none"))      # a reason's size, from this cost up
UNCLEAR = 0.6          # a key surer than this is stated; under it the reasons say it is unclear
BARELY = 0.4           # less of a stretch than this with chords playing: "hardly any chords there"
SINGING, SILENT = 0.4, 0.15    # voice over so much of a stretch: it sings there; under so little: nobody does

STYLE = 0.0            # two styles far apart. Off (no cost, not said) until it passes by ear: of seven joins heard, it called the
                       # best one far and missed the one whose styles didn't match. 0.1 is what it was built for: a fifth of a key clash
STYLE_FAR, STYLE_CLOSE = 0.25, 0.67    # of random pairs of the collection, so many sound less alike: up to the first a pair may be
                       # far apart (if its genre or its drums say so too), from the second on it is close
STYLE_DRUMS = (0.15, 0.5)      # drums on one side only: under the first there, over the second here
BASS_HZ = 150          # what counts as bass (the kick with it)
BASS_THERE = (18.0, 12.0)      # it is there when it is no more than this many dB under the song's loudness, and under its own bass at its fullest

# ---------------------------------------------------------------- an order
BREAK = 6.0            # a join off the beat nobody asked for: worse than any two that work
SHAPE = 1.2            # how much an energy shape counts, against the joins
PEAK = 0.7             # where along an arc the energy is highest
KICKS = 160            # how many times the search shakes the order and settles again (past 40 songs fewer: each takes longer)
ASKED = ((0.6, "big"), (0.2, "some"), (0.0, "none"))    # what a pin or a lock costs the order, from this up
GROUP = WORDS[1][0]    # a join up to this cost keeps two songs in one group (none of it is Rough)

# ---------------------------------------------------------------- how a join is played
LONG_S = 40.0          # seconds two songs should overlap (by ear: 32 and 38 s won, 16 to 19 were too fast): the multiple of 8 bars nearest ...
LONG_BARS = (16, 32)   # ... within these: 16 bars up to 120 bpm, 24 up to about 165, then 32
HELD_BARS = 16         # ... and no more than this where the keys or two voices are against it, or a beat is played by hand
LEAST_BARS = 8         # never shorter by itself
ALL_THROUGH = 0.8, 0.7, 0.5    # both sing in so much of it, or the keys cost so much and the chords rub in so many of its bars: strongly, all the way
SHAKY = 0.5            # two beat grids, the worse of them trusted less than this: better not to lean on them
JUMP = 0.25            # a step in energy the transition should make something of
LENGTH = dict(slow=32, xfade=32, filter=16, eq=32, bassline=32, loop=16, stems=32, chords=32, quiet=8, drop=8, fade=32)    # the most bars each blend takes by itself. Without bars: echo, cut, and a fade of songs whose beats can't meet
FITS = (4, 8, 16, 24, 32, 48, 64, 96, 128)     # the lengths Fix goes through. By hand it is any number of bars both songs have, from the first of them on ...
EVERY = 4              # ... and this many at a time where nothing finer is asked for
STAY = 4               # bars a song is by itself between its two joins at the least, when you shape them
AGAINST = 0.4          # the key cost from which the keys are against it
# The blends made by recipe, as data (docs/plans/mixtape-transitions.md). For the new song and the old one: its level, a bell
# on its mids and a shelf on its highs, in dB, at places along the overlap: 0 its start, 1 its end, 1/2 the phrase line where
# the bass changes hands (each half is stretched to meet it there). None: silence. "swap": the place
# the bass begins to. swap: how many bars the bass takes to change hands, up to the line.
BLENDS = dict(slow=dict(      # (by ear: better without any EQ but the bass change, which only made both songs thinner)
    swap=2,
    new=dict(level=((0, None), (1 / 8, -12), (1 / 4, -5), ("swap", -2), (1 / 2, 0), (1, 0)), mid=((0, 0), (1, 0)), high=((0, 0), (1, 0))),
    old=dict(level=((0, 0), ("swap", 0), (1 / 2, -3), (3 / 4, -5), (7 / 8, -12), (1, None)), mid=((0, 0), (1, 0)), high=((0, 0), (1, 0)))))
_FLAT = dict(mid=((0, 0), (1, 0)), high=((0, 0), (1, 0)))
# Each band changes hands at a line of its own: the highs a quarter in, the mids in the middle, the lows with the bass. One song always has it in full
BLENDS["eq"] = dict(swap=2,
    new=dict(level=((0, None), (1 / 8, -6), (1 / 4, 0), (1, 0)), mid=((0, -10), (3 / 8, -10), (5 / 8, 0), (1, 0)), high=((0, -10), (1 / 8, -10), (3 / 8, 0), (1, 0))),
    old=dict(level=((0, 0), (3 / 4, 0), (7 / 8, -6), (1, None)), mid=((0, 0), (3 / 8, 0), (5 / 8, -10), (1, -10)), high=((0, 0), (1 / 8, 0), (3 / 8, -10), (1, -10))))
# Both are full for the middle half, and the low end goes from one to the other in a beat, on the phrase line
BLENDS["bassline"] = dict(swap=0.25, new=dict(_FLAT, level=((0, None), (1 / 8, -6), (1 / 4, 0), (1, 0))), old=dict(_FLAT, level=((0, 0), (3 / 4, 0), (7 / 8, -6), (1, None))))
BLENDS["loop"] = BLENDS["slow"]        # (a few bars of the old song go round under it)
# The blends made of the songs' parts (parts.py), for songs that are prepared. Where each part changes hands, along the overlap (0 its start, 1 its
# end): one place: old and new change on that line; two: they cross between them; four: the old one leaves from, to, the new one comes from, to.
# clash: the music where their chords do. bare: there they are both without it: the old one's leaves, voice, bass and drums carry the join, and the
# new one's comes over so many bars (back) once nothing of the old one with a pitch is left. One voice and one bass at a time, always. By ear, on one long mix of four songs: a voice, a bass
# and a kit each change at once, on a line; only the music crosses.
STEMS = dict(
    stems=dict(squeeze=True),              # (its places are ways.py's: whose part is whose is the choice there)
    loop=dict(voice=(0, 0, 1 / 2, 1 / 2), music=(0, 1 / 16, 1 / 8, 1 / 4), bass=1 / 2, drums=3 / 4, thin=(1 / 4, 1 / 2)),
    bassline=dict(voice=1 / 2, music=(3 / 4, 1, 0, 1 / 4), clash=(7 / 16, 9 / 16), bass=1 / 2, drums=(3 / 4, 1, 0, 1 / 4), kick=True),
    chords=dict(voice=3 / 4, music=(1 / 4, 3 / 8, 1, 1), bass=3 / 4, drums=1 / 2, closes=(1 / 16, 3 / 8), opens=(3 / 16, 3 / 8)),
    quiet=dict(voice=(0, 0, 1, 1), music=(1 / 2, 1, 0, 1 / 2), bass=(0, 0, 1, 1), drums=(0, 0, 1, 1)),
    drop=dict(voice=1, music=1, bass=1, drums=1))
# What Weave weighs a place by: where the parts change hands there, about, whichever way they do in the end (ways.py)
WOVEN = dict(voice=11 / 12, music=(1 / 6, 1 / 2, 0, 1 / 3), bare=dict(voice=7 / 8, music=(1 / 4, 1 / 2), back=4), bass=2 / 3, drums=1 / 2)
# A Mixtape woven from end to end (weave.py): every join is as long as both songs have room for, and each follows close on the one before. What is held
# against a place for one: each length; so many bars of a song by itself (free: that are not, at the front of the Mixtape: first) and each more;
# a bar without drums, without bass, without a voice; a new beat that doesn't land with its bass; a voice cut in its line; the new voice kept out; how
# much of the new song is left out; chords that rub; and where they do, so that the music is out: that by itself, each bar of it, each of those nobody sings in
WEAVE = dict(lengths={48: 0.0, 32: 0.15, 24: 0.35, 16: 0.7}, free=8, first=16, alone=0.012, drums=0.5, bass=0.4, voice=0.15, land=0.4, cut=0.25, kept_out=0.1,
             skip=0.15, rub=1.0, bare=(0.2, 0.03, 0.04))
# The ways to share out the parts of two songs (ways.py), and what counts against one, beside what does in WEAVE: a bar without music; chords that rub, by how
# far they are heard over each other (music over music 1, a voice or a bass over the other's music, a voice over the other's bass); a bar in which only one
# of the songs is heard; parts that all change on one line; a bass or a kit off a phrase line; a part it is named for that is hardly there. there: less of a part than
# this, and a song has none; clash: rubs so much on average, they do for long; cross: the bars the music takes; voices: how many of a voice's lines are looked at
WAYS = dict(music=0.25, rub=1.5, over=0.7, low=0.4, alone=0.12, at_once=0.05, off=0.02, thin=0.3, there=0.08, clash=0.35, cross=8, voices=6)
# One part at a time (ways.one): in a join of 16 bars, the bars each part takes to change hands, one after the other; the voice between two lines near its
# bar. A longer or shorter one is spread out the same way, but drums and bass take wide bars at the most, the music slow. least: bars there must be.
# early: the filter over the drums (SQUEEZE) opens so many seconds before the last beat, or it cuts into the hit that is on it. By ear, on one join
ONE = dict(of=16, drums=(3, 5), bass=(7, 9), music=(8.5, 13), voice=14, wide=2, slow=8, least=8, early=0.04)
WHOLE = ("loop", "bassline")   # those of them that can be made of whole songs too (BLENDS)
VOICE_NEAR = 4, 0.05   # the voices change within so many bars of their place, where no line is cut; what each bar away from it counts
# Where the drums change before the bass: a high-pass climbs over both kits from so many bars before that (hz: at the change, and by the end), a
# low-pass comes down to meet it (then: how far along; low), and they are turned up as they narrow (lift, dB). On the last beat the highs and the
# body are back, on the bass's line the kick. least: bars there must be between the two; most: over no more
# than so many. By ear, step by step
SQUEEZE = dict(before=4, most=8, hz=(200.0, 800.0), then=0.25, low=1800.0, body=150.0, lift=8.0, least=4)
MADE_OF = dict(bass=0.5, drums=0.5), dict(music=0.7, voice=0.3), dict(drums=0.7, music=0.3)      # what makes a song's lows, mids and highs, about
DROP = dict(bars=4, full=0.7, gone=0.35)       # a drop: drums and bass there in full for so many bars, after as many without one of them
NO_DRUMS = 0.15        # a bar with less than this of its drums has none
ROUND_BARS = 4         # the new song's chords that go round
ROUND_FITS = 0.2, 0.15 # they may rub this much against the old song's at the most, and so much less than the songs do as they lie
SWEEP = ((0, 20), (1 / 4, 200), (3 / 4, 4000), (1, 20000))     # the filter handoff's one cutoff (Hz) along the overlap, straight on a log scale:
                       # slow where the voices and chords are
ECHO = dict(bars=4, beats=0.5, low=-6.0, wet=0.35, feedback=0.7, dull=4500.0)     # the echo out: over its last bars the old song's lows sink by so many dB and
                       # echoes so many beats apart come up to this level; past the line they ring on, each this much of the last
DESK = dict(kill=24.0, reach=0.75, ease=2, last=0.5, smooth=0.03)      # the controls of a transition (desk.py): what a mid or high knob takes away at the most (dB); how far a
                       # take turns the high- and low-pass; the bars over which what you moved comes in and goes, and those before the end by which all
                       # is where it has to be; the seconds nothing in a take is quicker than
CUT_HZ = (10.0, 180.0) # the low cut that changes the bass over: open, and shut. Two 12 dB stages of Live's EQ Eight
BELL_HZ, BELL_Q = 670.0, 0.5   # the mids (180 Hz to 2.5 kHz)
SHELF_HZ = 2500.0      # the highs
GLIDE = 8              # bars before and after an overlap over which the tempo moves ...
GLIDES = (0, 4, 8, 16, 32)     # ... or as many as you choose (0: at once, on the line)
AROUND = 4             # bars heard before the first glide and after the last in a preview
EDGE = 0.05            # of a filter handoff at either end is a fade: what the filter leaves there comes and goes without a click
XFADE_SWAP = 1         # bars the bass takes to change hands in the plain crossfade, in the middle
AS_IS = 0.25           # % off its own speed up to which a song is left unprocessed ...
AS_IS_MS = 3.0         # ... as long as no beat of it is this far off the line ...
ALONE_MS = 15.0        # ... or this far, where it plays by itself

# ---------------------------------------------------------------- reading a song (features.py)
LONGEST, SHORTEST = 30 * 60, 30        # seconds: longer is an album side (and GBs to decode), shorter has nowhere to mix
STEADY, WANDERS = 1.5, 7.0     # % between a song's slow and fast bars: up to here machine-steady; past there no grid to rely on
TAP, TAP_OFF = (8, 3), 12.0    # bars each side a bar line is smoothed over: usually, and where that moves it by so many ms
HIT_MS, HIT_NEAR = 45, 12      # ms either side of a beat its hit is looked for; and how far one part of a song may differ from the whole
HIT_FAR, HIT_SURE = 32, 2.0     # ... unless it is heard this clearly there: then up to so far (an intro on other drums)
HIT_CLEAR = 1.4        # how far the hits must stand out of what is around them to move the bar lines onto them
EVEN = 0.4             # ... and up to here there is one tempo, whichever bars are asked about
SAME_PACE = 1.5        # % that the stretches kept at one end of a song may differ in tempo
PHRASE = 8             # bars: what dance and pop songs change in
LENGTHS = (8, 16, 24, 32)       # bars a stretch to mix over can have
WITHIN = 90.0          # seconds from an end it can be (and never past a third of the song)
KEEP = 4               # stretches kept at each end: the pair decides which it uses ...
FULL = 3               # ... and so many more, chosen for being full where the other song needs it (the new one late, the old one early)
FADE_S = (8.0, 24.0)   # a song without a beat: the shortest and longest stretch to fade over
GOOD = dict(voice=0.30, alike=0.22, even=0.13, phrase=0.15, long=0.20, quiet=0.15)   # what makes a stretch good (quiet: takes off)
SUNG = dict(verse=0.8, chorus=0.9, intro=0.15, outro=0.3, inst=0.05)   # voice to expect in a section where nobody listened;
SUNG["break"] = 0.2                                                    # ... anywhere else: VOICE_UNKNOWN
# Beat 1 (downbeat.py). on: whether it is moved to where another listener consistently hears it (off until that has been heard; the check
# itself, and moving it by hand, don't depend on it); other, own: the middles of the passages the other listener and Beat This by itself
# hear, along the song, and secs: how long they are; least: how many first beats the other listener, Beat This and the known parts must have
# to say anything; share: how many of those must fall on one beat; backed: how many passages must back Beat This where the other agrees
BEAT1 = dict(on=False, other=(0.35, 0.65), own=(0.3, 0.5, 0.7), secs=60.0, least=(8, 6, 6), share=0.8, backed=1)
LOOP_BARS = (8, 4)     # bars that can go round, best first
LOOP_TIMES = 4         # how many times in all, at most
LOOP_SEAM = 0.8        # how alike the sound must be where it jumps back and where it would have gone on (0..1)
LOOP_BEAT, LOOP_VOICE = 0.6, 0.05     # its beat at least this even; and no more voice than this in any bar of it (not known: it never goes round)
ODD = 0.25             # a bar of another length inside a stretch: from there on the two songs' bars no longer start together
SKIPPED = 0.4          # what leaving out the most of a song costs its stretch (a mix of whole songs)
STRAYS = 0.06          # a stretch is worse by this much for each % its tempo strays within it
SURE = dict(here=1.0, near=0.85, song=0.7, guess=0.5, file=0.35, you=1.0)      # how far to trust a key, by where it was read
# A minor key whose fifth is a major chord (features._by_fifth): how far that chord counts for the key; the least of the song it takes; how much of it
# may be heard as minor; how much of the song the key's other chords take; and by how much the key must fit better than any without it
FIFTH = dict(counts=0.9, least=0.15, wavers=0.25, rest=0.3, clear=0.1)
# How well a whole order fits, 0..100 (orders.py): what a join takes off by its cost. By the 26 joins judged by ear: those liked cost 0.23 to 0.70, but for two; the
# first disliked ones 0.56 and 0.58, most from 0.97 on. FIT_OFF: the least a join off the beat takes
FIT = ((0.0, 0.0), (0.25, 5.0), (0.55, 15.0), (0.95, 40.0), (1.2, 60.0), (1.6, 85.0), (2.5, 100.0))
FIT_OFF = 85.0
# Other orders to choose from: how many searches (turns: each keeps off the joins there are by so much, again; leans: how hard a climb or a fall is asked for), and how
# hard each looks; other: the least share of its joins another mix has for itself; worse: so many points under the best is not offered; alike: so many are no difference; trend:
# how steadily a tempo or the energy goes one way to be said to
ORDERS = dict(turns=10, again=0.08, leans=(0.15, 0.5), kicks=24, other=1 / 3, worse=15, alike=2, trend=0.75)
