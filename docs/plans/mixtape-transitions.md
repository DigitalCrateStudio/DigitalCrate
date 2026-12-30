# Plan: Mixtape transitions, which kind and how long

Status: mostly built, in some places differently. It extends [the Mixtape plan](mixtape.md). The numbers in use are in `mixtape/numbers.py`; those here were starting points.

| Here | In the app |
| --- | --- |
| About 45 seconds | About 40: 16 bars up to 120 bpm, 24 up to about 165, then 32. Up to 64 by hand |
| Slow blend | Built, without its mid and high moves: only the bass is changed by EQ |
| Filter sweep, Echo out, Cut, Long fade | Built. The reverb tail for Echo out isn't |
| Loop bridge | Built as **Loop**. Bars also go round, at either song, where one is too short |
| Part by part | Built, as **Stems** (whose voice, music, bass and drums are heard is stepped through, best fit first), three more styles, and Weave for a whole Mixtape. **Loop** and **Bass swap** use the parts too, where both songs have stems |
| One part at a time | Built (Dec 29, 2026) as a kind of its own under **Stems**: drums, bass, music, voice, spread over the whole overlap (`ways.one`, `numbers.ONE`). By ear it won clearly on one pair and made no difference on two, so it is a choice, never the default, and the app doesn't suggest it. Its filter over the drums opens 40 ms before the last beat: opening on it, as the other way does, made the hit there stand out by more than 3 dB in 21 of 69 joins |
| Quiet-part change | Built as **Breakdown**, for songs with stems only |
| Let it finish | Not built |
| EQ blend, Bass swap | Added since |
| Three to choose from, the first suggested | Built (`choose.py`) |
| A hint when two styles are far apart | Built, and off: it didn't agree with what was heard |
| Skip to the middle of a preview | Not built. A click on the picture plays from there |

## Why

In a blind test of ten joins (8 bars, crossfade, bass swap) nearly every one was judged too fast, including those that worked. One worked fast and "could still work slower".
One pair didn't match in style, one had keys that didn't flow well, and one was not great. So: longer by default, more than one kind of transition, and the choice in reach.

**The short version**

1. **Default to about 45 seconds**, rounded to whole 8-bar phrases (16 to 32 bars), not 8 bars.
2. **Change the shape, not only the length.** In today's crossfade the two songs are within 6 dB of each other for only 41% of the overlap: 3.3 bars of 8, about 7 seconds at
   120. It sounds shorter than it is.
3. **Eight styles, plus one for songs with prepared stems.** The page names one and offers two more.
4. **When a pair is difficult, change the style or the place, not just the length.** Today the engine shortens to 8 bars.

## What the research says

Marks: **[M]** measured, **[T]** several teachers agree, **[1]** one source's opinion, **[J]** our own judgment or arithmetic.

### How long

| Finding | Mark |
| --- | --- |
| [1,557 real mixes, 20,765 transitions](https://arxiv.org/pdf/2008.10267), mostly house and trance: lengths peak at every 32 beats (8 bars). The two tallest peaks are 8 and 16 bars, about equal | [M] |
| Read off the bars of that paper's Figure 6: the middle length is about 65 beats (16 bars, 30 seconds at the set's average 127 bpm). Half lie between 34 and 105 beats (8 to 26 bars, 16 to 50 seconds). A quarter are about 8 bars or less, a quarter over 26. The figure stops at 250 beats and leaves out about a tenth of the transitions | [M], our reading |
| House and techno: 16 to 32 bars. Trance and progressive: [32, 64 or more](https://wearecrossfader.co.uk/blog/how-to-dj-trance-music/) | [T] |
| A general lesson: [16 bars standard, 8 if it gets crowded, 32 for sparse songs with long ends](https://cursa.app/en/page/dj-mixing-foundations-reliable-transition-types-eq-blend-filter-blend-drop-swap) | [1], typical |
| A bass swap mix starts with [60 to 90 seconds left](https://www.digitaldjtips.com/rock-the-dancefloor/five-basic-dj-transitions/) of a five-minute song; a plain fade takes 10 to 15 seconds | [1] |
| Hip-hop, pop and open format: [1 to 8 bars](https://djnajade.com/dj-transition-techniques/) (one DJ's own sets); [quick and theatrical](https://blog.pioneerdj.com/?p=6295), cuts and echoes | [T] on short, [1] on the numbers |
| In a [listening test of machine-made transitions](https://arxiv.org/pdf/2110.06525) inside a fixed 8-bar region (136 listeners), people complained that the learned ones were too fast, worst from voice to voice | [M] test, the complaint is from comments |

**How solid.** That real dance mixes center on 16 bars and vary widely is well measured, but by software that finds where each song stops matching the mix, which is not quite
when the fader moved. It says little about other music: nobody seems to have measured soul, hip-hop, indie or ambient mixes, and we found no test of which length listeners
prefer. **45 seconds is our guess [J]**, longer than the measured middle because a mixtape is heard sitting down, and because 8 bars failed here.

**Bars or seconds?** Eight bars last 26 seconds at 75 bpm and 11 at 174. Teachers count bars because changes must land on phrases; an ear judging "too fast" probably hears
seconds. So we aim for seconds and round to phrases [J].

### What moves, and when

- **Real transitions are not plain crossfades.** Models with separate bass, mid and high controls [match real mixes better than a single fader or a constant-power
  crossfade](https://mac.kaist.ac.kr/pubs/KimYangNam-dafx2022.pdf) (50,742 transitions); the authors add that real mixes keep fairly constant energy all the way through. [M]
- **We found no measured order of the bands.** The [paper most likely to have it](https://nime.org/proc/nime2021_87/) could not be opened.
- **One bass at a time.** The incoming song starts with its low end cut, and the bass changes hands on a phrase line. [T] The swap itself is quick even in a long blend: about
  [3 bars](https://wearecrossfader.co.uk/blog/mix-like-a-techno-dj-3-ways-to-mix-techno/) in one techno lesson,
  [4](https://cursa.app/en/page/dj-mixing-foundations-reliable-transition-types-eq-blend-filter-blend-drop-swap) in another. [T]
- **Mids or highs first? Teachers differ.** One brings the mids in over 16 bars and then trades the highs; others start with the highs or mids kept low. They agree on one lead
  at a time in the mids, where voices and chords live. [T]
- **A long blend has a middle.** A published [automatic DJ](https://github.com/aida-ugent/dnb-autodj) for drum and bass brings the new song in over 16 bars to 0.8, holds it,
  swaps the bass in one bar at the center, then holds the old one at 0.8 before taking it out over 16 more: 32 bars, both songs clearly there for most of it, loudness evened
  out. Eighteen fans of the genre [rated its mixes highly](https://link.springer.com/article/10.1186/s13636-018-0134-8). [M] that it was liked, [1] on the shape
- **Not everyone does this.** Some long house blends use [the faders alone, with hardly any EQ](https://djtechtools.com/2012/03/11/eq-critical-dj-techniques-theory/). [1]

### Where to join

- **Phrase to phrase.** Two DJs' entry or exit points in the same song fall within 8 bars of each other 74% of the time. [M] Start and end on 8-bar lines. [T]
- **The usual place** is the old song's ending over the new one's intro, best when one side is only drums. Otherwise use a breakdown, or [finish before the melody or voice
  arrives](https://www.digitaldjtips.com/how-pro-djs-know-where-to-transition-plus-a-big-cheat/). [T]
- **Not two voices, and never cut one mid-line.** [T] In a [2026 test on pop](https://arxiv.org/pdf/2610.33434) (103 listeners), choosing join points with the voice in mind
  scored 5.6 against 4.8 for the same system without; a professional DJ got 6.7 and a beat-matched crossfade 4.7. The two joins that cut a voice mid-phrase scored about 2
  among listeners who DJ. [M]
- **No intro or ending?** Loop [4 to 16 beats, or up to 16 bars, of drums](https://djtechtools.com/2017/09/11/mixing-songs-dont-dj-intro-4-common-techniques/), on either song
  or both. [T] [Eight bars bear repeating better than four, and minutes of it stall](https://www.mixgraph.io/glossary/loop-out). [1]

### When the songs don't match

- **Tempo.** 86% of songs in real mixes are moved less than 5%. [M] Past that: [echo or reverb out over 8 to 16 bars, meet in a breakdown with no beat, use half or double
  time, or leave a silence](https://www.musicradar.com/news/5-ways-to-change-tempo-in-your-dj-set); or [loop a few beats and bend the
  loop](https://wearecrossfader.co.uk/blog/3-easy-transitions-to-mix-any-genre/) to the new tempo. [T]
- **Key.** Only 2.5% of songs are transposed, nearly all by one semitone. [M] A study of [114 radio mixes](https://archives.ismir.net/ismir2013/paper/000210.pdf) found no sign
  that key drives the order; similar *sound* did. [M] (dance music, 2013 key detection.) Teachers: match keys, or don't let the pitched parts overlap. [T]
- **Different styles.** Cut or change over where the beat is absent, on [something the songs share](https://www.digitaldjtips.com/how-to-change-tempo-dj-sets/) (a voice, a
  guitar sound, a sample); use it sparingly. [1]
- **No beat.** Blend freely, with filters and matched keys, and [don't mix too soon](https://blog.pioneerdj.com/djtips/how-to-be-a-background-dj). Order and pacing matter
  [more than technique](https://ra.co/podcast/689). [1] We found no numbers; the lengths below are ours.
- **Played by hand.** Disco and soul mixes are [quick and tidy, ridden by ear](https://blog.pioneerdj.com/?p=6295), or the song is [warped at its two ends
  only](https://www.digitaldjtips.com/your-questions-how-do-i-mix-with-tunes-where-the-tempo-drifts/). [T]
- **Not mixing is a real choice.** David Mancuso played records [whole, without mixing, and without silence
  between](https://daily.redbullmusicacademy.com/2016/11/david-mancuso-dj-history-interview). [1] End-to-end is also one of the [five basics taught to
  beginners](https://www.digitaldjtips.com/rock-the-dancefloor/five-basic-dj-transitions/).

## The styles

L is the overlap. "Low", "mid" and "high" split at 180 Hz and 2.5 kHz. "Old" is the song leaving, "new" the one arriving. All recipes are [J], built from the findings above.
In every overlap, where the two gains add up to more than one song at full, both are turned down by √(old² + new²), so the middle doesn't swell.

| Style | What you hear | Default (allowed) | Builds on |
| --- | --- | --- | --- |
| **Slow blend** | The new song grows under the old one, they play together, then the old one leaves | ~45 s: 16 to 32 bars (8 to 64) | Crossfade with bass swap |
| **Filter sweep** | The old song thins from the bottom while the new one opens from the bottom | 16 bars (8 to 32) | Filter handoff |
| **Quiet-part change** | The beat drops away, and the next song comes up through the gap | 8 to 16 bars, 15 to 40 s | Fade; the place is new |
| **Loop bridge** | A few bars of the old song keep going as a bed while the new one arrives | 16 to 24 bars (8 to 32) | Slow blend; loops are new |
| **Echo out** | The old song dissolves into its own echoes and the next one starts through them | 4 bars before, 2 to 4 bars of tail | Echo out |
| **Cut** | One stops and the other starts, on the beat | 0 (up to 1 bar) | Cut |
| **Long fade** | Two songs without a beat melt into each other | 40 s (15 to 90) | Fade |
| **Let it finish** | The song ends as recorded, and the next one begins | 0 to 2 s of air | New; what the plan calls "Fade" |
| **Part by part** (prepared stems) | The old voice leaves first, then the bass changes, the drums last | 16 to 32 bars | New, later |

### Recipes

**Slow blend.** The bass changes on the phrase line nearest the middle (the later of two): bar 8 of 16, 16 of 24, 16 of 32. Stretch the two halves of this table to meet there.

| | 0 to 1/4 | 1/4 to 1/2 | At the phrase line | 1/2 to 3/4 | 3/4 to 1 |
| --- | --- | --- | --- | --- | --- |
| New, level | silence to -5 dB (-12 at 1/8) | -5 to -2 | to 0 | 0 | 0 |
| New, EQ | low off, mid -6, high -3 | mid to -3, high to 0 | low on over 2 bars | mid to 0 | flat |
| Old, level | 0 | 0 | to -3 | -3 to -5 | -5 to silence (-12 at 7/8) |
| Old, EQ | flat | high to -3 | low off over 2 bars | mid to -6, high to -6 | hold |

The songs are within 6 dB for a little over half of it: 13 bars of 24 (26 seconds at 120), against 3.3 bars in the test. *Needs* matching beats and room at both ends. *Hides*
a tempo change and an energy step. *Fails* on two voices, clashing chords, or a wrong beat grid.

**Filter sweep.** As built: one cutoff from 20 Hz to 20 kHz, old high-passed at it, new low-passed at it. Change the pace: cross 20 to 200 Hz in the first quarter, 200 Hz to 4
kHz over the middle half, the rest in the last quarter. No resonance. *Needs* matching beats. *Hides* clashing bass and, partly, clashing chords. *Fails* when too short (it
becomes an effect) or on thin songs, where the middle sounds hollow.

**Quiet-part change.** Find at least 4 bars with almost no drums near the join, in either song. Over them the old song falls: 0 to -6 dB by the half, silence at the end, low
cut at 120 Hz. The new one rises from silence at 1/4 to full at 3/4. Its drums may enter only once the old song is below -12 dB; if the new song starts with drums, it starts
at the end instead, on the phrase line. *Needs* no matching tempo. *Hides* tempo gaps and style changes. *Fails* if two beats are ever heard, or two sets of clashing chords.

**Loop bridge.** Loop 8 bars (or 4) of the old song, drums or instrumental only, at most 4 times and 45 seconds. First quarter: loop as it is. Second: its low cut rises from
20 to 300 Hz. The new song enters on the first line after 1/4, as in the slow blend; its bass comes in at 1/2. Last quarter: the loop fades. If the tempos differ, the loop alone bends to the new one over the first half, past the limit only if you allow it. *Hides* a missing ending, a voice, key clashes if it is drums alone. *Fails* when the loop has a voice, a
crash or a chord change that gives it away.

**Echo out.** Over the last 4 bars the old song's low end drops 6 dB and a half-beat delay rises to 35% wet. At the phrase line the dry sound stops; the echoes (feedback 0.5,
dulled above 4.5 kHz) die over 2 to 4 bars. The new song starts on that line, or 1 bar later if it is quiet. Under More: a reverb tail of 3 to 4 seconds instead, better for
soft songs. *Needs* nothing. *Hides* tempo and key. *Fails* if used often, or if the last beat holds half a word.

**Cut.** 10 ms, on a phrase line of both. *Needs* a strong first beat in the new song and a finished phrase in the old. *Hides* clashes, as nothing overlaps. *Fails* on a
large drop in level or energy, and mid-phrase.

**Long fade.** Equal power, with the new song's low end held back until halfway and swapped over 4 seconds. If keys clash, the old one's mids drop 6 dB in the first third.
Two songs whose beats can meet are matched and fade over bars, like any blend; only the others fade over seconds. *Fails* over two busy melodies.

**Let it finish.** No processing. The new song starts 0 to 2 seconds after the last sound (by ear: 0.5 after a cold stop, 0 as a recorded fade reaches -30 dB). *Hides*
everything. *Fails* only if it is every join: then it is a playlist.

**Part by part.** Slow blend levels, but by stem: old voice out by 1/4 at a line's end, new drums from 1/4, bass swap at the phrase line, new voice after it. Phase 6.

### Both the app and Live

Every recipe uses volume, EQ Eight, Delay, Hybrid Reverb, loops and tempo. Two cautions:

- The preview splits the bass with a filter that shifts nothing in time, by running it forwards and backwards. **Live can't do that.** Use a normal steep low cut in both (EQ
  Eight, two 12 dB stages sliding from 10 to 180 Hz), or the bounce won't match the preview.
- Mid and high moves are bell and shelf gains on a second EQ Eight per song. The strip's `blend_devices` writes only cuts and volume today.

## Choosing a style

Read from the top; the first row that is true wins. Thresholds are the engine's own (`numbers.py`) where it has one.

| If | First | Then offer |
| --- | --- | --- |
| Neither song has a beat | **Long fade**, 40 s: nothing to line up | Let it finish (respects the ending) · Echo out, reverb tail |
| One has no beat | **Long fade**, 20 to 30 s, over by the time the beat is in full | Let it finish · Echo out, if the old one has the beat |
| Both have a beat, but it can't be matched (over the limit, or 3 against 4), and a quiet part of 4 bars or more exists | **Quiet-part change**: two beats never meet | Echo out (quicker) · Let it finish |
| The same, no quiet part | **Echo out**: hides the gap | Let it finish · Loop bridge, if drums alone can be looped and the gap is under 12% (it asks: the loop goes past your limit) |
| The beat grid isn't trusted | **Let it finish**: a bad grid ruins any overlap | Echo out · Slow blend, "check the first beat" |
| Both sing there (over 40% of the bars), and no better place | **Loop bridge** on bars without voice; with stems, Part by part | Filter sweep, 16 bars · Echo out, at a line's end |
| Keys clash (key cost over 0.4) with chords on both sides | **Filter sweep**, 16 bars: less of both chords at once | Loop bridge on drums alone · Echo out |
| Styles are far apart (below) | **Quiet-part change** if there is one, else **Filter sweep** | Echo out · Let it finish |
| Either is played by hand | **Slow blend**, 16 bars: less time to drift apart | Filter sweep, 8 bars · Let it finish |
| Energy jumps by more than 0.25 | **Slow blend**, new song's drums landing at the bass change | Cut (makes the jump the point) · Echo out |
| Anything else | **Slow blend**, ~45 s | Filter sweep (cleaner) · Cut (lively) |

- **Before any row:** try the other stretches kept at each end. A better place beats a cleverer style.
- **Voice not known:** don't assume two voices. Choose as if there were none, say "voices not checked", and offer Filter sweep second. Never loop such bars unasked.
- **Variety:** the same effect (Echo out, Cut, Loop bridge) is not suggested first twice running if the next choice is close. Slow blends may repeat.
- Most arguable: the voice, key and style rows. They rest on teachers and judgment, and test 3 is about them.

### How long, and making room

**Length:** the multiple of 8 bars nearest 45 seconds at the meeting tempo, from 16 to 32. That is 16 bars at 75 to 100 bpm, 24 at 120 to 128, 32 at 174.

If the songs don't have that much to overlap, in this order:

1. **Look further in.** Let the new song's first verse run under the old ending if it has no voice yet, and accept a last chorus if the new song is still instrumental.
2. **Loop the new song's intro**, 4 or 8 bars without voice: listeners don't know yet how long it is meant to be.
3. **Loop the old song's last instrumental bars**, at most 4 times.
4. **Take what there is**, never under 8 bars, and say so: "8 bars: all the room there is", with Let it finish offered.

A loop is used only on bars that are even in level, on a steady grid, and known to have no voice. It always shows on the join ("intro looped twice") with a switch to remove
it. If a song's recording fades out, that fade *is* the old song's exit: don't add a second one on top.

## Do two songs suit each other in style?

Modest on purpose: a hint with three answers, **close**, **different** and **far**. Never a wall and never a percentage.

1. **Sound.** `styles.py` already keeps a style fingerprint per song, mined or not. Compare two songs' and rank the result against random pairs from the same collection, since
   raw closeness means nothing by itself. This is the main signal: similar sound is what the 114-mix study found DJs keep to.
2. **Genre family** from `genre.py`. Same family is a small plus. Different is a small minus; "Other" says nothing.
3. **Drums and energy** at the two ends: drums against none, or a big step, make a difference easier to hear.
4. **CLAP and mood** only from samples mined near the ends used, as a tie-break. Most songs have none there, and CLAP guessed a song's genre right only 42% of the time.

**Far** needs two to agree: the least similar quarter by sound, *and* another family or drums on one side only. **Close** is the most similar third. The fingerprint averages
three windows of the whole song, not its ends, so it can miss a gentle ending on a loud song.

**When it is poor:** say it plainly ("different styles"), prefer another neighbor (a small cost in the order, 0.15 to begin with), offer **Find a bridge**, and pick from the
table's style row. A long blend gives a mismatch more time to be heard, so it isn't the first choice there. That is a guess to test.

## On the page

```
        > Works   Slow blend · 24 bars, 46 s         or  [ Filter sweep ]  [ Cut ]        More v
                  same tempo within 1% · close keys · one voice at a time
```

- **The style is named on the join's line**, with bars and seconds. Its two alternatives sit beside it. One click switches and plays the join; the old choice takes the clicked
  one's place, so going back is one click too.
- **Under More:** Shorter and Longer (8 bars a step), all the styles, where it starts, which bar the bass changes on, loop on or off, echo or reverb. A style that can't work
  is grayed with its reason ("needs a part without drums"), not hidden.
- **Hover** gives the sentence from the styles table. No curves or EQ on screen: finer shaping is done in Live.
- A choice of yours is kept, marked as yours, and never changed by a new suggestion.
- **Long joins take long to hear.** At 45 seconds plus lead-in and glides a preview is about 100 seconds, not 47. Add **skip to the middle**.

## What changes in the plan and the engine

| When this was written | Proposed |
| --- | --- |
| `MOST_BARS` 16; first phase "8 or 16 bars" | ~45 s, up to 32 bars suggested, 64 by hand. Stretches of 24, 48 and 64 bars as well as 4, 8, 16, 32 |
| Clashing keys or voices: 8 bars and a filter handoff (`CLASHING`) | Another place or style first. Teachers do shorten crowded mixes, so 8 stays allowed |
| Equal-power curve; bass swap in 1 bar, exactly in the middle | A shape with a middle, evened loudness; 2 bars, on a phrase line |
| "Fade" is a breath between songs in the plan, but an overlap of 8 to 24 seconds in `preview.py` | Two styles: Long fade and Let it finish |
| Five blends, no alternatives | `styles(a, b)` returns a ranked three with length, place and reason. Old saved blend names still open |
| The timeline plays a song's bars once, in order | It must repeat bars, for loops. The largest new piece; in Live, extra clips on the song's track |
| Eleven joins heard in ten minutes | Nearer twenty |

**Also new:** finding parts without drums; two more bands in the preview; delay and reverb as automation; the style hint. **A side effect:** with a longer overlap and an 8-bar
glide each side, a song is off its own tempo for about 80 seconds, not a minute, which matters more for pairs near the limit.

**Order:** 1. length and shape (small, and answers the complaint). 2. the ranked three, with Long fade and Let it finish. 3. Quiet-part change and the better Echo out. 4.
loops. 5. the style hint. 6. stems.

## Heard so far

Two pairs, four versions each, not told which was which. 16 bars won both times (38 s at 100 bpm, 32 s at 118), 8 bars lost both
times as too fast or abrupt, and 24 and 32 bars were good or a little worse. So the default is about 40 seconds, not the 45
written above: 16 bars up to 120 bpm, 24 up to about 165, then 32. Plain crossfade and slow blend each won once at 16 bars.

## Listening plan

Blind, shuffled, in sittings under 30 minutes, started only when the listener is ready. One question per clip, **too fast / right / too slow**, and one per pair, **works /
works less well / doesn't work**. Clips start 4 bars before anything changes.

1. **Length and shape, first.** 4 pairs that already work and are within 1% in tempo, so the glide can't be what sounds fast: two under 100 bpm, two over 115. Four versions
   each: today's curve at 8, 16 and 32 bars, and the new shape at 16. 16 clips. *Settles:* the default length. If slow and fast pairs agree in seconds, the seconds rule
   stands; if in bars, use bars. If the new shape at 16 beats the old at 16, keep it.
2. **The bass change.** 3 of those pairs at the winning length: over 1, 2 and 4 bars. 9 clips. No clear winner: 2.
3. **Style by kind of pair.** Four kinds: tempos that can't meet, clashing keys, two voices, styles far apart. 2 pairs each, the table's three choices. 24 clips, in two
   sittings. If the first choice isn't best or level in a kind, reorder that row.
4. **Loops.** 3 songs with short endings: a loop of 8 bars played 2 and 4 times, and the short join without it. 9 clips. *Settles:* suggested, or only offered.
5. **The rule itself.** 6 new pairs, the first suggestion against the second. The first should win or tie in at least 4.

If only one test is run, run the first. If joins with a tempo gap still sound rushed after it, suspect the tempo glide and compare 8 bars with 16.

## What to doubt

- Measured lengths come from dance music in clubs and on radio; a mixtape of varied songs is another thing. No source tested listeners on length.
- Many teaching pages repeat each other, and some sell DJ software. Pages were read through a page reader. The drum and bass paper itself didn't open: its shape was read from
  its published code, its verdict from the abstract.
- Everything rests on the beat grid. A 45-second blend shows a grid error for longer than an 8-bar one.
