"""Every number the Mixtape engine judges by, in one place. They are guesses to be set by ear, on one scale of cost, "how
much would I mind": 0.1 a shrug, 0.3 heard by someone listening for it, 0.6 heard by most, 1 a clash.

Tempo changes are in log percent (score.lp): they add up, and up then down by the same amount is back where it was.
"""

# ---------------------------------------------------------------- limits (the caller sets them; these are the defaults)
TEMPO = 4.0            # % a song may be sped up or slowed down, at any moment. 3 to 4% is where a voice starts to sound
TEMPO_MOST = 8.0       # hurried; 8 is a turntable's whole range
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
FREELY = dict(cut=0.0, echo=0.0, fade=0.6)     # those three where the beats would fit: nothing is wrong with them, but a fade lets two beats run apart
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
LENGTH = dict(slow=32, xfade=32, filter=16)    # the most bars each blend takes by itself. The ones without bars: echo, cut, fade
FITS = (4, 8, 16, 24, 32, 48)  # the lengths a hand may choose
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
SWEEP = ((0, 20), (1 / 4, 200), (3 / 4, 4000), (1, 20000))     # the filter handoff's one cutoff (Hz) along the overlap, straight on a log scale:
                       # slow where the voices and chords are
ECHO = dict(bars=4, low=-6.0, wet=0.35, feedback=0.7, dull=4500.0)     # the echo out: over its last bars the old song's lows sink by so many dB and
                       # half-beat echoes come up to this level; past the line they ring on, each this much of the last
CUT_HZ = (10.0, 180.0) # the low cut that changes the bass over: open, and shut. Two 12 dB stages of Live's EQ Eight
BELL_HZ, BELL_Q = 670.0, 0.5   # the mids (180 Hz to 2.5 kHz)
SHELF_HZ = 2500.0      # the highs
GLIDE = 8              # bars before and after an overlap over which the tempo moves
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
