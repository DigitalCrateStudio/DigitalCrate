# Plan: Mixtape, whole songs in the best order with smooth transitions

*Since December 29, 2026, the place called Mashup here is called Studio in the app.*

Status: in the app. You can add songs, get an order (or choose among several), hear and shape every join, work on the whole mix in a
timeline, and save it as one audio file or as an Ableton Live set. Open: a **Limits** panel, locks, and a few smaller things.
[Where each phase stands](#phases) and [what changed since this was written](#what-changed-since-this-was-written) say it in full;
the guide says how it works now. Where the text below describes a screen or a number that differs from the guide, the guide is right.
All songs, tempos and times in the examples are made up.

## The idea

You pick songs you own. Mixtape says which of them run well into each other and why, puts them in an order, and
plays you every join. You change what you don't like. Then it goes to Ableton Live, or out as one finished file.

It is made at a desk, not performed. Three promises:

1. **You can always hear it.** Every join is one click away, a few bars before to a few bars after.
2. **You can always overrule it.** An order is a suggestion. What you lock stays.
3. **No song is bent without saying so.** Every tempo and key change is shown on the song, and has a limit you set.

**The name: keep Mixtape.** Everyone knows what it is: whole songs, in an order, made at home. "Mix", "Mashup", "Set", "Crate"
and "Check a mix" are taken, and "Set" also means a Live set. On screen it is always "Mixtape", never "tape": the
app already says "tape" for pitch and speed moving together. The runner-up is **Running order**, plainer but only half
the feature. The place where two songs overlap is a **transition**, as in the Mashup's play strip.

## What other tools teach

| Tool | Worth taking | Worth avoiding |
| --- | --- | --- |
| [DJ.Studio](https://www.soundonsound.com/reviews/dj-studio), the closest: a timeline for mixes made at a desk, with a Live export | Orders by tempo and key; [locked pairs stay put, and a song that fits nowhere offers to find a bridge](https://help.dj.studio/en/articles/7878402-harmonize-previously-automix); [tempo changes happen in the transitions](https://help.dj.studio/en/articles/8261956-bpm-controls-tips-and-faqs) | Each press gives another order, and only tempo and key count. Its help states no stretch limit, only that large changes can sound distorted. [Four EQ lanes, effects and stems](https://help.dj.studio/en/articles/8106059-transition-editor) face you at once |
| [Mixed In Key](https://mixedinkey.com/workflows/build-better-dj-playlists/) | Reasons a person can read: key, then tempo, then energy | The order, and testing every join, is left to you |
| [Traktor](https://www.native-instruments.com/ni-tech-manuals/traktor-pro-manual/en/global-concepts) and [rekordbox](https://www.digitaldjtips.com/2018/09/rekordbox-dj-5-4-launched-adds-xdj-rr-support-traffic-light-key-mixing-aid/) | Songs whose key matches the playing one light up in the list | They match against the song playing now, not against a whole sequence |
| [Serato](https://support.serato.com/hc/en-us/articles/115003094007-Using-Pitch-Play) | Key shift as a plain step up or down | Key shift is a paid add-on and a live control |
| [djay](https://help.algoriddim.com/user-manual/djay-pro-mac/mixing-basics/using-automix) Automix | Good transitions with no work; start and end can be moved | Built to keep playing, more than to be shaped and exported |
| Live's Arrangement | Full control, and where the work ends up | [Every song has to be warped first](https://www.soundonsound.com/techniques/djing-ableton-live), and nothing says which song should come next |

The gap: a short list with honest reasons, a hard limit on bending songs, and the join itself as the thing you listen to.
(From help pages and reviews, several read only as search extracts. None of these programs was run for this plan.)

## A worked example

You have 14 songs you'd like in one hour.

1. **Pick.** You open **Mixtape**, press **Add songs**, and tick 14 songs from your whole music folder. Five were
   never mined. That doesn't matter: Mixtape needs only tempo, bars, chords and loudness, and reads them in the background.
   Songs appear at once and fill in as they are read.
2. **First order.** You press **Suggest an order**. Twelve songs line up. Two go to **Not placed**, each with its reason.
   Nothing plays and nothing is lost: one undo brings back the order you had.
3. **Listen down the joins.** You press play on the first join and hear four bars of one song, the transition, and four
   bars of the next. **Next join** walks you down the list, so eleven joins take about ten minutes, not an hour.
4. **Overrule.** Join 4 is dull. You press **Swap** on Song E, hear two alternatives in its place, and keep one.
   You love join 6, so you **lock** it. You want Song A to open, so you **pin** it first.
5. **A gap.** Song A is at 118 and Song D at 128. Meeting halfway asks 4.2% of Song A, over your 4% limit. **Find a
   bridge** offers a song at 123: now no song moves more than 2.1%.
6. **Shape one transition.** You open join 9, make it 32 bars, start it 8 bars later so it misses the last chorus, and switch
   it from a crossfade to a filter handoff.
7. **Send it out.** **Open in Live** writes a set with every song on its own track, the tempo line and the fades drawn as
   automation. Or **Save as audio** writes one file and a tracklist with times.

## The screen

Mixtape is a place in the top bar beside Mashup. It holds one page with one list.

**On screen first:** the name, the total length, the songs in order, a line between each two saying how they join, and
a play button on every join. **Tucked away:** the editor for a join, limits, why a song scored as it did, swaps, exports.

```
 Library   Sketches   Mashup   Mixtape                          Import   Check a mix   Settings
 ----------------------------------------------------------------------------------------------
 Late drive v          59 min · 13 songs            Undo  Redo    Limits    Save    Send out v
 [ Add songs ]  [ Suggest an order ]                                     > Listen to the joins

 Tempo  118 ____/ 123 ____/ 128 _______________\ 124 ____ ...

 ::  1  Song A          5:10    118         Am             pinned first
        > Easy    16 bars · crossfade, bass swap · meet at 120.5, 2.1% each
 ::  2  Song C          4:32    123         Am, ends in C
        > Easy    16 bars · crossfade, bass swap · meet at 125.5, 2.0% each
 ::  3  Song D          6:05    128         G              locked to 4
        > Works   both sing at bar 9 · 8 bars · filter handoff
 ::  4  Song F          3:58    127  (+1)   F# -> G

 Not placed (2)
     Song K   92    nearest song is 28% faster           [ Join it without the beat ]  [ Leave out ]
     Song M   --    no steady beat found                 [ Join it without the beat ]  [ Set the tempo ]
```

- **A song's row:** its handle to drag, name, length, tempo and key. A tempo or key it is moved to shows beside its own
  (`F# -> G`, `+1`). A song that changes key says so, because the join cares about how it ends, not its average.
  A key that isn't clear reads "key unclear", never a guess. Pin, swap and remove come up under the pointer.
- **A join's line:** play, one word, then what happens. The words are **Easy**, **Works**, **Rough** and **Off the
  beat** (joined without matching tempo). No scores and no percentages of "match". The first reason shown is the biggest one.
  Clicking the line unfolds the full reasons and the transition editor in place, one open at a time as in the Mashup.
- **Drag a song** and the two or three joins it touches are worked out again. While you drag, each gap shows how the song
  would sit there. Dropping it never reorders anything else.
- **Keys:** Up and Down walk the joins, Space plays or stops the current one, Command-Z undoes.

### Choosing songs

**Add songs** opens a panel with your whole music folder by artist, album and song, with search. It shows every
cataloged song, not only mined ones, so it needs its own list: the Library's Songs view shows only mined songs.

- Tick songs, albums or a whole folder. **Choose files** takes songs from outside the music folder and leaves them where
  they are. Songs mined earlier are ready at once.
- With a song selected in the Mixtape, the panel can show **Fits after this**: the same list, best next songs
  first, each with its reason. Only songs already read can be ranked, and the panel says how many are not.
- **Read more songs** reads a folder overnight, with the app's existing job list and pause.

### Seeing which go together

Before there is an order, the songs simply sit in the list as added. **Suggest an order** is the main answer to "what goes with
what". Behind it, selecting any song marks every other one Easy, Works or Rough after it, in place. Songs that all
fit each other are called a **group** and can be listed as such ("these 6 run together; these 3 are another tempo").

### Taking control

- **Pin** a song to first, last or its place. **Lock** a join to keep both songs, their order and the transition.
  Suggest an order works around both. If locks make a worse order than was possible, it says which lock cost the most.
- **Swap** lists songs that fit between the same two neighbors: first from Not placed, then from songs already read. Each
  plays in place before you keep it.
- **Find a bridge** appears on a Rough join and lists songs that make two easy joins out of one. No good one: it says so.
- **Fix the facts.** On any song: half or double tempo, move the first beat, set the key. Your correction wins over the
  analysis everywhere in Mixtape and is remembered for the song. It does not change the Library's tempo or key.

### The transition editor

It unfolds under the join. The two songs' waveforms are stacked with their bars lined up and the overlap shaded.

```
        > Works   both sing at bar 9 · 8 bars · filter handoff                                close
        Song D  ▂▅▇▇▇▇▅▅|▇▇▇▇▆▅▃▁|                       chorus ends ^
        Song F          |▁▂▃▃▅▅▇▇|▇▇▇▅▅▇▇                ^ intro, 16 bars
        [> Play]  [ ] Loop       Starts  < bar 97 >     Lasts  8 v     Blend  Filter handoff v
        Why  same tempo within 1% · keys a perfect match after +1 · two voices for 2 bars
        More  v   (bass swap, level, meeting tempo, keep the pitch or let it move)      Suggest again
```

Three choices are always there: **where it starts** (drag the shaded part; it snaps to 4 bars, Option for one), **how long**
(4, 8, 16 or 32 bars), and **how it blends**. Song F can also be slid on its own to choose where it comes in.

| Blend | What you hear | Needs matching beats |
| --- | --- | --- |
| **Crossfade** (the default) | One down as the other comes up. **Bass swap** is on: the low end changes hands over one bar in the middle, so two basslines never pile up | Yes |
| **Filter handoff** | The play strip's: the old song thins out from the bottom as the new one opens from the bottom | Yes |
| **Echo out** | The old song stops on a beat and its echoes ring over the new one | No |
| **Cut** | One stops, the other starts on the downbeat | No |
| **Fade** | The old one ends, a breath, the new one begins | No |

The blend changes while it plays, with no wait. Moving the start or length plays from the new place at once if that
audio is ready, else after about a second. **Suggest again** restores the recommendation.

### Hearing it at once

A preview is four bars before, the transition, four bars after: about 47 seconds for 16 bars at 123. The server prepares
the two songs' stretches of audio separately, and the page blends them, as the play strip does. That is why changing the blend is
instant, and why nothing needs the whole songs in the browser. The joins on screen are prepared ahead, the next
one first. In a quick test on made-up audio, stretching a minute took about half a second on this kind of Mac;
reading the file comes on top.

## Tempo and key: how far a song may be moved

**Songs keep their own tempo.** Only around a transition do both move, to a tempo between the two (**meet in the middle**),
and then each goes back. So the change is split in half, and lasts for a minute rather than a whole song. The glide
takes 8 bars before and after the overlap to begin with. The other choice, one steady tempo for the whole Mixtape,
is in Limits.

**Pitch is held while the tempo bends.** Letting pitch follow, like tape, has the cleanest sound, but it detunes:

| Speed change | Pitch moves, if it follows |
| --- | --- |
| 1% | 17 cents (barely noticed alone) |
| 2% | 34 cents |
| 3% | 51 cents, half a semitone |
| 4% | 68 cents |
| 5.9% | one whole semitone |

Meeting in the middle doubles the problem, since one song goes sharp while the other goes flat. So: under half a percent the
pitch follows; above it, the pitch is held with Signalsmith Stretch, which with tape-style Re-Pitch won the
app's blind tests ([`stretch.py`](../../digitalcrate/stretch.py)). Tape is offered on purpose in one case: when a song needs to be
both a semitone higher and about 6% faster, one move does both with no processing.

**Key.** The keys compared are those heard at the end of one song and the start of the next, from the chords played there
([`keycheck.py`](../../digitalcrate/keycheck.py)), since keys on file are often wrong. A key shift applies to the whole song,
because a shift partway through is heard as a mistake. It is suggested only when it turns a Rough join into a better one
at **both** of the song's ends, and it always shows as `+1` on the song. If no pitched parts overlap (a drum intro), key
hardly counts.

**Limits**, one small panel:

- **Tempo:** at most 4% for any song (1 to 8). Half and double time count as the same tempo: 85 runs into 170.
- **Key:** at most 1 semitone (0 to 3; 0 means never shift).
- **Per song:** "leave this one as it is". Its neighbors do all the moving.

**The tool tries, in this order:** another order, another place in the song to join, a bridge, a key shift within
the limit, a tempo change within the limit. It prefers the smallest change that works and never crosses a limit by itself.

**A song that cannot fit is never hidden, dropped or quietly bent.** It goes to **Not placed** with the one fact that keeps it out
and what would let it in: "needs 5.1%, your limit is 4%", with **Allow it for this song**, **Find a bridge**, **Join it
without the beat** (echo out, cut or fade, which work at any tempo) or **Leave out**. If you drag it into the list
yourself it stays there, marked Rough or Off the beat, because the order is yours.

## What comes out

One plan of the whole thing, the **timeline** (which bar of which song sounds when, at what tempo), is worked out in one
place on the server. Previews, the Live set, the audio file and the tracklist all read it, so they cannot disagree.

| Output | What you get | Already there | New |
| --- | --- | --- | --- |
| **Live set** | A track per song, one clip each, warped to its bars. Tempo automation on the Main track. A **Blend** Utility and **Blend filter** EQ Eight per track, automated. A locator per song and per transition | `als.py`: the set, tracks, devices, locators, `blend_devices`, `_automate`. `strip.py`: the curves | Clips that don't loop, with several warp markers, transposition and other warp modes. Tempo automation: today one fixed tempo is written. Echo amount as automation |
| **Audio file** | One WAV or FLAC, songs evened out in loudness | `stretch.py`, `ssmap.py` (a stretch that follows a changing tempo), `mixfx.py` filters and delay, `master.py` loudness and peak | A renderer that works through the mix in pieces: an hour in memory is over 1 GB. Filters that sweep |
| **Tracklist** | `00:00 Artist - Title`, as text to copy, and a cue sheet | The song's tags | Times from the timeline. A song's time is the middle of its transition in |

- **One track per song**, not two alternating decks: a song's automation then moves with it when you rearrange in Live.
- **Files:** the set's folder holds FLAC copies decoded by the app, about 30 MB for a five-minute song. Linking
  your own MP3s would save space, but two decoders can start an MP3 a few hundredths of a second apart, and every beat
  would be off by that much.
- **Warp mode** differs by song: Re-Pitch where pitch follows, Complex Pro where it is held. Live's Re-Pitch has
  [no transposition](https://www.ableton.com/en/live-manual/12/audio-clips-tempo-and-warping), so a key-shifted song is always Complex Pro.
- **Loudness:** songs are turned down to match, never up into a limiter. They are mastered already, so the Mashup's
  mastering chain is not used. If an overlap peaks above -1 dBTP, the whole file is turned down. **Check a mix** can then measure it.

## What is saved

In the library's database, a table `mixtapes` (name, state, updated_at), like saved mashups, including their check that the same one
wasn't changed in another window. An unsaved draft survives a refresh.

```
{ v: 1,
  limits: { tempo: 4, key: 1, mode: "meet" | "steady", bpm: null },
  songs: [ { id, track, file: { path, size, secs, print }, artist, title,
             pin: null | "first" | "last" | "here", keep: false, semis: 0, limit: null } ],
  joins: [ { a, b, lock: false, by: "suggested" | "you",
             out: 97, into: 1, bars: 16, blend: "xfade", bass: true, bpm: null, pitch: "auto" } ],
  aside: [ { id, why } ] }                          Not placed
```

- `out` and `into` are bars of each song, not seconds or places on the timeline, so nothing slides when the order or a tempo changes.
  Everything else (times, words, reasons, stretch) is worked out again and never saved.
- A join belongs to its two songs. Move a song away and back and the transition you shaped returns: joins you changed
  by hand are kept even when their songs are apart. Untouched ones are thrown away.
- Your corrections to a song (tempo, first beat, key) are kept once per song in `mixtape_songs`, for every Mixtape.
- **Undo** covers every change, one step per gesture, by whole states as the sketch does. Suggest an order is one step.
- **When a file moves:** each song keeps its path, size, length and a fingerprint of ten seconds of its decoded sound, which survives
  new tags. If the path is gone, the app looks among cataloged files for the same fingerprint and relinks, saying so. If
  it can't, the row reads "file missing" with **Find it**. Its place, joins and settings stay. Playing skips it, and an
  export names it and stops rather than leave a silent hole. A changed file is read again, and its joins are marked to check.

## What the engine must provide

Names are suggestions; what matters is what goes in and out.

| Call | Gives back |
| --- | --- |
| `features(ids)` (exists) | Bar lines, beats in a bar, the tempo of the whole song and at each end, how much it wanders, the key at each end with how sure it is, loudness, energy, the best stretches to enter and leave by, where voices are or "not known". Songs it can't use, with the reason |
| **Not there yet** | Tuning in cents (old records can sit a quarter tone off). Your corrections as an input. The key and voices at a stretch **you** choose, not only at the ones it suggests |
| `score(a, b, limits, fixes)` | Easy / Works / Rough, and each reason separately with its size and a plain sentence. Where to join, how long, which blend |
| `order(songs, pins, locks, limits)` | The order, what is left out and why. **The same input gives the same order** |
| `shifts(order, limits)` | Per song and per join: tempo, semitones, pitch held or not, and the size of each change |
| `bridges(a, b, pool)` and `swaps(a, c, pool)` | Ranked songs, each with both joins scored |
| `groups(songs)` | Which songs run together |
| `timeline(state)` | Every song's start, end and tempo line, in beats and in seconds |

- **Not in 4/4, or no beat at all:** a waltz joins only a waltz on the beat; everything else is joined off the beat.
- **Unsure is an answer.** A weak key or grid comes back as unsure and counts for little, not as a confident wrong value.
- **Limits are walls**, checked in the engine, not only on the page.
- **Works without stems.** Voices and sections are better known for songs prepared for Mashup; others say "not known".
- **Fast once read:** scoring and ordering 40 songs should take under a second, or dragging will feel slow.
- **Tempo glides:** the seconds taken by a glide must use the same curve Live uses, or a song's later bars land late.

## Phases

Each ships alone and is judged by ear before the next. For every listening check, keep the notes as "works", "works
less well" and "doesn't work", and tune against those, not against the score.

**1. An order, and every join by ear. Done.** Add songs, Suggest an order, drag to rearrange, the word and reasons per join, play
any join, undo, save, copy the running order as text. Songs that fit nowhere are under **Not placed**, with the reason.

**2. Limits and fixes. Partly done.**

| Done | Open |
| --- | --- |
| Not placed. Correcting beat 1 and the key of a song. How far a song may be moved in tempo and key, asked under **Weave** for the whole Mixtape. Two songs kept apart. An order keeps the transitions you shaped while their songs stay neighbors. **Swap** and **Find a bridge** (`mixtape-offers.js`). A song pinned first, last or where it is, or counted at half or double its tempo | **Locks** for two songs that stay together: the engine keeps to them (`suggest`: `locks`), the page can't set them. A **Limits** panel, with one tempo for the whole Mixtape and a limit per song |

**3. The transition editor. Done.** Start, length and slide are dragged in the picture; nine styles for whole songs and six made of their
parts; the **Timeline** shows the whole mix and changes it.

**4. The Live set. Done** (`mixtape/liveset.py`, `/api/mixtape/set`): a track per song with its clips tied to the corrected beats, the tempo,
levels, fades, the bass change, filter, EQ blend, echo, bars that go round, takes, what you moved by hand (all from the join's controls, `desk.py`),
and locators. A song with a join made of parts is a group: the song where it plays whole, and a track for each of its parts around the join.

Five test sets were bounced from Live and compared with the app, a bar at a time:

| | Measured |
| --- | --- |
| Joins of whole songs | Levels within 0.7 dB, the two songs within 3 ms of each other |
| A join made of parts | -0.2 to +1.2 dB. The parts' gain was then lowered by 0.5 dB, which by calculation makes it -0.7 to +1.0 dB; that wasn't bounced again |
| Where a song goes over to its parts | No click and no hole. By calculation 0.1 dB of step overall, up to 0.7 dB in a band |
| Echoes | Live's own filter in Delay takes the lows off every repeat, so it is off and an EQ Eight in the echo's rack does its work |

What stays different in Live:

- **Lows.** Complex and Complex Pro make kicks 1 to 3 dB louder under 180 Hz. The 0.5 dB makes up for it on average only, and comes from three songs.
- **Rising tempo.** Live runs late by about 1.2 ms for each BPM the tempo has risen, 19 ms at most in the bounces (after eight minutes with many rises). All songs are late alike, so
  they stay together.
- **Joins stretched by more than 4%** sound a little different. They are on a muted track as well, **As heard**, as the app has them.

**5. The audio file. Done**, as a 24-bit WAV, and **Play all** plays the whole Mixtape from any place. Open: the tracklist with times
and the cue sheet. The times are there (`timeline.tracklist`); **Copy as text** doesn't use them yet.

**6. Later, if wanted.** Transitions by stem are done, and went further: see Weave below. Open: a shape for the order (the engine takes
one, `suggest`: `shape`), and learning from the joins you keep and change. Two more ideas:

- **Does the moment suit?** The word for a join comes mostly from tempo, keys, voices and holes in the middle. A join can be Easy and still sound thin
  because the incoming song is sparse at that place, or because the two moments have little to do with each other. The app could weigh how full the
  incoming song is there and how alike the two moments are, and offer a later or an earlier place. To be tried blind before it changes any word.
- **Parts already stretched, as a choice for the Live set.** The app would write a join's parts at the tempo they play at, so that Live doesn't stretch
  them: closer to what the app plays, lows included, but the tempo can't be changed in Live afterwards without stretching them again.

### What changed since this was written

- **The audio file came first**, not the Live set.
- **Weave** wasn't planned. For songs whose stems are kept, it makes every join out of their parts and places them close on one another, so
  there is nearly always something of the next song on its way in. One voice and one bass at a time.
- **Several orders** to choose from, each with a **Fit** from 0 to 100 and how many joins are easy, work or are rough. The plan had said no
  scores: one number for a whole order turned out to be needed to choose between orders. A single join still has only its word.
- **The Timeline** is a view beside the list of transitions, for playing from anywhere, repeating a stretch and changing joins in place.
- **Longer joins.** 8 bars were too short in a blind listening check; about 40 seconds is the default ([transitions](mixtape-transitions.md)).
- **Fix** changes one thing about a join from what you say is wrong with it.
- **Beat 1** is checked by a second listener, and songs it isn't sure of ask for a moment of listening.
- **Tempo:** 4% is still the limit to start with. Weave starts at 7% and goes to 15%, since you choose it there on purpose.
- **Not built, and not missed so far:** Choose files from outside the music folder, Fits after this, groups in the list, and finding a moved file
  by its sound.

### Tried and dropped

- **Finding each song's phrase lines**, section by section, and joining on them: a blind listening check preferred the joins without it. The detector was
  only fair, and it moved most joins. The simple rule stayed: phrases of 8 bars, counted through the whole song from the bar where the most changes.
- **A cost for two styles far apart:** built, and off (`numbers.STYLE`), because it didn't agree with what was heard.
- **EQ moves in the slow blend**, besides the bass change: they only made both songs thinner.

## Implementation notes

- **Page:** `static/mixtape.js`, `mixtape-view.js`, `mixtape-timeline.js`, `mixtape-orders.js`, `mixtape-sound.js` and `mixtape.css`, not more of `studio.js`. `shell.js` gets one button and one entry in `placeOf`
  and `goTo`. The page must leave no audio running when you change place, and share the one audio context.
- **Reuse from the page:** the play strip's ideas (`BLEND.PB`: two sides, fetch ahead, drop late answers) and `BL.blendAt`
  for its curves. `PB` itself loops short parts tied to Mashup slots, so write a small two-buffer player instead of
  stretching it. The snapshot chips' drag and the sketch's undo are patterns to copy.
- **Server:** `/api/mixtape/songs`, `features`, `plan`, `preview`, `save`, `list`, `open`, `live`, `render`. Previews go in a capped cache
  (`cachecap.py`). Reading and rendering run as jobs under `memguard.py`, and yield to a preview.
- **Joining processed to unprocessed audio** (where a glide ends) can click or comb. Test it in phase 3; if it is heard, process
  the whole song.
- **Live XML:** save one set by hand in Live with a Re-Pitch clip, a transposed clip, several warp markers and a tempo ramp, and copy
  what it writes. Don't guess values.
- **Tests:** the timeline against sums done by hand; a synthetic click-track mix rendered with every beat within 5 ms; page and server
  blend curves equal; saved states of every version opening; a moved, a retagged and a missing file.

## Risks

- **The beat grid decides everything.** A first beat off by one ruins a join that scores as Easy. Hence listening first, quick
  correction, and "unsure" as an answer. Songs played without a click drift; warping them hard to a grid can sound worse than leaving them alone.
- **Good on paper, wrong by ear.** Key and tempo miss mood, density and era. Reasons stay visible, and phase 1 tests the scores before
  anything is built on them.
- **Two voices at once** is a common way for a transition to fail and can't be known reliably without separating the song.
- **Reading is slow for a big folder.** Read what is picked first; the rest is optional and overnight.
- **It could grow into a DAW.** The line: anything beyond start, length, blend, tempo and key is done in Live.

**Open, to be settled by testing:** how often the grid is right on songs never mined; how long reading a song takes; whether
Complex Pro is good enough at 2 to 4%; how much energy should count in the order.

## Decisions made

1. **Tempo:** both ways are offered. **Meet in the middle** is the default, **one tempo** is a switch in Limits. The default
   passed by ear: with two songs 4% apart, glides of 4 and 8 bars and one steady tempo all sounded natural. 8 bars is the
   default. Wider gaps have not been heard yet.
2. **Limits to start with:** 4% and 1 semitone; 7% under Weave.
3. **First output:** the audio file, as it turned out. The Live set came after it.
4. **Name:** Mixtape.

Taken as recommended unless changed: a song that doesn't fit goes to Not placed with the reason, and reference-only songs may be
used, with the mark shown.
