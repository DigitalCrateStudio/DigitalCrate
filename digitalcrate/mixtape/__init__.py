"""The Mixtape: whole songs in the best order, with smooth transitions (docs/plans/mixtape.md). The engine, no page.

    numbers    every number it judges by, to be tuned by ear
    features   what a song is like at both ends, read once and kept; your corrections; any stretch you choose
    score      one song into the next: a cost, a word (Easy, Works, Rough, Off the beat) and the reasons
    steady     whether the beat holds while a song carries a join
    clutter    whether two songs' chords and voices get in each other's way, bar by bar
    choose     which kinds of transition suit two songs
    shifts     how far each song is moved for good, for the whole order at once
    order      the search for the best order around pins and locks
    plan       suggest, evaluate, groups, bridges, swaps, after: the answers a page needs
    orders     several orders to choose from, and how well an order fits, as one number
    downbeat   which beat is beat 1, by more than one listener
    timeline   which bar of which song sounds when, at what tempo
    parts      joins made of the songs' voice, music, bass and drums, each changing hands on a line of its own (numbers.STEMS)
    places     where in a song a join can be built: drops, stretches without drums, bars that can go round
    desk       a join as a mixer's faders and knobs: what they do along it, its takes, and what you move by hand; and all of it for the page to mix itself (live)
    ways       a join of the songs' parts: whose voice, music, bass and drums are heard together, every way there is, best first
    weave      every join of a Mixtape made of the songs' parts, one close on the other
    preview    one join as sound: the two songs apart on one clock, and the blends (numbers.BLENDS: made by recipe)
    whole      the whole Mixtape as sound, in pieces: to play it through, and to save it as a file
    liveset    the whole Mixtape as an Ableton Live set
    web        what the page asks the server, a function per call (serve.py: /api/mixtape/...)
    pictures   waveforms of songs and joins, and a blend as curves, for the page to draw
    work       what goes on behind it: songs being read, previews being made
    saved      saved Mixtapes

The calls (feats is what features() returns; every answer is ready for JSON; ids are track ids):

    features(ids, fixes={id: {count, bpm, first, beat1, key}})  ->  (feats, {id: why it can't be used})
    suggest(feats, limits, first, last, places, locks, joins, off, shape, seed, everything, semis, apart)
    evaluate(feats, order, limits, joins, semis)
        -> v, limits {tempo, key, mode, bpm, keep, own}, bpm (mode steady), order [ids], cost, words {word: how many}, notes [text]
           songs [{track, artist, title, duration, semis, change (% for good), how, say, limit {tempo, key}, energy, loudness, gain (dB),
                   beat1 {moved, by: you or found, sure} or null: no bars,
                   tempo {bpm, first, last, also, grid, meter, trust, played},
                   key {start, end (as played), start_was, end_was: {name, camelot, sure} or null, unsure}, fixed [names of your corrections]}]
           joins [{a, b, on, word (Off the beat: the beats can't be brought together), chosen (the blend is yours), cost, blend (numbers.BLENDS, xfade, filter, numbers.STEMS; off the beat echo, cut, fade, quiet), bass, out, into (bars, or null),
                   bars, bars_b (as heard, rounds included), out_s, into_s, secs, count, short (a or b: whose room it is limited by),
                   swap (the bar of the overlap the bass has changed hands on; null: the old song's leaves with it), style (close,
                   different, far, or null: not known),
                   who (stems: whose voice, music, bass and drums are heard in its middle: a letter each, A, B or -; or one: one part at a time, ways.py), ways [every who there is, best first],
                   one (why it can't be one part at a time, or null: it can); else null,
                   take (0: the usual one), does (what this take does, or null), takes (are there others),
                   controls [those of this kind, desk.py], deck {control: [[where, value], ...] played, or {at, auto}: held there (desk.py)} or null,
                   loop: {side: a or b, from (bar), bars, times (played in all)} or null: when that song reaches bar from + bars it
                   goes back to from,
                   hand {of, voice, music, bass, drums: [the old one leaves from, to, the new one comes from, to]} in bars of the overlap, or
                   null: it is not made of the songs' parts; voice, music, drums: the one bar each is known by (swap: the bass's),
                   bridge {from, bars}: bars of the new song's chords that go round under the old one, or null,
                   moves (both, a or b: who goes to the other's tempo), glide (the bars that takes, null: the usual),
                   cant {blend: why it can't be made here},
                   styles [{blend, bars, word, say}] the three kinds to offer, best first (choose.py), and yours if it is another,
                   clutter {share, from, to (bars of the overlap), what (chords, voices)} where both songs' chords rub or both sing (clutter.py), or null,
                   tempo {a, b, meet, change_a, change_b (%), pitch}, keys {a, b, unsure}, voices {a, b},
                   why [{what, cost, say, size}] biggest first}]
           not_placed [{track, fact, say, needs, limit, nearest, can}]    (evaluate: always empty, the order is yours)
           asked [{what: lock or pin, a, b or track, cost, size}] most costly first
    judge(feats, order, limits, joins, semis, apart)   -> the same for joins shaped by hand in part, brought to what fits; each join also has
           by (suggested, you), suggested {out, into, bars, blend, swap}, room {out, into: [from, to], bars, start, end: [least, most], stop} (plan.judge), apart (you keep the two apart)
    groups(feats, limits)                    -> groups [{songs, tempo, say}], alone [{track, nearest, say}]
    bridges(feats, a, b, pool, limits)       -> now (the join as it is), bridges [{track, semis, change, word, cost, joins}], say
    swaps(feats, order, place, pool, limits), after(feats, a, pool, limits)  ->  [the same as bridges' bridges]
        joins you pass in: a, b, and any of out + into, bars, blend, bass, swap, voice, music, drums (the bar each changes on), bpm, moves, glide, loop (false: none), who, take, deck
    timeline(state, feats)
        -> v, length (s), beats, tempo [[beat, sec, bpm]], tracklist [{at, track, artist, title}], problems [{track, say}]
           songs [{track, semis, count, bar (beats of the line in one of its bars), start, end: {beat, sec, song (s), bar}, most (%), markers [[bar, song s, beat, sec]],
                   parts [[first marker, last marker]]: the pieces it is played in, more than one where bars go round}]
           joins [{a, b, on, blend, bass, start, end: {beat, sec}, bpm, glide: {a, b}: the beats each song's tempo moves over}]
"""
from .features import features, stretch
from .plan import after, bridges, evaluate, groups, judge, suggest, swaps
from .timeline import timeline

__all__ = ["features", "stretch", "suggest", "evaluate", "judge", "groups", "bridges", "swaps", "after", "timeline"]
