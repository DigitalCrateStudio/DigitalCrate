# DigitalCrate guide

Everything the [README](../README.md) skips. **How it works**, where the app shows it, explains a feature in place too.

The earlier layout of the library is still there for now: add `?shell=1` to the address to open it, `?shell=2` to come
back. The browser remembers which.

## Contents

- [First session](#first-session) · [Importing](#importing)
- [Browse](#browse) · [Sketchpad](#sketchpad) · [Drum lane](#drum-lane) · [Chords](#chords) · [Chop](#chop) ·
  [Drum Racks from songs](#drum-racks-from-songs) · [Drum check](#drum-check)
- [Mixtape](#mixtape): whole songs in the best order, one running into the next
- [Studio](#studio): [getting started](#getting-started) · [set the beat](#set-the-beat) · [tracks and parts](#tracks-and-parts) ·
  [mixing and effects](#mixing-and-effects) · [Spatial FX](#spatial-fx) · [the dice and fits](#the-dice-and-fits) ·
  [one-shots and pads](#one-shots-and-pads) · [drum rack tracks](#drum-rack-tracks) · [Step Slicer tracks](#step-slicer-tracks) ·
  [Vocal Chopper tracks](#vocal-chopper-tracks) · [Sample Chops tracks](#sample-chops-tracks) · [Variations](#variations) · [Explore](#explore) ·
  [shaping and splicing](#shaping-and-splicing) · [snapshots and the play strip](#snapshots-and-the-play-strip) ·
  [keep the last bars](#keep-the-last-bars) ·
  [layers](#layers) · [export to Ableton](#export-to-ableton) · [how Studio works](#how-studio-works)
- [Search](#search) · [Editing](#editing) · [Taste](#taste) · [Scout](#scout) · [Organizing](#organizing) ·
  [Mining](#mining-and-sources) · [Export](#export) · [Check a mix](#check-a-mix) · [Keyboard and MIDI](#keyboard-and-midi)
- [How it works](#how-it-works) · [Command line](#command-line) · [Library on disk](#the-library-on-disk) ·
  [Configuration](#configuration)

## First session

1. **Setup.** The first time you open the app, it asks for your music folder (only read, never changed) and where the
   library goes. Choose a first batch of 10, 25 or 60 songs (about 40 minutes to 4 hours). It listens to a few
   hundred songs, mines the most promising, and opens the library. The first run also downloads its listening models
   (about 5 GB, half of it once the library is open).
2. **Listen.** In **Library**, pick a category and click a row: it plays, and opens. ↓ / ↑ (J / K) move and preview.
   **F** keeps a sample, **X** hides it. Each one teaches the [taste model](#taste); sort by **For you** once you have
   a few.
3. **Find partners.** An open sample lists what **Goes well with** it. Click one to hear the two together. **Details**,
   **Why this** explains the pick.
4. **Sketch.** **Add to sketch** (A) puts it in the [Sketchpad](#sketchpad), in the tray at the foot of the window;
   **Sketches** has ready-made kits. **Open in Live** writes the sketch for Ableton, or drag a single row into Live by
   its grip.
5. **Studio.** Every song you import is ready for it: open **Studio** and see [getting started](#getting-started).
6. **More music.** **Import** takes a link, a file or a folder, mines more of your music folder, and has [Scout](#scout), which
   finds new sources on YouTube. One import makes [all that any tool needs](#importing).

## Importing

However a song comes in (a link, a file, a folder, your music folder, or Scout's **Add source**), one import prepares it for
every tool, unless you choose **Samples only** (below). Then there is nothing to prepare later:

- **Samples**, tagged, with the words of the vocals, and **drum hits and loops** for Drum Racks.
- **Stems** at full length, with hats and cymbals by themselves, and the song's bars, chords, groove, tuning and sections:
  Studio, the samplers and the Mixtape's joins use these. A song without a steady 4/4 has nothing to line up, so it gives
  samples only.
- **For the Mixtape**, the tempo and key it starts and ends with, and its waveform.
- **For the Vocal Chopper**, the vocals' pitch, and the vocals cleaned of backing voices and echo. The cleaning is the
  slowest step. It runs last, when everything else can already be used.

**Samples only** cuts the samples and nothing else: no words, drum hits or stems. It is quicker and much smaller. **What to make
of each song** stands wherever an import starts, with what either choice costs, and is remembered (`ingest --samples-only`).
Songs added this way can be brought up to date later.

You can stop or pause it at any time: it goes on where it was. Adding a song again makes only what it lacks. A step that
fails doesn't cost the song the others, and is tried again the next time.

**Songs you imported before** may lack some of this. **Import**, *Library analysis*, **Bring the songs you imported before up to
date** makes what is missing, using the stems they have. For a large library that is days of work, so you choose 10, 50 or all
of them, and see the time and the disk space first. Songs you keep samples of come first (`digitalcrate ready --limit 10`;
`ready --list` says what is missing and what it costs).

## Browse

- **The top bar** has the places: **Library**, **Sketches**, **Studio** and **Mixtape**, and at the right **Import**, **Check a mix**
  and **Settings**. Each opens inside the same window; what plays goes on playing.
- **What sounds** is named in the top bar while it sounds, wherever you are, with **Stop** beside it: a mix, a mixtape, a sketch or a
  sample. Stop stops all of it.
- **The bar over the list** has **Filters**, the categories (with counts), **Kept**, the search, **Sort** and **View**.
  - **Filters** opens at the left, a line for each with its value: key, tempo, genre, kind, mood, when it was added,
    words, quality. A filter that is set also shows as a chip over the list, which takes it off. ⌘-click a category to
    show several.
  - **View** is how the library is laid out: **List**, **Songs** (artist, album, song), **Crate** (today's picks for
    you) and **Map** (every sample by sound).
  - **Sort** has every order, each with what it means; **Group** is under it. The names of the columns (Key, BPM,
    Length) sort too.
- **A row** shows its waveform, what it is and where it came from. Its marks come up under the pointer: keep, hide, add
  to the sketch. A click plays it and opens it, and a second click stops it.
- **An open sample** takes the wide side, with the list beside it. Each thing opens where you press it:
  - **Under its waveform** are its tools: Edit, Chop, Chords, MIDI, Playable. A tool opens right below them, and a
    second press puts it away. Under those is the one next step (**Add to sketch**, then **Add both to sketch** once
    you hear it with another); on drums, Build a kit around this and Slice into pads are beside it.
  - **Send**, at its top right, drops a menu: to Ableton (and the folder it exports into), to Finder, a drag window, to
    Studio, into a collection.
  - **Details**, under its facts, opens in place: key, tempo, what it sounds like, its category (change it here), its
    source (*this track*, the album, the artist), **Why this**, **Hide** and **Delete**.
- **Goes well with** lists partners scored on key (Camelot wheel and the notes actually played), tempo, role and sound.
  A click plays the pair together, **Alone** plays the partner by itself, and **Without the partner** goes back to the
  open sample. **Save the pair** keeps it as a sketch. *Same song* and *Takes* are beside it.
- **Keep** (the star) links a sample into `Favorites/`; **Hide** means *not for me*: it disappears and teaches the taste
  model.
- **Delete** removes a sample; under *Same song* you can delete everything cut from a song (kept samples and edits
  stay). Deleted files go to a trash folder until `digitalcrate trash --empty`.
- **Recent actions** (in **Settings**) lists every keep, hide, category move, collection change and delete, each with
  undo.
- **Hold** on a pad, drone or held chord plays it and holds it on its seamless loop until you stop it.
- **Takes:** a sample that comes round again in its song (the same drum hit, the same sung words, the same chord)
  is grouped with its other takes. Click *3 takes* on a row to hear them back to back; the open sample lists them with
  **Play all**, and **T** steps to the next take.
- **Pads** are sounds that hold one or two chords and keep still, so they loop and can be played. Sustained samples
  that move through more chords live in **Strings & Orchestral** (orchestral passages) or **Chords & Keys** (synth
  progressions); one-shots that die away (a struck key, a pluck) are in Chords & Keys. Details shows a sample's own
  chords (*Fm → D♭*).
- **Playable** (pads, strings, chords) makes an instrument for Live in `Playable pads/`: a Simpler preset tuned to
  the sample's chord, so each key plays it from that note and holds it on its loop, plus its chords as a MIDI clip to
  start from. **MIDI** transcribes its actual notes.
- **Sections:** with song sections found, a filter picks samples from the intro, verse, chorus, a break or the
  outro (*intro · break · outro* are where songs are most exposed), and Details says where a sample comes from.
- **Drag into Live** by the grip, the column of dots at the left edge of a row (and at the end of the open sample's
  waveform): press it and pull.
  - A web page can't hand Live a file itself. So as the pointer comes onto a row, a small helper lays a native copy
    of the grip exactly over it (it lights up in the accent color). Pressing it starts a real file drag, the same as
    dragging from Finder, and Live shows where the sample will land.
  - ⌥-drag a row for the page's own drag (Finder and the desktop take it, Live doesn't). **Send**, **Show in Finder**
    shows the file.
  - **Send**, **Drag window** opens a small window that holds the selected sample as a real file, to drag from if the
    grip ever doesn't take. It follows the sample you select until you close it.
  - The helper is built on first use and needs Xcode's command-line tools. The server log has a line for each drag
    (`drag window: dropped on Live, taken`).

## Sketchpad

Up to 8 lanes, in the project's key and tempo. It opens in place, up from the tray at the foot of the window: click
**Sketch**. Add samples with the plus on a row, or open a kit from **Sketches**.

- **The tray** has the project's **Key** and **Tempo** (drag the number, or click to type; **Tap** beside it while the
  sketch is open), **In key** (previews follow them), **Link** (Live's tempo, start and stop) and **Open in Live**.
- **Timing:** amber lines are the project's bars and beats; white ticks are the clip's attacks. Rhythmic clips can
  **Match tempo**; **Re-align** puts a selection's first attack on the beat; ⌥-drag slides a lane.
- **Per lane:** trim, on/off, **Level** (relative: all start at 0 dB) and **Solo**, and under **More** repeat every N
  bars, where it starts, hold, its own key, nudge and fades.
- **Hold** (in a lane's More) sustains the lane for the whole repeat length, so a 3-second pad becomes a 4-bar bed.
  It goes round the sample's seamless loop when the library found one inside the part you use, else round a
  crossfaded loop of that part: the attack plays once and the body after it loops.
- **Arrange:** type sections (`AABA`) and their length, then pick the letters each lane plays in.
- **Undo, Redo** (⌘Z / ⌘⇧Z). **Save** has a dot with unsaved changes (⌘S). The sketch survives a refresh.
- **Size:** it sits below the list and takes about a third of the window at most, its lanes scrolling inside. Drag its
  top edge to change that (or focus the edge and press ↑ / ↓); double-click the edge to reset. The height is
  remembered.
- **Closed**, it keeps playing: the tray shows **Stop** and the bar and beat. Samples you play are heard over it.
- **Out:** the length, then **Bounce** (the mix as one new sample), **Stems** (one WAV per lane, aligned from bar 1) or
  **Export to Ableton** (copies in the sketch's key and tempo, and a Drum Rack). **Open in Live** writes a Live set:
  one track per lane, clips where it plays.
- **Kits** (in **Sketches**) are dealt for you: a vocal the taste model likes, plus parts from other songs that fit it.
  **New kits** deals again.

## Drum lane

Drum one-shots you add become pads in a step sequencer (16 steps a bar, 1 or 2 bars).

- **Steps:** click for on → soft → off; scroll for exact velocity; ⌥-click for a flam.
- **Feel:** swing, humanize, and choke groups (closed hat cuts off open hat).
- **Takes** (round robin): a pad alternates between other hits of the same drum from the same song, so repeated
  hits sound played rather than copied. The rack export puts each take on its own pad and the MIDI follows the
  same order.
  - By default the takes play **in turn** (main, 2, 3, main…). **Shuffled** plays every take once in a random order,
    then a new order, never the same take twice running; **Shuffle again** gives a different one. Both play the same way every
    time, so bounces and exports match what you heard.
  - **⇧-click a step** to pin it to one take (the step shows its number); ⇧-click again to move on, back to auto.
  - The line under the pad plays each take, and **Make main** makes one the main hit. **Takes** shows or hides
    the line; **Off** goes back to one take.
- **Starter pattern** writes a pattern from the pad types.
- **Complete the kit** suggests hits for the kinds you're missing that sound recorded alike (it compares the
  recording's character, not the drum type; AUC 0.83 at picking a song's own drums). more of a kind, skip one, or
  **More like it** to steer toward one hit. **Build a kit around this** (under any drum hit's waveform) starts one.
- **Pads start on the hit** (most mined hits open with 20–40 ms of lead-in). Click a pad's name to trim, tune, shorten
  its decay, or open the full editor. Each pad has a volume fader; every change is heard immediately.
- **Slice into pads** (under a drum loop's waveform) cuts a drum loop at its hits, each on its step, ready to re-sequence.
- **MIDI and rack** writes a Drum Rack of the pads and a MIDI clip of the pattern for Live: each pad at its level
  here, each step's strength as the velocity that plays it at that level in Live's Drum Sampler. A rack holds 92
  pads, takes included; past that the rest are left out and the message says so.

<a id="mashup"></a>

## Studio

In **Studio**, build a mix from the drums, tops, bass, vocals and "other" (keys, guitars, pads) of different songs, in one
tempo and key: a mashup, or a whole track. Until December 2026 this place was called Mashup. See its [plan](plans/stems.md).

### Getting started

- **Songs you [import](#importing) are ready for Studio.** For songs mined before that, `digitalcrate stems` separates the sources
  of your favorites plus some random mined songs (a few minutes a song, about 65 MB each) and keeps their stems. Reference-only artists are never used. Hip-hop gives
  vocals only.
  - `digitalcrate stems --new-artists --random 100` takes songs by artists Studio has nothing from yet, one song an
    artist.
  - `digitalcrate stems "/path/to/album" "/path/to/another"` takes every mined song under those folders, as after an
    ingest.
  - Open **songs prepared for Studio** to put a song's stem straight into a track.
- Songs with no steady 4/4 are left out: there is nothing to line up. If such a song does have a beat, you can [set it yourself](#set-the-beat). From the command line, `digitalcrate process … --mashup`
  keeps the stems of the songs it mines, and `process … --everything` makes all an import makes.
- **Keys within a song:** a long piece can pass through several keys. Each prepared song has a chord for every bar
  and a key for each stretch, and a part is shifted by the key of its own bars (the track shows it). Songs prepared
  earlier get this from `digitalcrate stems --chords-only` (about a second a song).
- **Tops** holds the hi-hat, ride and crash. Pick them with the Tops button in the song list. Drums plays the
  rest of the kit once a song has Tops. **digitalcrate stems** makes Tops for earlier songs first, adding about
  15 to 20 MB per song. Use `digitalcrate stems --tops-only` to prepare just those songs. Until then, Drums plays
  the whole kit. Old Drums parts get their Tops on a track directly below as soon as the song has them.
- **The bar** is one row: **Layers**; then what the parts are fitted to, play (the round button), **Tempo**, **Key** and
  **Groove**; then dealing and judging, **All** (with the die), **♥ Favorites**, the two thumbs and, only when it is likely, a short *May clash*;
  then the mix's **name**, a menu; and **⇩ Ableton…**. The mix's own effects are the **Mix bus** row at the foot of
  the tracks (see Mixing and effects), and **Whole song / Loops** sit on the line above the first track.
- **The name menu** (click the mix's name; a ● on it while there are unsaved changes) holds what is done to the mix as
  a whole: **Save** (⌘S), **Rename…**, **Open…** (⌘O), **New**, **Revert to saved**, **Clear all slots** and
  **Delete**. **New** starts a new mix: an empty slate, with the name cleared, to build up track by track (the die
  on a track, or **all**, deals when you want it). It asks first if you have unsaved changes. **Clear all slots**
  empties every track (locked ones too) and the snapshot strip, after a *sure?*; saved mixes are not touched. The
  menu stays open while an item asks *sure?*. **Rename…** turns the name into a field: **Enter** or leaving it keeps
  the name, **Esc** leaves it as it was.
- **Tempo and key** are the mixer's own. *Auto* key follows the "other" slot. Parts are stretched to the tempo,
  shifted by the smallest interval to the key, and nudged onto the **Master Groove**.
  Drag the tempo number up or right to increase it, down or left to decrease it; hold **Shift** for finer changes.
  Release to apply the tempo. You can still click and type a value; **Esc** cancels a drag.
- **Master Groove** is the feel the tracks share, the **groove** menu in the bar beside tempo and key. Every prepared song carries
  its own: how far its hits sit off the sixteenth-note grid, measured from its drums against its own beats. The menu
  starts on the highest track whose song has one, and every part is bent to it, so a loose bassline and a swung
  break land on the same hits. **none** leaves every part its own feel; **straight** puts every hit on the grid; a
  **track** in the menu makes that track the one the rest follow (remove it and the menu goes back to the highest
  track). Drum racks and Step Slicers follow it too (a rack adds the groove
  to its own swing), and a track's line shows its song's own feel (*· swing 18%*). A spliced part keeps its own
  timing, and a half-time part (a song at about twice the tempo) keeps the swing inside each of its steps.
  Songs prepared earlier get a groove from `digitalcrate stems --groove-only`; until then they play as
  they are.
- **Save** keeps a named combination (with no name, it is saved as "Mix" and the date). Saving under the name of
  another saved combination, or over one saved again elsewhere (another window) since you opened it, asks first.
  **Revert to saved** and **Delete** act on the combination you opened; Delete asks *sure?*.
- **Opening a saved mix:** the bar shows the open one's name; **Open…** in its menu (or **⌘O**) opens a list under it
  of every saved mix, the most recently saved first, each with its tracks, snapshots and when it was saved. Versions of a mix
  ("name (dub)", "name 2", "name 3") are one row that opens to them, and saves made without a name ("Mix" and a date)
  are one dimmed row. Type to search (across every version); **↑ ↓** and **Enter** open one, **→ ←** show or hide a
  row's versions, **Esc** closes. The open mix is marked with ●. Opening another drops unsaved changes (the list
  says so when there are any).
- **Keys:** **Space** starts and stops the mix or the play strip when it is open. **⌘Z** / **⌘⇧Z** undo and redo
  a change, as do **↶** and **↷** next to the mix's name (grayed out when there's nothing to undo or redo). They cover
  every track, including the Vocal Chopper's chops, notes and settings. A track's own ↶ ↷ are different: they go back
  and forth through the parts dealt to that track. **⌘S** saves, **⌘O** opens a saved mix.
- **A mix left playing** can be stopped from any place: **Stop** in the top bar, beside its name.

### Set the beat

Some songs have a beat that the app can't find: a voice alone, or a guitar without drums. They give samples, but Studio and the Mixtape can't line
them up. You can say where the beat is. Press **Set the beat…**: after an import, beside the song's name when you search for a song in Studio, or on its row in
the Mixtape.

1. Press play and tap on every beat, starting on one: click **Tap** or press **T**. Eight taps are enough to begin with, sixteen are better. Or type the tempo.
   Where the song's own notes agree with a tempo near your taps, that exact tempo is taken, and the panel says so. A tempo you type is never changed.
   Some songs show their tempo by themselves. Then the panel names it, or two that fit, and one press takes it.
2. Listen with a click on every beat, at the **Start**, the **Middle** and the **End**. A tempo that is a little off shows at the end.
3. If the high click isn't on one, press **Earlier** or **Later**. If the clicks are a little off the beat, move them with **−** and **+**. At the end, these
   change the tempo, and the start stays where it is.
4. Turn on **This is a voice alone** for an a cappella, so that it isn't taken apart. Check its key too: for a voice alone it is often found wrong.
5. Press **That's right**. The song is prepared for Studio in a few minutes, and is then like any other.

- To take it back, open the panel again and press **Back to what was found**.
- Once a saved mix, a kept layer or a saved Mixtape has the song in it, its beat stays as it is, so nothing you saved sounds different.
- It has to be one tempo from start to end, in 4/4. Songs that speed up and slow down can't be done this way. Use a stretch of them instead:
- If only the Mixtape finds a song unsteady, the beat you set is for the Mixtape. Studio keeps the one it found.

**A song that has no beat** (a drone, a free piano, a voice alone): press **It has none**, which is there when you open the panel in Studio.

- Drag over 1 to 60 seconds of the song, or type where it starts and how long it is, and choose how many bars that is. The number that needs the least stretching at your
  mix's tempo is chosen for you. It is fitted as a whole and stays free inside. From 0.7 to 1.4 times its length is possible.
- **Hear it** as it will be. Its key is read from the stretch itself, and it is moved to the key of your mix. If the key shown is wrong, choose the right one, or
  **it has none** to leave it at its pitch.
- **Add it to the mix** puts it on a track of its own (⌘Z takes it out again). It is also kept in your Library, as a loop with its bars and key. The dice never deal it by
  themselves.

### Tracks and parts

Each track has a header, a waveform and **Shape**, **Pitch** and **FX** buttons, on every track all the time. Click one to open its editor under the track, whichever track you are on; click it again to close it. Selecting a track does not open an editor automatically. Each layer remembers its last mode and whether you left it open during this session. Escape also closes the editor after canceling an active gesture or text edit. Other tracks keep playing with their settings. Track names support Enter and Space selection. The effects cards share one row, the source cards stacked at its left; in a narrower window what does not fit goes on a second row, and under 900 px the row scrolls sideways, with a fade and an arrow at the edge that has more. The header shows the stem, song and loop's bars.
Hover over the song for the full name and why that part was picked.

Each track has a number, shown in a small box before its role. It is given when the track is added and kept for the
life of the mix: removing a track leaves a gap, a duplicate takes the next number, and a track keeps its number in
every snapshot it is in. The number is saved with the mix, shows in the play strip and the copy picker, and starts
the track's name in the Live set. A mix saved before numbers is numbered when it opens, in the mixer's order.

- **Rename a track** by double-clicking its name in the header (or **⋯ → Rename…**): type in place, **Enter** or leaving the field keeps it, **Esc** leaves it, and an empty name goes back to the role's word. The icon and number stay; the name is the track's, so a deal keeps it, and it is saved with the mix, shown in the strip, the play strip and the Master Groove menu, and sent with the Live export.
- **Speed** (in **⋯**, beside **Plays**, and the keys **\*** and **:** with the track's row focused) plays a track ×2 or :2 of the sound as dealt, one step at a time and no further than those. On a stem part and on a Step Slicer's layers it doubles or halves the song bars played per mixer bar (the facts line says **×2** or **:2**, with the half-time or double-time it was dealt in); on a one-shot, vocal one-shot or pad it goes 12 semitones up or down, tape-style, speed and pitch together; a drum rack has none (its pads have tune). A deal keeps the speed.
- **The die** pulls another part that fits what's playing (see [the dice and fits](#the-dice-and-fits)). **All**
  deals every unlocked track. **↶ ↷** go back and forward through a track's parts. **S** solos the track (and unsolos the others; ⌘-click adds to the solos), **M** mutes
  it, and the volume slider resets to 0 dB on a double-click.
- **⋯** opens the track's options:
  - **Choose the song** opens a search and uses the song's best-fitting bars (✕, **Esc** or a click elsewhere closes
    it).
  - **Best fits…** and, on a one-shot track, **More from this song…** (see [the dice and fits](#the-dice-and-fits)).
  - **Other takes** goes through other stretches of the same song.
  - **Splice pieces…** and **Play it as a one-shot** (see [shaping and splicing](#shaping-and-splicing)).
  - **Keep on "all"** locks the part. **Duplicate** copies the track and its settings right below. **Copy to
    snapshots…** puts the track into other snapshots (see [snapshots](#snapshots-and-the-play-strip)). **Empty this
    track** takes out its part. **Plays** changes the role, and **Remove the track** removes it.
- **＋** (the round button under the tracks) adds another track, up to 48. It opens the kinds of track, each with what it plays: a stem role, a
  **one-shot**, a **vocal one-shot**, a **pad**, a **drum rack**, a **Vocal Chopper**, a **Step Slicer** or **Sample Chops**. Click one to add it (or
  move to it with the arrows and press Enter); Esc closes it. A vocal one-shot track is a one-shot track that is dealt voices only (Vocals and Vocal
  Atmospheres); you can still put any sample on it yourself. Drag a track by its name to move it up or down.
- **Move the loop.** The waveform shows the whole stem, with the loop lit and the rest gray. Drag the right edge to
  change the length, the left edge to change the start while holding the end, or inside to move the loop. Click the
  gray to start the loop there. With the waveform focused, **← →** move it and **⇧← ⇧→** shorten or lengthen it.
  For a splice, plain clicks audition the nearest existing section, drags pan the view and keep its pieces, and
  **← →** select sections. To move a section, drag its numbered tab (see [shaping and splicing](#shaping-and-splicing)).
  The edges snap to whole mixer bars, up to 16. Half-time snaps to every second song bar and double-time takes two
  mixer bars per song bar. The old loop keeps playing until the new one is ready.
  - **Half and quarter bars:** set **Snap** to **½ bar** or **¼ bar** in the track's **⋯** menu. Dragging the loop,
    **← →** and a click on the gray then move it in half or quarter bars, so the loop can start inside a bar (the
    header then reads, say, "bars 12.5–15.5" or "bars 12.25–15.25"). The loop's length stays whole bars: the edges
    still change it a bar at a time. Back on **1 bar**, a loop that starts inside a bar moves a bar at a time and
    keeps its offset. The snap is kept with the track. Pitch areas already go by beats (two beats are half a bar),
    and splice pieces by half bars (by beats in a song whose beat 1 you moved).
  - **Beat 1:** if a song's bars are counted from the wrong beat, choose **Beat 1…** in the track's **⋯** menu. It plays a few
    seconds with a click on every beat and a higher one on beat 1; **Earlier** and **Later** move it, **That's right** keeps it.
    The bar lines and this loop move with it, in one undo step, and new picks from the song start there. Other loops of the song
    stay where they are unless you choose **Move them too**. It is the same beat 1 as in [Mixtape](#mixtape). A groove taken from
    the song, samples already cut from it, and saved mixes don't change.
- **Zoom and pan.** Pinch or hold **⌘** or **Ctrl** while scrolling to zoom around the pointer, down to two bars.
  Swipe sideways or drag the gray to pan. Hover over a waveform for **Loop** and **Whole song**. **Loops** and
  **Whole song** on the line above the first track change the view across the mixer; tracks open on their loops, and your choice is
  remembered. The white line follows playback.
- **Pitch** takes semitones and cents, including on drums. Drag either number sideways: a slider opens under your
  hand. Hold **Shift** for a drag five times finer, click the number to type a value, or focus it and press the arrow
  keys. **Esc** while dragging puts it back; double-click to reset. You hear the pitch as you move: at first a quick
  stand-in, a little grainy, then the loop as it is rendered. A track's
  semitones move that track against the key; they don't change the mix's key or the other tracks.

### Mixing and effects

- **Effects:** open **FX** to edit the track's device cards. Press a slider anywhere and its fill comes to the pointer and stays under it; only sideways counts. Shift is finer, Esc puts it back, click the number to type, double-click to reset. You hear each as it moves; where the part has to be rendered (Tune) the number pulses until it is ready. Device power and editor selection are separate.
- **EQ Eight** has eight draggable numbered points over the actual response curve. Select a point or its numbered button, then edit Frequency, Gain, Q/Resonance, Type and On below. Bell and shelves use vertical gain; Low cut and High cut move horizontally and use resonance in dB. Shelf Q and cut Gain are unavailable. Shift-drag is finer; Escape cancels a drag. The whole EQ power keeps stored settings. Disabled bands stay selectable; selecting one does not turn it on. Opening the graph preserves legacy audio; the first actual edit carries its original filters into the eight-band state.
- **Effect order:** drag a card's header grip, or focus it and press Alt+Left/Right. Spatial FX, Harmonics, EQ, Duck, Delay and Reverb can move; Source Even/Clean/Tune/Transients/Warble stays outside the chain. Untouched mixes keep their original Processing/parallel Sends routing. The first committed reorder puts Delay and Reverb into the track's chain as dry-plus-wet inserts; the cards then show **Effect order**. Bypassed devices keep their position. Order and EQ follow saves, snapshots, Layers and undo.
- **Align to the drums** (a bass track's **⋯** menu, on by default) shifts the bass loop by up to ±8 ms and flips it when that makes its lows add to the first drums track's kick instead of cancelling; it is measured by itself whenever either part changes, the bass line's facts read `· aligned +2.1 ms, inverted`, and the Live set carries it in the rendered-effects form.
- **Delay** has time in notes, feedback and amount. **Reverb** has the amount the track sends, and the track's own
  **Room**, **Decay**, **Pre-delay** and **High cut**. Left alone, they are the mixer's (room, plate or hall, and its
  decay, on the **Mix bus**'s Reverb card), so older mixes sound as they did. Picking a room gives that room's own decay; double-click
  Decay to go back. Pre-delay adds a gap before the reverb starts, on top of the room's own few milliseconds. High
  cut darkens what the track sends (off at 9 kHz, the reverb's own top). Tracks with the same room, decay and
  pre-delay share one reverb, and a high cut alone costs nothing extra; each other setting in use costs about as
  much to play as one more track. All of it follows saves, snapshots, Layers, undo and the export. Device dots turn power on/off while retaining settings. **FX on / off** (on the Mix bus row, where a track has S and M) switches every track's processing and harmonics together; Duck retains its existing independent behavior. A muted track costs nothing to play, so a big mix with most tracks muted stays light; unmuted, its effects come back (a reverb tail starts afresh).
- **The Mix bus** is the last row of the tracks, as Live's Main track: **FX on / off** where a track has S and M, a line
  saying how it is set (*Glue −1.8 dB · Master −0.9 dB · Reverb plate 1.8 s · Modulate off*), and **FX**, a dock of
  cards made as a track's: **Glue**, **Master**, **Reverb** (the return every track's send feeds: type and decay) and
  **Spatial FX** (**Modulate** and its controls).
- **Stable** or **Low latency** (**Audio buffer** in **Settings**, *MIDI controller and audio*) sets the audio buffer,
  from the next reload. Stable, the default, gives a heavy mix time to render (on a Mac a buffer that comes late plays
  as silence); low latency makes pads and keys answer quicker. If a mix is too heavy to play in real time, a message
  says so, and on low latency it has a button to use the stable buffer from the next reload.
- **Harmonics** (stem tracks) keeps the level steady as you add overtones, and a pure sub-bass starts at 100%.
  **Octave** gives new parts a clean octave above the lows, so a 45 Hz note gains a 90 Hz overtone that you can hear
  on monitors or headphones. Switch Octave off for the driven sound when you want higher overtones that carry on
  phone or laptop speakers. Parts saved before this switch keep their original sound.
- **Even** holds down stray bass peaks. It eases heavy sub when there is enough bass above it to balance against.
  It brings bass parts closer in loudness by ear. New bass parts start with Even on, and older parts open with it
  off. **FX** leaves Even as you set it. The dry Ableton export uses the same bass render.
- **Clean** (Other and Vocals tracks) takes out drum hits that leaked into the part when the song was separated,
  the quiet ticks behind a pad or a voice. Click again for a stronger pass (**Clean+**), once more for off. It can
  soften the part's own attacks, so compare with it off; the setting is the track's and a new part keeps it.
- **Lead only** (Vocals tracks, off to start, also in **⋯**) plays the song's lead singer alone, with the backing
  voices and most of the reverb taken out. It is not **Clean**, which takes out drum hits that leaked into the voice:
  both can be on, and Clean then works on the lead. A song's lead is made once, a few minutes a song, when nothing has
  played for a while, or sooner with **Clean this voice now** under the track. Until it is ready the voice plays as it
  is, and the lead takes its place without a stop. If hardly any lead is sung in the bars you chose, the track says
  so. A new part keeps the switch; snapshots, saves, undo and the Ableton export carry it.
- **Tune** (Vocals tracks) pulls the singing to the mixer's key, note by note, the way Auto-Tune does. **Strength**
  is how far each note moves (100% all the way); **Glide** is how slowly, within a note: 0 ms is the hard, stepped
  effect, and 50 to 150 ms keeps the voice's own slides and vibrato. A note that wavers near the next one stays the
  note it was. The voice keeps its character and its timing stays on the bar. The part renders again when you let
  go; the first time for a song, its singing is measured first (several seconds). The setting is the track's and a
  new part keeps it; snapshots, saves, undo and the Ableton export carry it.
- **Transients** (stem tracks) is Live's Transient Envelope: the loop's hits are found, and each sound fades out
  after its hit. **Envelope** at 100 (off) leaves the loop as it is; lower, each sound is shorter; at 0 only clicks
  on the hits are left. In the Ableton export it is the clip's own Transient Envelope
  (Beats), which you can change in Live; with **effects rendered**, or on a clip with editable pitch areas (Complex
  Pro), it is rendered into the audio. Live finds its own hits, so it is close, not identical. On a **Step Slicer**
  it shapes each layer's whole loop before its chops are cut, so a chop keeps the fade of the hit it starts after;
  the play strip and the Ableton export (audio, or the playable chops) have it rendered in.
- **Warble** (Other tracks) swings the pitch up and down like a worn tape or a slow vibrato. **Length** is one wobble,
  down and up again (¼ bar to 8 bars); **Amount** is how far it bends each way, in cents (10 to 30 is worn tape, 100
  a semitone). It speeds the loop up and slows it down evenly, so the loop stays on the bar. It plays live: nothing
  renders again. The setting is the track's and a new part keeps it; snapshots, saves and undo carry it. The Ableton
  export leaves it out (like the ducks).
- **Duck** starts on. Drums lower the Bass track's lows. Vocals lower the whole Tops track and the bands of Other
  where the voice is loud. These amounts start at 3 dB. Other's Duck has **vocals** and **drums** amounts under one
  switch; the drums amount starts at 2 dB when the mix or snapshot has no saved amount. Drag either amount from 0 to
  12 dB to set how much room Other makes. **FX** leaves Duck as you set it. Muted tracks duck nothing. Older mixes
  and snapshots use the defaults for missing settings and keep any saved Duck switches.
- **Glue** (a card on the Mix bus, beside **Master**) holds the loudest hits a little across Drums and Tops together. The number shows how
  much it is taking off while you play. Glue starts on and stays as set when you switch **FX**. When a drum part is
  prepared, its gain follows a −8 dBFS peak ceiling on its source kit.
- **Master** (a card on the Mix bus) turns on a light mastering chain for the mixer. It trims the low and high ends and adds compression
  and limiting. The readout shows the compressor's gain reduction during playback. The switch is on for new
  mixes and is kept with the mix.

### Spatial FX

**Spatial FX** is a set of slow, obscuring effects on each track, set by hand like its reverb or delay. Click a
track's **Spatial FX** device for its knobs; each is a slider, and all of
them start neutral, so a track sounds as it is until you set one:

| Knob | What it does | Range |
| --- | --- | --- |
| **Hall** | how much of the track sits under a long dark hall: consonants smear and it goes far back | 0 to 100% of the sound |
| **Distance** | further away: the highs above 1 kHz down and the level a little | 100% is -9 dB of highs and -2.5 dB of level |
| **Wall** | a gentle low-pass, as if through a wall; it shows where the cutoff is | off, then down to 1.5 kHz at 60%, never below 1.1 kHz |
| **Width** | narrower toward mono | 100% is the track as it is, 0% is mono |
| **Vowel** | soft formant peaks of a vowel | 100% is +4.5, +3.5 and +2.5 dB |
| **Shadow** | a copy of the part stretched into a wordless wash, under it (stem tracks only) | 100% is the wash 6 dB under the part |

The Spatial FX device is lit when a knob is set. Vowel can bring a voice's vibrato forward, so use it with care. For
the shadow, the server stretches the part into a smooth wash the first time (a few seconds) and keeps it. **reset**
puts every knob back. The design is in [docs/plans/spatial-fx.md](plans/spatial-fx.md).

**Modulate** (the Mix bus's Spatial FX card, under its **FX**) is optional: it is the spatial modulation, the slow movement across the whole mix. It starts
off, and off, the knobs stay where you set them. Switched on, one conductor moves every track's knobs slowly between
dry and where you set them, never past them, a few tracks at a time:

- Only one track is deep at a time (rarely two) in a mix of a few tracks. Voices go deepest; Other, pads and
  one-shots less; Tops a little. Bass, drums and drum racks are anchors: they follow how deep the whole mix is
  modulating. A knob moves at most 2% of its setting a second.
- A big mix shares more: past 7 modulating tracks (not counting the anchors) the room for depth grows, more slowly
  than the number of tracks, so each track's movement stays clearly audible with 16 or 32 tracks while only a small
  share of the mix is deep at once.
- **Depth** sets how far below your settings it goes: 100% (to begin with) down to dry, 50% down to half. The die
  gives other weather: the same knobs modulating at other times. Nothing is random while it plays, so the same
  settings move the same way every time and in the Live set.
- It starts dry each time you press play and comes in over the first minute. **+1 min** moves it on, to hear it
  without waiting. The readout says what is moving now, and each track's Spatial FX device has a meter of how much
  of its knobs is on (full: at your settings; a track with a small amount stays near the top).
- A track's **Modulates** switch (in its Spatial FX menu) takes it out of the modulation: its knobs stay where
  they are.
- **Speed** (the menu beside Depth) sets how fast it moves. **Free**, it is the most any knob moves in a second:
  2%/s to begin with (a full swing in about a minute), from 0.5%/s to 8%/s. **With the bars**, its slow swells last
  a cycle of 8 to 128 bars (and halves and quarters of it), each starting on a bar line, so the movement repeats with
  the music. A cycle shorter than 30 seconds is doubled until it isn't, so it never turns into a wobble.
- **Density** (the second slider) sets how many tracks go deep at once: 100% (to begin with) is a few at a time;
  lower, one at a time and not as deep; higher (up to 300%), many together.
- While the mix modulates, each track's Spatial FX menu has a **Modulation** part:

  | Control | What it does | Range |
  | --- | --- | --- |
  | **amount** | how far this track swings: 100% all the way between your settings and the bottom of the depth, 0% it stays where you set it | 0 to 100% (100%) |
  | **speed** | how fast this track moves beside the rest; with the bars, its cycle is the mix's divided by it, in whole bars | 0.25× to 4× (1×) |
  | **priority** | how strongly it asks for its turn to go deep: higher, it goes deep more often and the others make way | 0.25× to 4× (1×) |
  | **Hall** … **Shadow** | which knobs move; one switched off stays where you set it while the others move | all on |

  However the speeds combine, no knob moves faster than 8% of its setting a second, and the bass, drums and racks
  never faster than they always did. Every setting saves only when you change it, so older mixes sound the same.
- In the **play strip**, the modulation follows the run as auto plays it, and moving the master moves it too. With
  two or more snapshots, the letters at the top choose where it **clears**: dry by the time the strip reaches that
  snapshot and through its hold. With none chosen it clears at the last snapshot, so the strip ends as dry as it
  began. Snapshots don't store Spatial FX: it belongs to the whole mix.
- **FX** off leaves Spatial FX out too. There is no make-up gain: where tracks go deep, the mix is a little quieter
  rather than lifting what is left.
- A mix saved with the older Breath (the earlier name, one switch for every track) opens and sounds as it did: its
  tracks' knobs show how deep each effect went, and Modulate is on if Breath was.

### The dice and fits

- **May clash:** you see this at the top only when the notes of the tracks you hear are likely to rub. Point at it for the
  two tracks that rub most, or press it for what you can do. It goes by the score the dice use, over the chords and notes of
  the songs, and only by what you hear: muted tracks and silent bars don't count. Tracks made from songs are judged,
  against each other and against your samples. If you don't see it, listen all the same; and if you do and like how it
  sounds, leave it: your ear decides. Your mix stays as it is either way.
- **The die** picks each track's next part and renders it ahead of time, and the mixer tries to avoid songs it is
  already using. It moves through the library: each track remembers the songs it dealt lately (also after a
  reload) and leaves them out, and draws from the best-fitting quarter of the rest.
- **Favorites** (the heart, next to **All**) makes every die deal from your favorites alone; click it again to deal from
  the whole library. A stem track, a Step Slicer and a drum rack get parts from the songs of your favorites; a
  one-shot, vocal one-shot or pad track gets your favorite samples themselves. Favorites are the samples you hearted
  in the library and the track parts you kept in [Layers](#layers). When none of them fits a track (its tempo, key,
  or kind), a message says so and the track keeps its part. The switch is remembered in this browser, not with the
  mix. Best fits, More from this song and a song you choose yourself are unaffected.
- **Best fits…** (in **⋯**) lists the parts that fit the harmony playing best, in order, with how well each fits.
  The die draws from the good ones; this shows you the top 8 to 40. Click one to hear it, and the next. It works for
  one-shot and pad tracks too.
- **More from this song…** (one-shot tracks) lists the other samples cut from the same song, best fit first,
  whatever their length (loops left out).
- **How a one-shot or pad is chosen to fit.** The die and the best-fits list go by the sample's notes against each
  bar's chords: chord tones count for it, other notes of the key a little, notes outside the key against it. The
  other one-shot and pad tracks count as harmony too, and a Vocal Chopper counts by the notes it actually sings (see
  below).
  - A sample that sits a little sharp or flat of the other tracks is dealt already tuned: its **ct** box shows the
    cents (set it to 0 to hear it as recorded).
  - The sample plays at the key's shift (from the key it is filed in) unless another shift up to 7 semitones away
    fits clearly better where its hits play, judged note by note as the **Pitch** menu judges it (a filed key can be
    wrong, and a line can sit better a fourth away). Then its **st** box shows that shift.
- **Stem parts** are chosen by their bars' chords and the notes those bars play, and come tuned to the other tracks
  too. **Settings**, **Taste** has a switch back to the earlier fit for each (**fit** for one-shots and pads, **stemfit** for
  stems, which can also go by the chords alone).
- **A Vocal Chopper** counts as harmony by the notes its hits sing: each chop's note as you hear it (its pitch line,
  Transpose, the melody, the wheel, tuned to the key when Tune is on), for as long as it sounds. A note that comes
  in only some passes counts that much less; a blip under a 16th doesn't count. Until its chops have notes, its loops'
  bars count instead. Muted or soloed away, it counts for nothing, like any track.
- **Harmony fit** compares the pitched parts' notes bar by bar after shifting (100% = the same notes).
- How the dice weighs its choices and learns is under [how Studio works](#how-studio-works).

### One-shots and pads

- **One-shot tracks** play a library sample at chosen moments. Set a cycle of 1, 2, 4 or 8 bars and click a step to
  place or remove a hit. The die picks a sample that fits. A new sample, from the die, a best fit or your own choice,
  keeps your steps, their strengths and Generate's settings.
  - **Choose a sample** searches the library, **▶** plays it once, and **To Studio** (an open sample's Send) sends the
    current sample to a one-shot track.
  - The sample follows the mix's key, and the pitch numbers also change its speed. Bar numbers under the steps
    are tinted by how well it fits each bar's harmony.
  - **Every time**, **every 2nd** and **every 4th** set how often the cycle plays.
  - The waveform at each hit shows its length. Drag across **Trim** to choose the piece that plays, drag an edge to
    adjust it, or double-click for the whole sample.
  - **Shape** opens a full-width waveform with a time axis and exact trim times. Hold **Shift** while dragging for
    finer control. The start and end buttons nudge by 5 ms, or 1 ms with **Shift**. Use **fade in** and **fade out**
    to shape hits, and **warp** to fit the piece to ¼, ½, 1 or 2 bars at the mixer tempo while keeping its pitch, or
    to any length in beats (a 16th note is 0.25; type anything finer). **◀ reverse** plays the piece backwards.
  - **⇧-click** a hit to have it play the first half of the piece, then a quarter, then all of it again.
  - **Scroll** over a step to set its strength a tenth at a time, as on a drum rack: a softer hit is drawn fainter,
    scrolling it down to nothing takes it out, and scrolling up on an empty step puts a soft hit there. Strengths play
    in the mixer, the play strip and the Live set (rendered into the one-shot's audio there).
  - **Generate** (in the track's header) writes a pattern: hits a **run** apart (at least and at most that many
    steps from one hit to the next; 2 to 4 at first), in a motif over the bar, varied over longer cycles and ending
    in a fill. **density** is how much of the cycle plays (25% at first): down, the weakest hits go; up, they come
    back along the same pattern, never more than the run leaves room for. About one hit in three is accented, and
    **Accent** sets how much softer the rest are (0 leaves every hit full); moving it sets every hit's strength again
    from the last Generate. Each press is a new pattern, its own undo step, and drops the selection. A change to the
    run waits for the next press or density move. Generate works the same on vocal one-shot and pad tracks; on a pad
    with **∞ hold**, the run is how long each hit holds.
  - **Selecting hits:** press on the steps and drag across them to select the hits there (a press that moves less
    than a few pixels is still a click, so clicks never wait or get lost). **⌘A** selects every hit, **Esc** drops
    the selection. Drag a selected hit to move the selection (**⌥-drag** copies it); **⌘C** and **⌘V** copy and
    paste it (right after the selection, or at the playhead while it plays); **⌘D** copies it right after itself;
    **Backspace** or **Delete** takes it out; **←** and **→** move it a step, **⇧←** and **⇧→** a bar. A hit's
    length (half, a quarter) and strength go with it. A click on a step still turns it on or off and drops the selection.
  - The **Harmonics** switch adds overtones to low one-shots.
  - **Variations** (the tab after **FX**) sets which loops a hit plays on, its chance and the track's feel: see
    [Variations](#variations).
- **Pad tracks** hold a library pad (a held chord, strings, a vocal bed) under the cycle: add one with **＋ →
  Pad**. The die deals one whose notes sit on every bar's harmony, shifted to the key. It starts as one hit that
  lasts the whole cycle, going round a loop, with a soft fade in and out. It is a one-shot track with **∞ hold** on (in **Shape**), so everything a one-shot does works: more hits
  re-attack the pad, and trim, fades and effects apply. A held hit lasts until the next one, so the sample sounds
  longer than its own length; with **every 2nd** or **4th** the last hit holds to the end of its turn and the
  track rests the other times round. Hold always sustains, on any one-shot, trimmed, warped or reversed: it goes
  round the sample's seamless loop when the library found one inside the piece you play, else round a crossfaded
  loop of the piece (the attack plays once, then the body after it loops). Renders and the Live set hold it the same
  way. Turn **∞ hold** off to hear the sample once at its own length.

### Drum rack tracks

**＋ → Drum rack** adds a step sequencer of drum hits with the drum lane's features. It is dealt a kit from
one song's hits (a kick, a snare or clap, a hat where the song has one, and up to three more), with no steps: you
place the beats (**Generate** in Edit writes a pattern if you want one). When the song lacks a kick, a snare or a hat,
the kit finder adds the one that sounds most like the rest. Pads start on their hit and play as they are (never
shifted to the key), on the mixer's clock, through the track's one chain (volume, mute, solo, EQ, delay, reverb),
and through Glue with Drums and Tops.

- **The lane** shows a row a pad, each named at its left in its kind's color (kick, snare, clap, hat, shaker,
  cymbal, tom, perc; the same colors in the Edit grid). **↕** makes it taller: a row a pad big enough to click
  its steps right there (the same clicks as in Edit), and a pad's name plays it. ↕ again goes back to the usual
  height. Each track remembers its height.
- **Edit** opens the grid below the track. Steps: click for a hit, Shift-click for softer, softest and full again,
  scroll for its strength a tenth at a time, Alt-click for a flam (a soft grace hit 20 ms before), ⌘-click to pin
  a hit to one take. **swing** delays every other 16th; **humanize** loosens timing (up to ±12 ms) and strength
  (up to ±15%), the same every time round and in the export. **×2** doubles the cycle (1, 2, 4 bars) with the
  pattern repeated, ready to vary. **Generate** writes a pattern: one pad a step, hopping between them round a home
  pad, in phrases over the cycle (the first bar varied, a second motif, the last bar ending in a fill), a kick
  leaning to the downbeats and a snare to the backbeat; each press a new one. **density** is how much of the cycle
  plays: down, whole runs become rests; up, rests fill with a pad, along the same pattern. **run** is how many steps
  it stays on one pad, at least and at most. Both work as in a Step Slicer.
- **Selecting hits** works in the tall lane and in Edit, as on a one-shot: drag across the steps (from an empty step
  or a hit not yet selected) to select the hits there, on as many pads as it crosses (**⇧-drag** or **⌘-drag** adds to
  the selection); **⌘A** selects every hit and **Esc** drops the selection. A press that moves less than a few pixels
  is still a click, so a click always turns its step on or off at once. Drag a selected hit to move the selection,
  along the bar and onto other pads (**⌥-drag** copies it); **⌘C** and **⌘V** copy and paste it (each hit back on its
  own pad, right after the selection, or at the playhead while it plays); **⌘D** copies it right after itself;
  **Backspace** or **Delete** takes it out; **←** **→** move it a step (**⇧** a bar), **↑** **↓** a pad. A hit takes
  its strength, flam, pin and Variations rule with it, to another pad too; a pin there names that pad's take of the
  same number, or its last (it is saved only while that pad has takes). Shift-, Alt- and ⌘-clicks and the scroll wheel
  keep the selection; a plain click drops it. **copy steps** and **paste steps** still copy a whole pad.
- **Each pad** has a play button, a name box (type your own name, such as "Boom"; empty shows its kind; the name
  is kept with the rack and is the pad's name when exported), two dice: **song** (another hit of that kind from the
  same song, or the one that sounds most like the kit when the song has no more) and **other** (another hit of
  that kind from any other song in the library), level, mute and remove. Click the pad's sample name (▸) for its
  settings: its kind, the start and end (drag the lines on its picture, **to the hit**, **from 0**, **full
  length**), tune (tape-style), decay, choke group, **takes (round robin)** (in turn or shuffled, ▶ each, ★ makes
  one the pad's own, unpin, takes off), **copy steps** and **paste steps** (onto any pad of any rack), and **build a
  kit around this**.
- **The kit finder** (**build a kit around this** on a pad, **complete the kit** for the whole kit) lists hits for
  each kind that sound recorded alike: ▶ hear, ≈ steer toward one, ✕ the next one, ＋ add it, ‹ and **↻ more** to
  page, **also kinds you have** for alternatives, **take the first of each** to put them in (in place of the pad
  of that kind, its steps kept, or as new pads).
- **+ pad** searches your drum hits (by kind, artist or song); a rack holds 16 pads. A drum loop (search "loop") in
  the results **slices into pads**, in place of the pads there: cut at its hits, each a pad on the step where it
  falls. (Vocals are chopped in a [Vocal Chopper](#vocal-chopper-tracks).) **from a sketch**
  copies in the drum lane of a saved sketch: pads, pattern, swing, humanize, flams, trims, tune, decay, choke
  groups and takes.
- **Beats** (at the bottom of Edit) keeps a rack you like for another mix.
  - **save beat** stores the kit (each pad's sample and sound settings) and the pattern (steps, strengths, flams,
    pins, length, swing, humanize) under a name, with the tempo it was made at. Saving under a name already used
    asks before replacing it.
  - The list shows this rack's kit first (outlined; the same samples in any order count as the same kit), then the
    kits that share the most of its pads, then the rest. **name kit** names a kit once for all its beats, and new
    beats on it are named after it.
  - On each beat: **▶** tries it on this track (**keep**, or **back to my rack**). **use pattern** keeps this rack's
    pads and gives each the steps of the beat's pad with the same sample, else one of the same kind, and says which
    of the beat's pads had nowhere to go and which of yours went silent. **use beat** puts in its pads and pattern.
    **rename** and **×** (delete) ask first. Each change is a step of ↶ ↷ and undo.
  - **drum rack from a saved beat** beside the **＋** button starts a new rack track with a beat.
- **The cycle** is 1, 2 or 4 bars (longer: the pattern comes round again) and can play every 2nd or 4th time.
- **Dealing:** the track's die and **all** deal another kit and keep every beat you placed. Each pad with steps comes
  back as a pad of the same kind with the same steps, strengths, flams, name, choke group and level, playing the
  new kit's drum of that kind (or the kit finder's when the new kit has none). The kit's other pads come empty
  (**Keep on "all"** keeps the rack). It has no harmony, so the fit and the best-fits lists pass over it.
- **Variations** (the tab after **FX**) makes the pattern change from loop to loop: see [Variations](#variations). A
  rack's hits rest when they do not play, its one effect is a stutter, and **Change pads** puts another pad on a step.
  Select hits in the tall lane or in Edit, or pick a pad in the card's title, to set a rule for those alone.
  **⌥-scroll** over a hit steps its chance 10% at a time (scroll alone is still its strength). Its swing and humanize
  stay in Edit.
- Snapshots, undo, ↶ ↷, duplicate and saving keep everything. In **▶ play strip** it comes in, changes and goes out
  with its layer's transition like any other layer, playing its pattern as one loop rendered on the server. For the
  Live set, see [export to Ableton](#export-to-ableton).

### Step Slicer tracks

**＋ → Step Slicer** adds a track that hops between layers. It is dealt four drums parts from four songs,
each one bar long at the mixer's tempo (the whole kit), and a sequence over the bar's sixteen steps saying which
layer plays on each step. Every layer keeps the mixer's phase, so a step plays its layer from that step's own place in
the bar: the first beat of one song's drums, then the second beat of another's. The track plays through one chain
(volume, mute, solo, EQ, delay, reverb and the other effects, under the lane as on every track) and through Glue with
Drums and Tops.

- **The lane** shows a row a layer: its die and its song at the left, its waveform under the steps, and a light step
  over the layer that plays there. The layers are level-matched by the loudness of what sounds in them, so a hop
  never jumps in volume. The line follows playback; the step sounding lights up, and a thin line in its row shows
  where in that song its chop comes from (another place than the step when chops were moved or shuffled). A row's **die** deals another layer for that row alone;
  the track's die deals them all.
- **Steps** behave as a step sequencer's. Click an empty step to have that layer play there; click a step to select
  it (**⇧-click** or **⌘-click** for more, or drag across empty steps); drag a step to another layer, or along the bar,
  and the selection moves with it; double-click a step, or press **Backspace** or **Delete** with the lane focused,
  to take it out (a rest: nothing plays there); **Esc** drops the selection; the arrow keys nudge it.
- **The stem** it skips between is the first select in the header: **drums** (the whole kit), **drums (low)** (the
  kit without its tops, from songs that have Tops), **tops**, **bass** or **other**. Changing it deals new layers of that stem and keeps the sequence. (Vocals have their own track, the [Vocal Chopper](#vocal-chopper-tracks); a slicer of vocals saved before it opens as one.) Pitched layers are shifted
  to the mixer's key, bar by bar, like a track's part, and follow the key when it changes.
- **layers** sets how many it hops between (1 to 8, shown as **N layers**): more are dealt at once; with fewer, the last ones go. The **×**
  on a row takes that layer out. Either way the steps that lose their layer go to the layers that stay, so the density
  holds. **1/8**, **1/16** and **1/32** set the step size; the sequence is kept as closely as it can be.
- **length** (1, 2, 4, 8 or 16 bars, as a stem track's loop length) is how many bars every layer is cut to from its song and how long the sequence runs: a longer one repeats the steps, a shorter one cuts them, and the density and run stay; **↶ ↷** and **⌘Z** keep it, and the die deals new layers at the same length.
- **density** is how much of the cycle sounds: drag it down and whole runs become rests, up and rests fill with a
  layer again. **run** is the range Generate draws from: **1 – 3** means a run stays on one layer for one to three
  steps. **Generate** writes a new sequence from both, as a pattern rather than a scatter: a one-bar motif of runs
  that start on the beats and 8ths, and where a layer's chop starts a syllable or a hit, a share of them coming back to
  the layer with the most sound (its home). The sound changes more often than it stays, so one layer seldom plays
  for long, and with two layers it is not a plain back and forth either. A longer cycle plays the motif as a phrase:
  A A' over two bars, A A' A B over four (A' and B' change a couple of runs, B is a second motif), the last bar ending
  in a fill. Each pattern has its own order of what matters most, the strongest places first, and the density keeps
  the top of it: drag it down and back up and the same pattern comes back. **↶ ↷** and **⌘Z** bring back a press
  with its pattern. All of these can be changed at any time.
- **Silent chops.** A layer is silent in places: a gap between a singer's lines, a breath, a reverb tail, another
  stem's bleed, the space between hits. Generate, density, **Shuffle its chops** and every die never light a step
  there: a lit step always sounds, and a silent step is a rest. A run that reaches a silent place goes on in the layer next to it
  if that one sounds there, else another that does, else it rests; density fills only where a layer sounds, and when
  there is less sound than it asks for it fills what it can. A die that brings in a layer silent under lit steps moves
  them the same way once the new audio is in, and the density fills back what went to rests: all one step for
  **↶ ↷** and **⌘Z**. A slicer saved before this check has its steps moved the same way once, when it opens. A step
  you put on a silent chop yourself stays there, drawn hollow, and its tooltip says nothing sounds there.
- **A layer's chops.** Each lit step is a piece of its layer's audio, drawn under it, as a slice of an audio clip in
  an arrangement is. Drag a step and its sound goes with it (to another layer's row it plays that layer's own sound
  there); **⌥-drag** copies it, and **⌘D** copies the selected steps right after themselves; double-click, or
  **Backspace** with the lane focused, takes a step out. An empty step holds its own place's sound, the one drawn
  faint under it, so a click there puts that in. Click a layer's name for its menu: **Shuffle its chops** deals a
  random chop that sounds to each of its steps, every one at most once while there are enough; **Song's order** puts every step back to its own
  sound. A dot marks a step playing a chop from elsewhere, and its tooltip says which. Deals, the length and the step
  size keep the chops as they keep the sequence, and so do snapshots, **↶ ↷**, saving, the play strip and the Live set.
- **Bounce to a layer.** **⋯ → Bounce to a layer** on a Step Slicer keeps what it plays as audio: the server renders it
  as the play strip does (its chops, sequence, levels and melody, none of the track's effects) at the mixer's tempo and
  key, and saves it twice: as a loop in your library (tagged **bounce**, with its tempo, bars, key and the songs it came
  from), and in **Layers** under the slicer's stem. The note that follows offers **Flatten**:
  the slicer's layers become the one bounced layer, every step on it (**↶** brings them back). A row's name menu has
  **Use a bounce…**: pick one of your bounced layers to play in that row.
- **Variations** (the tab after **FX**) makes the loop change from pass to pass, so it doesn't tire: see
  [Variations](#variations). A step that does not play hands over to another layer that sounds there, never to
  silence; its effects are **Repeat**, **Reverse** and **Stutter**. **Transients** and **density** are drag numbers in
  the slicer's header, heard as they move.
- **Exports.** The play strip and the Live set render a slicer with Variations as several passes in one loop: enough for its plays and fill to come round (2 when a chance, vary, drift or
  an effect is on), at most 8.
- **Save as default for new <stem> slicers** (in **⋯**) keeps this slicer's settings as the start of every new Step Slicer of its stem, in every mix and browser: layers, length, step size, density, run, volume, effects (EQ, delay, reverb send and the rest of its chain; the mix's Spatial FX knobs are not), Accent, and the Variations' Vary, Drift, Fill and rules for all steps. Never the layers' audio, steps, chops or a step's own conditions. A new slicer's first deal uses it; changing the stem of a slicer you have not touched applies that stem's default too; saving again replaces it. **Reset default** (there once one is saved) goes back to the built-in start. The menu used to have a second item, for every new Step Slicer whatever its stem: one saved with it still applies until you save a stem's or reset.

### Vocal Chopper tracks

**＋ → Vocal Chopper** adds a track for vocal chops: phrases from different songs, their silences cut out and
what is sung joined into one waveform, cut into chops that are whole words. You play the chops, sequence them in
a piano roll under the waveform, and every chop is sung in the mixer's key. Nothing needs a click to start: as it is
added it deals two songs' vocals (whatever their tempo; the first from the voices you kept, when one suits the mix), shows
**finding chops…** on the waveform while the server joins them, highlights the words it found, and writes a line of them,
playing from the next bar if the mix is playing. A vocals Step Slicer saved before there was a Vocal Chopper opens as one.

- **Whole words.** Each chop begins where a word begins and ends where it ends. A word is played a little early, so that its
  vowel lands on the step, and rings out unless the next one cuts it off; an effect is drawn once a word; the words are made
  equally loud. Their notes are chosen against the chords the other tracks play, when the line is made: by a deal, **Generate** or new
  words, and by **⋯ → Notes from the chords** after you changed the other tracks. They never change by themselves. A chopper from before whole
  words plays as it always did, until **⋯ → Find chops** makes it one of words (one undo step), or the track's die deals it anew.
- **Its voices** sit above the waveform, a chip each, tinted with the color its part of the waveform has. Click a chip to hear its phrase as
  it is sung, in the mix's time and key: from the next bar line while the mix plays, the chopper's own line waiting until it is over; click
  again to stop. **Next** puts the next voice that suits the mix in its place. **Choose…** opens a list of voices that suit it, those you
  kept first: ▶ plays one, a click takes it, the heart keeps it for next time (in Layers), **More voices** goes on. Type in its field for any
  song, bounced vocal or vocal loop you have. **Its bars…** opens the song itself to pick which bars it takes (◀ ▶ step to the sung bars
  before or after). Changing one voice leaves the others, the pattern, the effects and the settings; its words take the old ones' keys
  (one with fewer words sings them on more than one key).
  The **st** number moves that voice's chops up or down (−12 to +12 semitones, in the key while Tune is on), and **×** takes the voice out.
  **Loops** in the header (1 to 8) sets how many there are; **Bars** (1, 2, 4, 8, 16 or **All**) how much of its song each takes. The track's
  die deals them all.
- **Clean vocals.** A chopper sings each song's lead vocal alone, its backing voices and then its reverb and echoes
  taken off (a karaoke model, then a de-reverb model held gentle, steadied and under 6 kHz only, so it adds no hiss:
  [`models/README.md`](../models/README.md)). They are made once a
  song, once a chopper has it in the mix and nothing has played for a while (a few minutes a song, one song at a time); until then it
  plays the stem as it is, and when they come in every chop stays where it was (the cuts are made where the stem is
  silent). Where the karaoke model hears no lead in a sung stretch (a chorus of stacked voices, a voice it takes for
  backing), that stretch stays as it was, so no chop goes silent. **Clean** off plays the stems as they are.
- **The waveform** is the loops' sung parts end to end (only real silence, more than 0.2 s under −50 dB, is cut).
  It opens fitted to its whole length: **⌘-scroll** (or ctrl-scroll, or a pinch) zooms it about the pointer, and a
  sideways scroll or the strip under it moves along it. Its chops are proposed over all of it, the best syllables of
  each stretch, up to 24. Its **chops** are the highlighted sections on it, each in its own color and named by the note it sings. Click a
  section to hear it; drag it to move it, or drag an edge to start or end it elsewhere, and it plays as it moves. The selected
  chop's **Start** and **End** stand beside the waveform in seconds: drag one sideways, a millisecond a pixel, click it to type, or step it with ↑ and ↓. Shift is ten
  times finer everywhere here, and **Esc** gives a drag up.
  **Click the waveform where there is no chop** to add one there (on the nearest onset), as long as **New chop** in
  the space at the waveform's left says (1/32 to 1 bar, at the mix's tempo; 1/8 to start), up to the next chop. A
  new chop goes on the next free key. **Backspace** takes the selected chop out (its notes go, the chops after it move
  down a key). The line low in each section is the chop's own pitch: drag it up or down (−12 to +12 semitones),
  double-click it back to 0, or press **⌥↑ ⌥↓**.
- **Clean vocal** (in **⋯**, on to start) plays each song's lead vocal alone with its reverb taken off. A song is
  cleaned once, while nothing plays: until it is ready the chopper plays it as it is, and the clean audio takes
  its place, with the chops where they were, once the mix is stopped. It needs about 5 GB of free memory, and waits where there isn't.
  To have it sooner, press **Clean these voices now** under the chopper's voices (or in **⋯**): it says about how long
  that takes, then how long is left, and **Stop** ends it. It waits while a mix plays. Where every voice is clean
  already the button isn't there.
- **Clear chops** (in **⋯**, or **⌘A** with the pointer over the waveform, then **Backspace**) takes every chop and
  its notes out in one step, and the roll says to click the waveform. From then on the chopper is chopped by hand:
  loops dealt later bring no chops of their own. **Find chops** (in **⋯**) brings the words it finds and a new line
  back. Editing chops (adding, moving, resizing, taking one out) never rewrites the sequence: every note stays on its
  chop; only **Generate**, a new deal and **Find chops** write a new one.
- **The piano roll** has a row for each chop, each on its own key: chop 1 on **C3**, chop 2 on **C♯3**, and so
  on, with the computer key that plays it and the note it sings at the left. That key lights in the chop's color
  while you hold its key or MIDI note, while a click on it plays, and as the sequence plays it. The roll takes a
  piano roll's gestures. The roll holds notes, each with its own start and length: click an empty step to put a
  one-step note of that row's chop there (every time, playing or not, whatever was selected: it becomes the selection;
  a press that moves is a marquee). A note drawn right after another of the same chop is a note of its own and plays
  the chop again (each note's start has a bright left edge). Drag a note's right edge to make it longer or shorter;
  it stops at the next note's start. drag a hit to move it (to another row, it becomes that
  chop), **⌥-drag** or **⌘D** to copy, double-click or **Backspace** to take it out, **⇧-click** or a drag across
  empty steps to select more, and **⌘A** selects every hit. A selection stays lit while it plays.
- **Generate** writes a new line of words: a phrase over two bars, its opening again, then room, each word held for as long as it is or
  until the next. **density** is how many there are (50 % is about four a bar), **run** how long one is held, at least and at most, in steps.
  In a chopper from before whole words it writes a sequence of chops: a home chop and a one-bar motif, the runs starting where
  a chop was sung in its own bar more often than anywhere else, phrases over longer sequences ending in a fill, and
  the chop changing more often than it repeats. A hit lasts as long as its note. **density** (a drag number in the header, like **Accent**; 14 of 16 steps to
  start) is how much of the sequence plays: drag it down and the weakest steps go, back up and the same ones return.
  **run** is how many steps one chop holds, at least and at most. About one hit in three is **accented** (a thicker
  bar), and **Accent** sets how much louder those are.
- **Its keys** play the chops as Live's computer keyboard does: **A W S E D F T G Y H U J K O L P ;** from C3 up (A
  is chop 1), **Z X** an octave down or up, **C V** velocity down or up, while the chopper is the selected track and
  you are not typing in a box. MIDI notes play them too, C3 (note 60) as chop 1. A chop plays the moment its key goes
  down and stops when it is let go; a chop played again stops its last.
- **The wheel** beside the roll is a pitch bend: drag it up or down or scroll it, up to 7 semitones either way; let go
  and it springs back to 0. It bends everything the chopper plays, at once, played or sequenced. A MIDI controller's
  pitch bend turns it, and so does its mod wheel (or any knob set under **Settings**, **MIDI controller**, as *Vocal Chopper wheel*).
- **Pitch moves live.** Every pitch control (the wheel, a chop's own line, a song's **st**, **Transpose**, **Chop
  notes**, **Tune** and its **Strength** and **Glide**, the mixer's key) moves the chops sounding now as you move
  it, not only the next one.
- **Tune** (its card in the **Pitch** tab, on to start) sings every chop on a note of the mixer's key, frame by
  frame: **Strength** 100 % is the hard, stepped sound (0: as sung), **Glide** how slowly it moves between notes (0:
  a hard step). With Tune on every pitch move, the wheel's included, steps from a note of the key to a note of the
  key, never through the notes between. **Transpose** moves every chop by up to 12 semitones, **Chop notes** spreads
  the chops across the key (root, third and fifth first, neighbors never alike, each within 6 semitones of where it
  was sung) or keeps each on its own sung note, and **Voice** keeps the voice's tone or lets it shift with the pitch.
  A chop the pitch tracker heard an octave off is read in its song's octave, so nothing jumps an octave. The first
  time a chop plays on a note it is sped up or slowed down to it; from the next time on it is properly tuned.
- **Variations** (the tab after **FX**) edit the steps selected in the roll, else the selected chop (click its key: its
  rules hold for every hit of it, shown on its key), else every lit step: see [Variations](#variations). A step that
  does not play has another chop sung in its place; its effects are **Repeat**, **Reverse**, **Glide up**, **Glide
  down** and **Pitch**.
- **Pitch** (the tab) also gives steps their own notes: **Note** for the steps selected in the roll, **Auto** to give
  every hit an in-key note and some others to choose from each loop, and **Length** for how long the line of notes is.
- **Out.** **⋯ → Bounce to a layer** keeps what it plays as a vocal loop in your library and in Layers. The play strip
  and the Live set render it from the same joined waveform: in Live, each chop on its own key from C3 up as an
  instrument, and a MIDI clip of its hits, every loop's variations written out (glides play as their first note).

### Sample Chops tracks

**＋ → Sample Chops** adds a track that takes sixteen bars of one song without its drums, at the mixer's tempo, and
cuts them into sixteen chops, one on each of the keys **1 2 3 4 · Q W E R · A S D F · Z X C V**. You play the chops on
the keys and record what you play into a lane under the waveform. Nothing needs a click to start: as it is added it
deals a song, shows **loading its song…** while the server fits its sixteen bars, and marks the chops.

- **Where the chops are cut.** **Chop** in the header: **chord changes** starts a chop wherever the song's chords
  change (found once, on the 8th-note grid, and kept with the track); **8th notes** cuts sixteen 8th notes in a row,
  two bars, from **From bar** (drag it sideways). Each of the two keeps its own braces.
- **Playing.** Select the track and press a key, or press a pad beside the waveform. One chop sounds at a time: a new
  one takes over from the last. **Play** says what a key does:
  - **hold** (to start): the chop sounds while the key is down, no further than its End.
  - **one shot**: Start to End, whatever the key does.
  - **loop**: to the Loop end, then round from the Loop start for as long as the key is down.
  - **back and forth**: the same, going backward to the Loop start and forward again.
- **The braces.** The waveform shows all sixteen bars, a tab with its key at each chop's **Start** and a flag at the
  selected chop's **End**; in the two looping ways the **Loop start** and **Loop end** show too. Drag one on the
  waveform, or drag its number under the waveform sideways: a millisecond a pixel, a tenth of that with Shift. Click a
  number to type its seconds; ↑ and ↓ step it by a millisecond. A Start moves freely, not by 8th notes. Until its End is moved a chop runs to the next chop's Start; until the loop's
  braces are moved it is the last 200 ms before the End. A double-click on a number puts it back. Drag the chosen chop itself to move it whole, its End and
  its loop with it; dragging anywhere else moves along the song. **Fade** is the
  crossfade where a loop turns (30 ms to start).
- **The song's tempo.** **BPM** in the header is the tempo the song is stretched to: the mixer's to start with. Drag it
  sideways while you play, or click it to type one (to a tenth of a BPM), and all sixteen bars speed up or slow down with their pitch kept.
  The sound follows about half a second behind your hand, and a chop you are holding carries on from the same place. Every
  Start, End and loop stays where it is in the bars, and the lane stays at the mixer's tempo. A double-click goes back to the
  mixer's. The die keeps the tempo for the next song.
- **Pitch.** The **Pitch** button opens three cards. **The song** moves all of it by semitones and cents, on top of what the mix's key asks. **Chop**
  moves the selected chop up to seven semitones either way: press a step or drag along them, and you hear the chop there. The steps with a ring
  leave all the notes that sound in it in the mix's key; there are none where its notes aren't clear. Chords have few: often only five or seven
  semitones up or down. The same pitch is a line on the chop in the
  waveform: drag it up or down, or press ⌥↑ and ⌥↓; a double-click puts it back. **Spread over the
  key** gives each of the sixteen one of its ringed steps, at most five away, and neighbors different ones where it can; **Put all back** undoes
  that. **Length kept** makes a moved chop anew at its own length, so it stays on the beat; **Tape** plays it faster when it is higher and slower
  when it is lower. Some songs sound better one way and some the other: try both. A moved chop carries its number on its pad. Each way of cutting has its own pitches.
  **The keys play** puts the chosen chop on all sixteen keys and pads, on notes of the scale from low to high; click another chop on the waveform to
  play that one. **Record** writes them, and a note in the lane says how far it is from its chop.
- **Looking closer.** Hold ⌘ and scroll, or pinch, over the waveform to look closer or wider, and scroll or drag
  sideways to move along the song. **Zoom to chop** fits the selected chop; **Show all** goes back to the sixteen bars.
- **Attack, Decay, Sustain, Release** (sliders: press or drag one, or click its number to type) shape every note. **Instruments**, **Bass** and **Vocals**
  turn the song's layers on and off (one always stays on; its drums are never there).
- **The lane** under the waveform is 16th notes, a row per chop, two bars to start with: **Lane** sets one, two, four or eight. A longer lane says
  its notes over; a shorter one keeps what is past its end for when it is longer again. A click writes a note and plays it; a
  click on a note takes it out. Drag a note to move it, with **⌥** a copy of it, or its right edge for its length. Drag over empty steps, or click with **⇧**, to
  pick several: then ⌘C, ⌘V and ⌘D copy, paste and duplicate them, the arrows move them (⇧ by a bar), Delete takes them out and Esc lets them go.
- **How hard a note plays:** **Strength**, beside the lane's length, is that of the picked notes, or of all of them when none is picked. Scrolling
  over a note sets it a tenth at a time, as on a drum rack. A softer note is drawn fainter.
- **Variations** beside **FX** has the cards the other instruments have ([Variations](#variations)): on which loops a note plays, its chance, Fill, and **Change chops**, which has
  notes take each other's chops. A note that does not play on a loop rests; nothing is put in its place. **Density drift** lets some notes rest each loop, the
  softest first. ⌥-scrolling over a note sets its chance. The marks are the other grids'.
- **Feel**, in the same place: swing, timing and velocity, and whether its notes follow the Master Groove.
- **Explore** has up to three other ideas for the lane, heard in the mix beside yours ([Explore](#explore)): *An answer* (another chop replies in the last bar), *Longer pieces*, *Let it run*
  (the song runs on for a bar as it was recorded), *A second half* (the same with another ending), *More room*, *A pickup* (a chop comes in before the bar line) and *Up and back*
  (the second time higher or lower, only where every chop is sure to stay in the key). Notes with a rule stay as they are.
- **Record.** With **Record** on the mix plays and what you play on the keys is written in, each
  note as long as the key was down: on the nearest 16th, allowing for the time the sound takes to reach your ears,
  and a hit that is a little late goes to the line before it rather than the next. Stopping the mix turns Record off.
- **The die** deals another song and keeps the lane, the way of playing, the envelope and the layers; the braces
  and the pitch start again. The track's ↶ ↷ go back through its songs.
- **Out.** The play strip renders the lane as an audio loop, and so does the Live set, unless you choose playable
  chops there: then it has a Drum Rack with a pad for each chop you use, and the lane as notes. It is not bounced to a
  layer.

### Variations

One-shots, vocal one-shots, pads, drum racks, Step Slicers, Vocal Choppers and Sample Chops share one **Variations** tab (after
**FX**). It makes a pattern change from loop to loop. A loop is one time through the track's pattern, and silent ones
count too. The cards come in the same order on every kind:

- **The hits.** The first card's title says what it edits: what you have selected in the grid, else every hit. Its menu
  also picks one hit (one-shots and pads), a pad (drum rack), a layer (Step Slicer) or a chop (Vocal Chopper). A dot
  marks the ones with rules of their own, and **Mixed** means the hits differ: an edit sets them all.
  - **Plays on:** every loop, one loop of every few (**Loop 4 of 4** is the answer at the end of a phrase), **Only in
    fills** or **Outside fills**. One-shots and pads offer any loop of every 2, 3, 4 or 8, the others any of 2, 3 or 4
    and the first of 8.
  - **Chance:** how often it plays, of the loops it is on. On a one-shot or a drum rack a hit that does not play rests.
    On a Step Slicer or a Vocal Chopper another layer or chop plays there instead.
  - **Effects**, one a row: **Repeat** (again on the next step, when that one rests), **Reverse**, **Stutter** (its
    first part again and again, ×2 to ×4, each a little quieter), **Glide up** and **Glide down** (semitones, stepping
    through the key) and **Pitch** (the whole hit up to 12 semitones up or down). Each has its own chance (0 %: off) and
    its own loops (**loop a of b**), and several can come on the same hit. A drum rack has the stutter, a Step Slicer
    the first three, a Vocal Chopper all but the stutter, and one-shots and pads none.
- **Movement**, for the whole track.
  - **Change chops** (**Change pads** on a drum rack): at 0 it plays as placed. Left of 0, each loop a few steps take
    another chop and keep it, so the loop slowly mutates. Right of 0, steps jump to another chop for that loop only, and
    at 100 every loop is a new shuffle. A chop where nothing sounds is never picked.
  - **Density drift:** each loop the density moves up to this far either way. Below what is placed the weakest steps
    rest; above it rests fill. The first steps of each run always play.
  - **Fill:** off, or the last of every 2, 4 or 8 loops. It only matters to hits that play in fills or outside them, so
    while there are none a button under it makes some: the selected hits, or the last one in the pattern, play only in
    fills (every 4 loops, if Fill was off). Setting **Plays on** to a fill rule turns Fill on too.
  - The **die** is a new draw of everything left to chance (chances, effects, changes, drift and a melody's notes). What
    is placed stays. One-shots and pads have only Fill and the die here.
- **Feel** (not on a drum rack, which has swing and humanize in Edit): **Swing** delays every second step, **Timing** and
  **Velocity** loosen each hit a little, the same way each time round. Its die draws another feel and leaves the
  chances alone. **Human touch** sets a little Timing and Velocity at once, drawn anew; it changes nothing until you press it.
- **Loops** shows where those hits play, loop by loop, as the mixer plays them. A filled number: they play (paler when
  only some do). An outline: another layer, chop or pad plays in their place. A line under a number: an effect comes on.
  It names hits that never play. **…** at the end means chances go on being drawn after the loops shown.

A lit step shows its rule in the grid: dimmed by its chance, with small marks for its loops (**1/4**, **F**, **¬F**), a
stutter (**⁞**), a reverse (**◂**) and, on a slicer, a note with others to sing (**♯**); its tooltip names each. A rule travels with its hit when it is dragged, ⌥-dragged or copied. The length,
snapshots, undo, **↶ ↷** and saving keep it. The mixer, the play strip and the Live set draw from the same seed, so they
play the same loops.

### Explore

**Explore**, beside **Variations** on an open one-shot, vocal one-shot, pad, drum rack, Step Slicer, Vocal Chopper or Sample Chops, offers up to three other
ideas for its pattern next to **Yours**. Each is one move with a name, such as *An answer*, *Every second time*, *The kick answers* or
*Longer pieces*, and a sentence on what to listen for.

- **Listen:** click a name. While the mix plays, the idea comes in on a bar line. The grid shows what is new, gone or softer.
- **Keep this** puts the idea in the track, in one undo step. Until then nothing changes: saving, snapshots and exports use yours.
- **More ideas** brings others and **Earlier ideas** goes back. With only one or two that sound different enough, it says so.
- **Pins:** click a step to hold it as it is in every idea. Steps you gave a strength or a rule keep them. In a pattern of several
  bars, choose one bar to change only that.
- **A Vocal Chopper** has ideas once its chops are [whole words](#vocal-chopper-tracks): *A line that climbs*, and *Other words, same rhythm*.
- **Drum racks** come with varied strengths and slightly loose timing. Strengths you set stay.
- **Shorter cuts**, on a vocal one-shot, offers pieces of the same phrase instead: one to four words, or one held note, each beginning
  and ending cleanly. Only the piece of the sample changes. **Ideas for the pattern** goes back.
- **Right behind the voice** is one of a one-shot's ideas when the mix has a voice that pauses: it answers where the voice stops.
- **Turn it up** lifts the track while you compare, for yours and the ideas alike.
- **Keys**, in the panel: Left and Right go through the names, Space plays, Return keeps, Escape closes.

### Vary across snapshots

A part that plays the same in every snapshot gets dull. **Vary across snapshots…**, in a track's **⋯** menu, proposes something for each
snapshot that has the same part: as it is, an idea from Explore, a shorter cut of a vocal, or left out. The first stays as it is, and no
two in a row are alike.

- **Listen:** **▶** on a line plays that snapshot with its proposal. Choose another from the line's list, or **As it is**.
- **Another set** proposes again. A snapshot where you had already changed the part is left alone, and the list says so.
- **Keep** writes them all, in one undo step. Left out means muted there, so the part is still in place.
- **Close** changes nothing and takes you back to where you were. If you click elsewhere in the mix while listening, you stay on
  the snapshot you hear.

### Shaping and splicing

- **Draw another loop:** **⌘-drag** (or **Ctrl-drag**) across a stem's waveform. It adds a section to the existing
  splice without opening an editor. Whole-bar Snap draws whole bars; the finer Snap settings draw half bars.
  **Esc** cancels. The numbered chips above the waveform show the sections in playback order; drag them to reorder.
- **Move a section in the song:** each section has a numbered tab with a grip (⠿) along the top of the waveform,
  in its color. Drag the tab left or right: the section follows the pointer with a tooltip showing the bar it would
  start on, and is kept where you let go (one undo step). It moves by whole bars, or by half bars when it starts on a
  half bar or Snap is finer; hold **Shift** for half bars. It keeps its length, its place in the play order and its
  pitch areas. **Esc** puts it back. A click on the tab selects that section, which helps when two sections play the
  same bars (their tabs are stacked). With the waveform focused, **⌥← ⌥→** nudge the selected section.
- **Repeat loop / Follow order:** click a section's chip to audition it repeatedly. **Follow order** lets that
  section finish, then continues through the following sections and wraps back to the first. This repeat-one
  audition is temporary: saved mixes, snapshots, Layers and exports keep the full section order. The original
  splice editor below still provides section lengths, repeats, reverse, stretch, rests and crossfades.
- **Splice pieces…** (in **⋯**) builds the part from pieces of its song played one after the other.
  - Set each piece's bar and length (whole bars; ½ and 1½ are in the menu, and 12.5 as a bar means the middle of
    bar 12). Add one with **＋ piece** or by **⌥-clicking** the waveform (**⌥⇧** for a half bar), drag a block to
    reorder (or use ←), remove with ✕.
  - A piece can play backwards (**rev**), take twice or half as long (**2× long**, **½× long**, its pitch kept), or
    play several times over (**×2**, **×3**…: a loop within the loop). **＋ rest** adds a bar of silence.
  - A strip shows what plays, left to right, each piece in its own color; the song's waveform shows where each comes
    from in the same color, and the play line goes through them in turn.
  - **Crossfade** blends every join (and where the loop comes round): each piece runs on a moment into its song,
    fading out under the next.
  - **One stretch again** explicitly replaces the splice with one continuous loop.
- **Play it as a one-shot** (in **⋯**) turns the part into a one-shot track: the same audio, placed on steps of a
  cycle (it starts as once, then a rest of the same length), with a one-shot's trim, fades and warp. ↶ brings the
  loop back.
- **Fade in and fade out.** Each Drums, Tops, Bass, Vocals and Other track can fade in at the start of its loop and
  out at its end, every time round, like a clip's fades in a DAW.
  - Drag the small white handle at the loop's top-left corner to the right for a fade in, or the one at the
    top-right corner to the left for a fade out. The faded part is dimmed and the line shows the level. Fades snap
    to quarter beats (hold **Shift** for sixteenths of a beat). On a splice they are set in Shape only.
  - Fades are in beats so they stay in time with the loop when you change the tempo. The level follows a straight
    line, the fades together are never longer than the loop, and the effects (delay, reverb) ring on after a fade
    out as they do after any sound.
  - A new part from the die keeps the track's fades. Snapshots, saves, undo, duplicates and Layers keep them.
- **Shape** (after the track's effects) on a Drums, Tops, Bass, Vocals or Other track opens a panel under it: the
  loop as you hear it, start to end, with **fade in** and **fade out** sliders (0 up to the loop's length, in
  quarter beats, each following the handle as you drag it), **◀ reverse**, **▶ hear it** (the loop once, as it
  plays) and **done**.
- **◀ reverse** plays the whole loop backwards.
  - The order is: the loop as it plays (its bars, or a splice's pieces with their own **rev**, stretches, repeats
    and crossfades, and the pitch areas), then the whole of it mirrored, then the fades, then the effects. So a
    splice A B C plays C B A, each piece backwards (a piece already backwards plays forwards), and the fade in is
    always at the start of what you hear.
  - Pitch areas stay with the audio they shift: they are set on the loop as it plays forwards, and their bands stay
    where they were.
  - In the song's waveform the loop keeps its place, with a **◀ reversed** tag; the play line runs back through it,
    and the fade in is the handle at the loop's right end. The splice panel still edits the pieces in their forward
    order and says the loop is reversed.
  - The track keeps reverse for a new part from the die, as it keeps its fades, and the die and **Best fits** then
    judge each part as it will sound, backwards. Snapshots, saves, undo, duplicates and Layers keep it (a reversed
    part is a layer of its own).
  - Each Shape change (reverse on or off, a fade set) is a step of the track's **↶ ↷**, and going back to an earlier
    part brings back the direction and fades it had. **Play it as a one-shot** turns it into the one-shot's own
    **◀ reverse**.
- **Pitch areas on one-shot, vocal one-shot and pad tracks** move the track, or part of it, to another pitch.
  - **Pitch** (beside Shape) opens the choices for the whole cycle. For a part only, drag across the waveform under
    the steps or along the bar numbers (or **Shift-drag** across the steps) to choose an area, snapped to 16ths. Hold
    **⌥** as you start the drag for a quarter of a 16th, to catch one syllable or note. A Shift-click on a single
    step still sets how much of the piece it plays.
  - A menu below the track lists where the area can go: every shift from -12 to 12 semitones, each named by the
    chord (or note) the sample plays moved there, with its place in the key (Ab, III in F minor; Db, bII in C) and
    its shift, best fit with the other tracks first.
  - The fit follows the sample note by note: what it plays at each moment (where its hits, trim, warp and tape
    speed put it, and its delay's echoes) against what the other tracks you hear play then. So a sung line is judged
    as a line and a held note counts for the chord it is held over. A note on a chord tone, or a fifth, third or
    sixth from one, fits; a 9th or 11th fits fairly; a semitone or a tritone from what sounds does not; notes
    outside the key count a little against.
  - The pitch it plays at now stays first unless another fits clearly better, shifts down go a little ahead of
    shifts up, and far shifts (an octave changes the sound, not the harmony) fall behind. The best 8 show, with
    **as it is** wherever it ranks; **all 25** lists every shift.
  - The **free** boxes take any shift from -12 to 12 semitones, with cents on top (2 st and 25 ct is +2.25 st; 0 st
    and -40 ct is -0.4 st), and **clear** puts the area back. Picking a chord sets whole semitones and puts the
    cents back to 0. Chord names and the fit go by the nearest semitone (an area at +0.4 st still plays the chord it
    played), while the sound is shifted by the exact amount.
  - The area shows as a band on the track; click it to change it. In its menu, **start** and **end** move either end
    a quarter step at a time, the area going with them. A fine area is named by the points it begins and ends at
    (1.3.1½: bar 1, beat 3, halfway into its first 16th).
  - An area shifts the part of the sound that lies under it and leaves its timing alone. Each shift is rendered;
    until the render has come, a moment, it plays faster or slower instead. A hit starts at the pitch of the area it
    starts in and, held or just ringing, changes pitch where an area begins or ends, going on from where the sample
    had got to, with a short crossfade. A pad held on its seamless loop is shifted tape-style. With **warp**, each
    shift gets its own render, which plays as soon as it has come.
  - The fit tint under the bars and the other tracks' fit follow the areas. A new sample from the die drops them
    (another sample has another chord); a shorter cycle cuts them; undo, snapshots, duplicates and saves keep them.
- **Pitch areas on Bass, Vocals and Other tracks.** Pitch shifts notes higher or lower while keeping the tempo. It opens the attached editor with Semitones/Cents fields and Apply first; **Suggested shifts** reveals the ranked choices, with **all** showing every shift.
  - **Pitch** (at the end of the track's effects row) opens the choices for the whole loop. For a part only,
    **Shift-drag** along the waveform inside the loop, snapped to beats (Shift-click: one beat); a plain drag
    moves a single loop and preserves a splice.
  - The choices are every shift from -12 to 12, named by where the chord the area's bars hold most lands (an area
    across a chord change names them all; they move together), scored with the same fit as **Best fits**.
  - The part is rendered again with the area at its pitch, the same length, with a 30 ms crossfade at each edge; the
    old loop plays until the new one is ready. The area shows as a band along the bottom of the loop (on a splice,
    wherever the pieces play those beats); click it to change it.
  - Moving or resizing the loop or the splice keeps the areas on the same beats of the loop (cut to its new length);
    a new part from the die or another take drops them. **Play it as a one-shot** does not carry them over yet. Not
    yet: drum tracks.

### Snapshots and the play strip

- **+ Snapshot** keeps the mixer as it is, in a strip above the slots (A, B, C… up to 16, A to P). Click one to
  bring it back; while playing, what plays carries on and the snapshot comes in on the next bar line, from its top.
  **Replace** writes the mixer over it, **Delete** takes it out (the blend out of the one before it then leads to the one after). Moving,
  duplicating or deleting a snapshot takes its Spatial FX clear point with it. Tempo and key belong to the strip,
  and **Save** saves the strip too.
- Double-click a snapshot, or select it and click **Rename**, to name it (*Intro*, *Drop*): Enter keeps the name,
  Esc leaves it as it was, and an empty name goes back to the letter alone. The chip then shows its letter and name
  (what changed stays in its tooltip), the play strip calls it by name, and so do the Live set's scenes and locators.
  The name is saved with the mix, and renaming counts as a change to save.
- Each snapshot after A names the kinds of track that differ from the one before it, each kind once with a count
  (*rack · vox 2 · one-shot 14 · pad*), or *same*. Hover over it for what came in, went out and changed.
- The snapshot you are on keeps your work: what you change is written into it when you move on (to another snapshot,
  the play strip, a save or an export), or at once with **Replace**. **+ Snapshot** makes the changes a new snapshot instead and
  leaves the one you were on as it was. Clicking the snapshot you are on again drops the changes (with an undo).
- **Copy a track to other snapshots.** A track you add while on a snapshot is in that snapshot only: the others don't
  have it, so it is silent there and the play strip brings it in or takes it out. To put it in others too, choose
  **Copy to snapshots…** in the track's **⋯** menu. A picker opens under the track with a chip per snapshot (its
  letter and name); click chips to pick them, or use **all**, **after B** or **before B** (when you are on B), or
  **none**.
  - The copy is the track as it plays now: its part, level, mute, EQ, delay, reverb, harmonics, duck, steps, trim,
    shape and pitch areas. It goes into each snapshot's track order just under the track above it in the mixer.
    Spatial FX knobs belong to the track in every snapshot, so they come along anyway.
  - A chip marked *has it* already has a part in that track. **where it is already** chooses what happens there:
    **leave it as it is** (the default) or **overwrite it with this**.
  - The snapshot you are on is marked *here* and can't be picked. Your edits in the mixer stay edits: they are kept
    in it when you move on, as always, or dropped if you click it again.
  - A copy counts as a change to save, and ⌘Z undoes it. In the play strip, the track comes in or goes out with the
    usual default (filter handoff over the whole transition) wherever one snapshot has it and the next doesn't.
- **▶ play strip** shows two snapshots side by side, every slot of both, with the transition between them: for each
  layer that differs a style (filter handoff or crossfade), the bars it changes over, and its own slider. The
  **master** moves them all. Drag these sliders sideways, or up and down like the app's other sliders. Fully on the right snapshot, the arrow moves the view on. **auto** holds each snapshot
  (**hold**: 4, 8 or 16 bars, saved with the mix; 8 for a mix saved before it), makes the transition over its bars
  and moves on by itself. The design is in [docs/plans/blend.md](plans/blend.md).
- Every track plays in the strip: stem parts, drum racks, Step Slicers, and one-shot, vocal one-shot and pad tracks, each as it
  plays in the mixer (steps, hold, trim, warp, fades, pitch areas, level and effects). A one-shot or pad track counts
  as changed between two snapshots when anything on it differs, its level, EQ or reverb included, so it gets a
  transition of its own; when nothing differs it plays on through the move without starting again.

### Keep the last bars

While a mix or its play strip plays, you can keep what you have just heard, without having recorded it.

- **Keep the last bars**, beside **Stop** in the top bar, can be pressed once two bars have played. Choose the last 2, 4, 8 or 16 bars, press
  **Hear it** (you hear only those bars, round and round, until you stop them), name them, and press **Keep**.
- You get exactly what you heard, with Glue and Master in it, cut on the mix's bar lines: a loop in your library with the mix's tempo and key (drums alone have no key). Delete it
  like any other sample.
- **Add it to the mix** puts it on a track of its own, soloed, because the parts it was made of are still in the mix. Press its **S** to hear them again.
- You can still press the button after you stop. What has gone by stays until you have played two new bars. About 80 seconds are held, so at a slow tempo
  sixteen bars may not fit.
- Change the tempo, and you can only keep bars from before it or from after it, not across. Snapshots can follow each other in what you keep.
- For now this is for mixes, not for the Sketch or Mixtape.

### Layers

- **Favorite and dislike on a track:** every track has a heart and a thumbs-down beside its song.
  - The heart keeps the track's part in **Layers** and likes it. On a stem track it teaches the recommendations to
    deal more parts like this one; on a one-shot, vocal one-shot or pad track it also stars the sample in your
    library, as in the library itself.
  - The thumbs-down is the dislike: fewer parts like this one on a stem track, not-for-me for a library sample.
  - A dislike takes a favorite back, and a second click on either takes it back. A small box opens after a favorite
    to tag it there and then; it closes by itself if you leave it.
- **Layers** (the first button in the bar, with how many you have) opens a panel at the right with the parts you
  favorited, grouped by what they are: Drums, Tops, Bass, Vocals, Other, One-shots, Vocal one-shots, Pads,
  Drum racks, Step Slicers and Vocal Choppers. Each
  layer keeps its part as it was when you favorited it: the song's bars, splice and pitch areas, or the sample with
  its steps, trim and shape, or the rack's pads and pattern, with its effects. Favoriting the same part again updates
  it rather than adding another.
  - **Find one:** type in the search box (names, songs, tags), or click tags at the top to show only the layers that
    have all of them (click again to drop one).
  - **On each layer:** **▶** plays it once at the mixer's tempo, in its own key. **put in** puts it in a track of its
    kind: an empty one, else the first one that isn't locked (↶ on that track goes back to what was there), else a
    new track. **＋ track** always adds a new track. Either way it follows the mix's tempo and key, as any part you
    put in does.
  - **A bounced layer** (from **⋯ → Bounce to a layer** on a Step Slicer) is audio, not a song's bars: **put in** and **＋ track**
    play that file in a track of the slicer's stem, fitted to the mixer's tempo and key like any loop; a slicer's row can play
    it too (its name menu, **Use a bounce…**).
  - **＋ tags** or **edit tags** adds tags (Enter after each; the ones you have used are offered as you type; tags are
    kept in lowercase) and removes them (×). **rename** names it (Enter). The heart unfavorites it: it leaves the
    panel and the track's heart goes off. Its name and tags are kept in case you favorite it again.
  - Layers are kept in the library's database (the `mash_layers` table), so they are there in every mix.

### Export to Ableton

**⇩ Ableton…** writes the mix as a Live set: a track per slot, each part a looping clip at the tempo. Each Live
track's name starts with its track's number from the mixer ("3 Vocals · Artist — Title"); a Shadow track carries
its track's number. The button opens the export's options, each with its **?**: the **layout** and the **effects**,
**pitch areas** (when the mix has any), **drum racks** (when it has a rack) and **bars each** (in the arrangement);
your last choices are kept. **⇩ save the Live set…** then asks where to save it.
[What carries over](plans/mix-ableton.md#what-carries-over) lists each control.

- **Scenes and arrangement.** In Session View each snapshot is a scene (A, B, C…; without snapshots, one scene),
  each part a clip in its track's slot looping over its own bars. A slot that isn't in a snapshot, or is muted only
  there, is an empty slot with its stop button, so launching the scene sounds like recalling the snapshot. A slot
  muted throughout keeps its clips on a muted track. A snapshot's own level becomes the clip's gain. The set can
  instead lay the snapshots end to end in the Arrangement (4, 8 or 16 bars each, with a marker each), or both.
- **As the strip plays.** With two snapshots or more, the layout menu has **as the strip plays**: the play strip on
  auto, once through, as one continuous Arrangement. Each snapshot is held for the strip's hold, each transition
  takes its own bars, and every layer changes with its own style and bars, as the strip plays it. The run ends on
  the last snapshot after its hold (auto stops there; it does not go back to the first). A part's clip runs only
  where it sounds, its loop in step with bar 1, so clips overlap where a blend does; a slot gets a second track for
  that (its number with "b", as "3b"), or when its parts need their effects set another way. Every track starts with
  a **Blend** Utility whose Gain automation is the blend: crossfades, a cut's short ramp, and a level that glides on
  a layer that stays. A filter handoff also gets a **Blend filter** EQ Eight with automated cutoffs. Both come before the track's
  effects, so reverb and delay ring on after a part has gone. There is a locator at each snapshot and at each
  transition, and the loop brace spans the whole run. A muted part plays nowhere, as in the strip. Each snapshot is
  also a scene in Session View, to launch while you work: its parts on the tracks they play on in the run (a
  second track's clips too), each at the snapshot's own level, looping from its start. The Blend and Spatial FX
  automation is only in the Arrangement, and a scene's clips may still play through it as it stands where the
  Arrangement's playhead is, so a track can come in silent or filtered. If one does, move its Blend Gain: Live then
  leaves that automation off until you press **Back to Arrangement**. Not yet checked in Live.
- **Groove.** Parts are exported already bent to the Master Groove, so the clips play it in Live as they do here.
  A drum rack's notes carry it too, and in the groove-editable form the set's Groove Pool groove holds the rack's
  swing and the Master Groove together, a sixteenth at a time. Not yet checked in Live.
- **Where it goes.** It asks where to save, in the Mac's save dialog, starting at `Mashups/<name>/` in your Ableton
  samples folder. Enter keeps that; another place or name puts the set there and its parts in `<name> Parts` beside
  it. After saving somewhere else, **always save mixes in this folder** in the message makes that folder the usual
  place (for example on an external drive; it is the `mixes` line of the config file). Folders of earlier exports
  can be moved there in Finder. Exporting again under the same name writes new part files (named by their content)
  and leaves the old ones in the parts folder.
- **Effects** come along one of two ways (the **?** beside the choice explains them).
  - **effects as Live devices** (the default) sets Live's own devices to match, fitted to the mixer by measuring
    them in Live. On each track that uses them: an EQ Eight (hi's low-pass as two 12 dB high cuts), a Delay rack (the part as it is beside
    its echoes: **Delay** holds the time and feedback, that chain's volume is the amount), and a Hybrid Reverb playing the mixer's own
    impulse response with the mixer's filters in it, its own EQ off. A track with its own reverb plays a file of its
    own: its room, decay and pre-delay made as the mixer makes them, its high cut filtered in (Hybrid's own Pre-Delay
    and EQ stay off; a long pre-delay and the high cut in such a file have not yet been checked against Live by a
    bounce, and the message after the export says so). A track with both delay and reverb sits them
    side by side in a Delay & Reverb rack (Dry, Delay and Reverb chains, as the mixer runs them). Harmonics become a
    rack that plays the part beside a Saturator (the driven sound) or a Roar (the octave), before the EQ. With **GLUE** on, Drums
    and Tops go into a group track with a Compressor; with **MASTER** on, the Main track gets an EQ Eight and two
    Compressors, its fader at -0.9 dB. You can change all of it in Live. It is close, not identical (the
    echoes all have one tone, where here each is a little duller than the last; the compressors keep their own pace). Each track's devices are set from the
    first snapshot it plays in: a later snapshot's levels and mutes carry, but not its own EQ, delay, reverb or
    harmonics, and the message after the export says how many snapshots that leaves out (**effects rendered** keeps
    them). **As the strip plays** instead puts such a part on a second track set its way, except a layer that stays
    into the next snapshot, which keeps its first settings (the message says which).
  - **effects rendered** writes EQ, delay and reverb into each part's audio, the
    echoes and reverb wrapped round the loop, each snapshot with its own settings. Nothing to change in Live, and no
    glue or master. Ordered tracks additionally render their harmonics in the chosen order. Ordered rendered export explicitly rejects active Spatial FX or Duck rather than dropping them; bypass ineffective stages or use native Live devices.
  - **dry**, or FX switched off, leaves them out. The ducks and the blends between snapshots are not exported.
- **Spatial FX** comes along with **effects as Live devices**: each track with a Spatial FX knob set gets a
  Spatial FX EQ (EQ Eight), Submerge (Hybrid Reverb playing the dark hall, for Hall) and a Spatial FX Utility
  (level, width, balance), set where the knobs are. While the mix modulates, in **as the strip plays** and in the
  arrangement, they are automated over the run, and a track with a shadow gets a **Shadow** track beside it. Scenes
  have no timeline: a scenes-only set has the knobs held, and no Spatial FX at all while the mix modulates (with
  **both** or **as the strip plays**, the scenes play through the Arrangement's automation). Effects
  dry leaves Spatial FX out. Legacy rendered export retains its earlier Spatial limitation; ordered rendered export reports an error when it would omit active Spatial FX. Native ordered export maps the representable device blocks and EQ8, with its Duck limitation reported in the export result. Native mapping is not a sample-identical bounce in Live.
- Named snapshots name the scenes and locators: a snapshot called *Drop* is the scene *Drop* and the locator *Drop*
  (*Intro › Drop* for the transition into it); one without a name keeps its letter.
- **Fades** become a Utility first on the track and, on each of its clips, an envelope on the Utility's Gain (Clip
  View, Envelopes, Utility, Gain) that fades in and out every time the clip loops, so you can change them in Live.
  With **effects rendered** they are in the audio instead.
- **Reverse:** Live has no reverse switch to set, so a track played backwards (**◀ reverse** in Shape) is exported as
  reversed audio in the clip's file, its fades after it as the editable envelope.
- A loop that starts on a half bar is exported from that half bar.
- **Pitch areas** on stem tracks are rendered into the parts, as you hear them here (**areas rendered**). **areas
  editable** instead writes each as a step in the clip's Transposition envelope (Clip View, Envelopes, Clip,
  Transposition), which you can move or change in Live (an area with cents is written as its exact value, such as
  2.25). Live's Complex Pro warping then does the shift, so it sounds different.
- **Drum rack tracks** become, by default, a MIDI track with Live's Drum Rack (**racks as Drum Racks**, shown only
  when the mix has one).
  - A pad for each of yours, named after it, playing a copy of its sample with its start and end, tune, decay,
    level, mute and choke group, and a pad for each take on the notes after it.
  - Each snapshot's pattern is a MIDI clip with every hit at its exact time (swing, humanize, flams) and its
    strength as the velocity, so you can edit both in Live.
  - The pads' levels, velocities and decays are set to how Live's Drum Sampler was measured to play them, so the
    rack sounds as it does here (within about a dB).
  - The level an audio track keeps in its clips' gain (the make-up for the delay's and reverb's Dry/Wet, a
    snapshot's own level) is a Utility right after the Drum Rack.
  - **racks as Drum Racks, groove editable** (beside the other export choices, with a **?**) puts the notes on the
    grid instead and the swing in a groove in the set's Groove Pool ("DigitalCrate swing 25%"). The groove's Timing
    then changes the swing in Live (100% as here, 0% straight) and its Random the humanize (Live's own randomness,
    set to the same spread as yours at the set's tempo). A rack swung more than 50% can't be a groove in Live: its
    swing stays in its notes, and the export says so. Without a groove to build on, the groove form keeps the timing
    in the notes.
  - **racks as audio** writes the pattern as an audio loop rendered as the mixer plays it, the safe choice if Live
    refuses the set; with takes every kind of clip runs until they line up again (up to 6 cycles).
  - With **effects rendered**, or a Live without a factory Drum Rack, racks are audio, and the message says so.

<a id="how-mashup-works"></a>

### How Studio works

- **How the dice picks:** each candidate part scores by the starting guesses (how active it is, how little it has to
  be stretched and shifted, how well its notes fit what's playing, how still its harmony is, and how close its sound
  is to the stems you kept rather than threw out, with its own song left out), plus your taste model's score for the
  stem's sound and its song: what you starred in the library and kept in Studio. The taste term decides the order;
  how widely the dice spreads its deals over the best songs is as before (it would otherwise keep dealing the same
  few songs you like most).
- **Parts you turned down come back less:** a part you re-rolled within seconds (or 20 s of listening), removed or
  disliked, and never kept, scores lower the next times, more for each time, fading by half in a week. The rest of
  that song's stem gets a milder version. Anything you keep, lock, snapshot, save, rate with the thumb up or listen to for a minute
  clears it. (Before, a part re-rolled away was dealt again and re-rolled again 118 times out of 127.)
- **It learns:** the two thumbs in the bar rate the whole combination; a part you throw out within seconds counts a little against
  it, one you keep or lock a little for it. These feed the taste model (refitted in the background).
- The model switch for the dice is in **Settings**, **Taste** (see [Taste](#taste)).

## Mixtape

**Mixtape**, in the top bar, puts whole songs you own in an order where each runs into the next, and plays you every join. It is
for making a mix at a desk, not for playing one live.

- **Add songs** searches your whole music folder, mined or not. A new song is read once in the background, a few seconds each: its
  tempo, bars, keys and loudness. Each song shows its tempo, as far as it is known: one that was never read or prepared has none yet.
  **Clear**, at the right above the songs, empties the list, and is one step to undo.
- **Suggest an order** finds the smoothest one. A song that can't fit without being sped up or slowed down past the limit (4%, unless you change it) goes to
  **Not placed**, with the reason; drag it up to use it anyway. Drag any song to move it. Nothing else moves.
- **Other orders** lists up to six orders of the same songs, best first: how well each fits, how many of its transitions are easy, work or
  are rough, what is particular about it, and its tempo as a line. Point at one to see the songs in it, with those that move marked; **Hear its
  weakest** plays the one transition most likely to disappoint; **Use** takes it, and Undo brings yours back, which also stays at the top of
  the list. **Fit**, 0 to 100, is how well the transitions fit, by key, tempo and how the two songs meet. It can't hear whether two
  styles go together. The one you have is always shown beside the length.
- **Swap**, on each song in the order, looks for songs that would fit in its place between the neighbors it has: those under **Not placed** first,
  then every song that has been read. Each offer names its two joins, with their tempo and key, and what **Fit** becomes; a point or two is no
  difference. Press a join to hear it: nothing changes until you press **Swap in**. The song that was there goes to **Not placed**, and it is one step to undo. They all fit
  in tempo and key, and the app doesn't judge whether the styles go together, so none is called the best: your ear decides.
- **Find a bridge** is there when two songs join **Rough** or **Off the beat**: it looks for a song that joins well with both, to go between them, and
  says so when there is none.
- **Songs that aren't read yet** can't be offered. The count under the offers says how many more are at a tempo that would fit. A song is read
  when you add it; nothing is read by itself.
- **The dots** on a song's row, like its tempo and key at the picture, open its menu. **Keep it first**, **Keep it last** and **Keep it here** pin it: **Suggest an order**
  and **Other orders** leave it there, and say so when that costs the most. The same again lets it go.
- **Half the tempo** and **Double the tempo**, in that menu, are for a song counted twice too fast or too slow. It holds for that song in every Mixtape. Its bars are then half or twice as many,
  so joins you shaped with it in this Mixtape are worked out again: you are told first, and undo brings them back. In other saved Mixtapes they stay, and may sit elsewhere in the song.
- **Between two songs** is one word: **Easy**, **Works**, **Rough**, or **Off the beat** when their tempos can't be matched. A join
  you select is drawn large, the old song above and the new one below on the same bar lines, lows, mids and highs in three
  shades. What the blend turns down is faint. The glass at the
  picture's corner shows four bars, to compare single hits. A click plays from there.
- **Changing a transition:** **Edit**, on its line in the list, shows it large with what can be held: the bar over the overlap moves it (4
  bars at a time, ⌥ for one) and says how long both songs are heard. Each end of it has a handle: the left one brings the new song in earlier or
  later, the right one keeps the old song longer or shorter, and the other end stays where it is, as does the bass. It can be as long as both
  songs go, between the transitions before and after it; at the limit it says what is in the way. The new song's wave slides it by itself, and
  the dashed line is where the bass changes hands. The pointer says what a drag would do. While **Play all** runs, **Change this transition** (or the next) goes to the one you hear. **Suggest an order** keeps what you
  shaped as long as the two songs stay neighbors.
- **Styles made of whole songs:** *Slow blend*, *Crossfade*, *Filter sweep*, *EQ blend* (highs, then mids, then lows change hands), *Bass
  swap* (both play in full, the bass goes from one to the other on a line), *Loop* (a few bars of the old song go round under the
  new one), *Echo out*, *Cut* and *Long fade* (the crossfader alone, bass and all: on the beat where the two tempos can meet, by the clock where they can't).
- **Styles made of their parts:** for two songs whose stems are kept, voice, music, bass and drums change hands one by one, and never
  two voices or two basses at once. *Stems* (in the middle some parts of the old song play with the other parts of the new one: which,
  you choose, as below), *Chord loop* (a few bars of the
  new song that fit go round first, for two songs whose chords clash), *Breakdown* (the old beat stops before the new one starts: the one
  for tempos that don't meet) and *Drop swap* (the old song's build, the new song's drop). The picture has a row for each part; drag
  the dashed line in a row to change where that part goes over. A style that can't be made of two songs is gray and says why.
- **Whose parts are heard, in *Stems*:** the four buttons beside the kind say whose voice, music, bass and drums play in the middle of the
  transition, by the colors of the two songs. **‹ ›** beside the kind steps through every way to share them out, the one that fits the two songs
  best first (*Best fit of 14*, *2nd of 14* …), and starts playing just before the middle, or goes on from the same place there. Click one of the four
  to swap that part alone; where the chords of the two clash, the music can also come from neither. The squares on its line in the list show
  the same. A way whose lines you moved is found again as you left it. For what was *Vocal swap* (the new voice over the old music), take Voice from the
  new song and the other three from the old one; for *Acapella* (the old voice over the new music), the other way round. That is there where both songs have a voice.
- **One part at a time:** choose it in the list of kinds, under *Stems*, to change the drums first, then the bass, the music and the voice, one after the other
  over the whole transition. The four parts beside the kind then show the bar each goes over at; drag the dashed line in a part's row to move it. Choose
  *Stems* to go back to parts that change together. It takes 8 bars or more, with drums, bass and music in both songs, and chords that don't rub for long:
  where it can't be done it is gray and says why. Try both and keep the one you like: for some songs it is far smoother, for others you hear no difference.
- **Trying another kind:** the button beside **Play** names the kind of transition. The list of them all is open beside the picture, always in the
  same order, with the suggested one marked, until you close it with that button. Click one, or press 1 to 9 for those made of whole songs, and the
  music goes on in it from the same place. While you listen, the ones that suit the two songs best, and the one the pointer rests on, are made ready, so
  that a swap is heard at once. A kind you shaped is found again as you left it. The line under the button says why it suits the two songs.
- **Takes:** **‹ Take 1 ›** beside the kind. **›** gives another take of the same kind that moves differently: other places, another pace, in steps
  or all at once, cut back and forth. There is always one more, a take is always the same for its number, and the line under it says what it does. A
  take stretches with the join, and is found again as you left it. *Cut* and *Drop swap* have only one, as everything in them happens on a line, and in
  *Stems* the same two arrows change whose parts are heard.
- **Its controls**, under the picture, are those a mixer has for this kind: the crossfader and the bass for a blend, high, mid and low for an *EQ
  blend*, high-pass and low-pass for a *Filter sweep*, a fader each for voice, music, bass and drums where the songs are taken apart. The transition
  moves them by itself, and you see them move as it plays; at rest they stand as they are halfway through it.
  - **A violet dot** says a control is automated: by the transition, or by what you recorded (its name is then brighter). One without a dot does
    nothing in this take.
  - **Move one** (a knob up or down, a fader sideways; with Shift, finely) and you take over: it stays where you put it, all the way through the
    join, and its dot turns **grey**: its automation is off. The rest goes on by itself. While the join plays you hear it as you move it.
  - **Re-enable automation**, the arrow under Record at the left of the controls, lights up while a dot is grey: every control goes on with its
    automation. For one alone, double-click it, or right-click it: **Re-enable automation**. **Delete automation**, there too (or Backspace on it),
    takes away what you recorded, and the transition moves it again.
- **Record**, the round button at the left of the controls (or **R**), makes your moves the automation. It starts four seconds before the join, or
  goes on from where you are if it plays already. A control goes with your hand while you hold it, and does what it did before as soon as you let go;
  a knob of a MIDI controller keeps it until the recording ends. It ends with the join, or when you press Record or Esc, and all of it is one step to
  undo. Record again to change only what you touch this time. Outside the join nothing is touched.
- **Fix** is for a join that sounds wrong: say what you hear (the chords clash, it comes in too early or too late, a voice is cut off, too much at
  once) and it changes one thing and says which. The same again goes a step further. **Start over**, there too, goes back to what was suggested.
- **A song's tempo and key**, by its name at the picture, are a button, for when the app has the key wrong: the keys it is most often mistaken for come
  first, then all 24. What you choose is kept for that song in every Mixtape, and the join is worked out again. **As it was found** takes it back.
- **Why**, under the picture, has the reasons in full, and what the colors mean.
- **Meets at**, on the picture's tempo line: who moves (both, or one of the two all the way) and over how many bars, or at once on the line.
- **Weave** asks which songs first. **BPM** is the tempo they are around and **±** how far from it they may be: 7% to start with, 15% at
  most. The list shows only the songs in that range, and none is sped up or slowed down by more than that to meet its neighbors.
  **Key ±** is how far one may be shifted to fit, in semitones. It opens around the songs already in your list, which are ticked from the
  start (at any tempo, when they are too far apart for one range); the ✕ after the tempo shows every song. Tick some, or all of them:
  those outside the range don't count. What
  you ticked becomes the list: in the order it had, or, when some of it is new, in the smoothest one. New songs are read first: as soon as three
  are, they are woven and **Play all** plays them, and the rest follow behind them as they are read, with what is there already left as it is. It
  sets up every join at once so the songs run into each other: each is a *Stems* transition, matched to the beat, that starts as its best fit, and
  you step through the other ways as in any. The joins are placed to follow close on each other, so there is nearly always something of the next song on its way in. It
  replaces joins you shaped yourself, and all of it, the songs you picked included, is one step to undo. Two songs whose tempos are too far apart, or that have no stems yet, keep the join they had,
  and it says which.
- **The whole mixtape as a strip**, above three songs or more: a click plays from there; the mark under a
  join selects it, to be changed.
- **Timeline**, beside the name, shows the whole mix from start to end instead of the list; **Transitions** goes back. It is the same mixtape, and
  what plays goes on. Click anywhere to play from there, and Space to stop and go on from the line. ⌘ and scroll, or pinch, goes closer, down to single
  bars; scroll, or drag, moves along; **Whole mix** shows all of it. Drag along the ruler to repeat a stretch, from bar to bar: it goes on repeating
  while you change things, here or in the other view, until you stop it. The marks at the foot are the transitions: click one to select it, and
  **Open in Transitions** to see it large.
- **Changing things in the Timeline:** a click always plays; only a drag on a handle changes something, and each is one step to undo. The bar under a
  transition moves it, its two ends make it longer or shorter, and the dashed line is where the bass changes hands. When a transition is made of parts, voice, music, bass
  and drums have a row each, with a line to drag. Stepping through the ways there does not start the music. Drag a song by its name to another place in the order. The
  selected transition's styles and **Fix** are above the picture. While the mix plays, a change is heard within a second or two, at the same place.
- **Play all** plays the mixtape from start to finish. A click anywhere on the strip plays from there, and a change to a join is heard as soon as it is
  ready. Space stops. It goes on when you go to another place. If a mix is still playing when you come here, Space stops that first.
- **Export audio** saves the mixtape as one file (WAV, 24-bit) in `Mixtapes`, in your Ableton samples folder, and shows it in
  Finder. It never replaces an earlier one: the next is called *2*. The same button stops it.
- **Ableton…**, beside it, writes the mixtape as a Live set: a track for each song, with the tempo, the fades, the filters and the echoes as Live's own,
  to be changed there. It says first how big the set will be and where it goes, and nothing is made until you press **Write the Live set**. A song with a
  join made of its parts is a group: the song where it plays whole, and its voice, music, bass and drums each on a track around the join, with their own fades and filters. A
  join that is stretched by more than 4% sounds a little different in Live: those are listed, and the muted track **As heard** has how they sound here. Solo it to compare. The set goes into `Mixtapes`, in a folder of its own, and Finder shows it. It never replaces an earlier one: the next is called *2*. The button shows how far it is
  and stops it; you can go on working and listening. In Live, a song you move takes its clips and fades along, but the tempo stays where it is. What you change
  in Live doesn't come back here.
- **Beat 1:** joins line songs up by the first beat of the bar, and the app sometimes has it on the wrong beat. **Beat 1**, on a
  song's row and under its tempo and key at the picture, plays a few seconds with a click on every beat and a higher one on beat 1. If that
  isn't where you count one, **Earlier** and **Later** move it; **That's right** keeps it for the song, in every Mixtape. Songs the
  app isn't sure of get a quiet **Check beat 1** in the first minutes, and the count at the top walks through them.
- **Set the beat…** is on a song's row when no steady beat was found in it. [Set it](#set-the-beat), and joins line the song up like any other. Without one, it is faded over.
- **These two don't suit each other**, under **Fix**, keeps two songs apart. The next order you ask for won't put them together. The name's
  menu lists the pairs, and **Let them meet** undoes one.
- **Tempo:** each song keeps its own. Around a join both move to a tempo between the two over 8 bars, and back. A song may also be
  shifted a semitone (more, if **Key ±** under **Weave** says so) where that undoes a clash, shown as *+1*.
- **Keys:** Up and Down walk the joins, Space plays or stops, Left and Right move the join (⇧ changes its length; in the Timeline they move the
  line by a bar, ⇧ by eight, and + − 0 go closer, further and back to the whole mix), ⌘Z and ⇧⌘Z undo
  and redo, ⌘S saves, R records your moves.
- **Copy as text**, at the top where there is room and always in the menu beside the name, copies the running order. What isn't saved survives a reload, marked *Unsaved*.

What comes next is in the [plan](plans/mixtape.md) and its [transition styles](plans/mixtape-transitions.md).

## Chords

**Chords**, under an open sample's waveform, suggests progressions for a sample and plays them on a pad with a keyboard display.

- Chords are scored on how much of the sample's notes they contain; progressions favor good movement and smooth voice
  leading, flavored by mood (soulful → 7ths and 9ths, dark → minor 9ths, ethereal → sus and add9).
- If the sample has its own changes: *follows* enriches them, *reharmonized* substitutes.
- **A surprise**, last in the list when there is one, has a single chord from outside the key, where that chord contains
  the note the sample is mostly holding. Elsewhere, a chord from outside the key counts for less when a held note sits
  a semitone from one of its outside notes.
- **The key** is the one on file, unless the sample clearly sounds in another (filed as major and played in minor, or the
  whole song's key on a clip that has moved elsewhere). The suggestions then follow what is heard; the file keeps its key.
- **Bass:** held roots, root–fifth, 8ths, syncopated, or walking.
- Save one as a **MIDI clip** (chords and bass on separate tracks), or **Add to sketch**: the pad and the bass become new
  samples beside this one.

## Chop

**Chop**, under an open sample's waveform, slices a sample at its syllables or notes onto keys (`1–4 · Q–R · A–F · Z–V`), and lights each part of
the waveform as it plays. Play them, **Record** a quantized 1–4 bar pattern, **Save as new sample**, or send the **Chops
to Drum Rack**.

## Drum Racks from songs

In **View**, **Songs**, **Drum Rack** next to a song, album or artist opens its drum hits as a playable rack. Drop the pads you don't want and export
an Ableton Drum Rack (`.adg`).

## Drum check

**On hold:** the check failed a listening test (it called obvious snares and toms clean kicks), so it is switched
off. Mining doesn't run it and `drumcheck --apply` refuses; the dry run, `--undo` and the review queue still work. See
[docs/plans/drum-check.md](plans/drum-check.md). What follows describes the check as built.

Drum one-shots are labeled by which separated drum pieces strike, and that often goes wrong: a "Kick" that is a
conga, a "Shaker" that is a kick, a kick with a cymbal ringing over it filed as a plain kick. The drum check listens
to each hit and compares it with its subtype:

- **Kick:** most of the energy under 150 Hz. A hit filed as something else with three quarters of its energy down
  there and nothing ringing above it is a kick alone.
- **Cymbal:** energy above 5 kHz still ringing 120-500 ms after the hit. A kick or snare with one becomes
  **Kick + Cymbal** or **Snare + Cymbal**; a closed hat that rings is an open hat. Tambourines ring too, so **Shaker &
  Tamb** is left alone.
- **Not a drum:** a low note that holds, without a kick's falling pitch, is bass in the drum stem.
- When the sound rules out the filed piece, the drum classifier learned from your labels (below) names what it is, if
  it clearly favors one piece that fits the sound.

Each hit comes out **clean**, **combo** (another piece is there too), **wrong** (it's something else) or
**borderline**. Only clear cases move; borderline ones stay where they are and wait for you. Hits you moved yourself
are never touched, and a hit you labeled goes where your label says.

- **Review:** **Import** (*Running now*) shows how many hits wait for review, linking to `/drumlabel?queue=review`.
  Each plays with the reason it was flagged. Mark every piece you hear and press Enter: the hit is filed under the
  subtype your label names, and the label also trains the classifier. **Not sure** or **Not a drum** leaves it
  where it is.
- **Mining** runs the check on every new hit: clear failures are filed right, borderline ones join the review queue,
  and held bass notes are dropped.
- **Your library:** `digitalcrate drumcheck` is a dry run. It writes nothing and prints, per subtype, how many hits are
  clean, would move and where, and would be flagged, with examples. `--out FILE` saves every verdict.
  `drumcheck --apply` sends the moves and flags to the running app, which makes them as it makes your own moves
  (files into their new folders, favorites, collections and sketches following). It won't while a job is running.
- **Undo:** `digitalcrate drumcheck --undo` puts back every hit the check moved, each with its old subtype, folder and
  category override as before. A hit you've moved again since stays where you put it.
- **Drum labels:** `/drumlabel` without the queue is the original labeling round, a stratified handful of hits. The
  check was tuned against those labels: it agrees with them on the whole set of pieces in 37% of hits, against 24%
  for the filed subtypes, and it gets more right on every piece. See [docs/plans/drum-check.md](plans/drum-check.md).

## Search

Click the search: it offers four ways, and says what each one does.

- **Words:** every word must match, in any order: artist, title, mood, instrument, category, genre, sung words or an id.
- **By sound:** describe it ("dusty piano chords, melancholy, -drums"); commas mean AND, `-word` pushes away.
- **Feels like:** a YouTube link, a file, or "artist – title"; finds what feels like it. Nothing is sampled from it.
- **Fits my track:** drop in a bounce of your own song; samples are ranked by key distance, loop stretch and sound,
  each saying why. One click adopts its key and tempo. The file is analyzed and deleted, never stored or sent.
- **The map** (**View**, **Map**): every sample laid out by sound; what is under the pointer plays. New samples are put
  among their likes at once. The whole map is laid out again now and then, in the background, when nothing plays.
- **Lyrics:** Whisper transcribes vocal samples; search them, or filter by **Words**.

## Editing

- **Editor:** trims, stretch, pitch (clean or **tape**), Tone, fades, reverse, and **Tune to** a key. The less used parts
  open from a line under the waveform; **Reset** starts again.
- **Selecting part of a sample:** drag on the waveform. Bar lines are counted from where the selection starts (the line
  marked 2 is two bars on), and the length sticks at whole bars (1, 2, 3…) of the sample's
  tempo, or the project's; hold ⌥ to move freely, or untick *stick to bars*. The same goes for trimming a sketchpad
  lane. The fade knobs sit on the selection's top corners; the waveform under a fade stays visible, faintly.
- **Loops:** with *loop* on, the crossfade blends the selection's end into the audio that leads into its start (the
  shaded lead-in before the selection). The saved file is exactly the selection's length and starts clean, so it
  loops seamlessly and still plays right from the top. The settings an edit was saved with are kept with it.
- **Drums:** Punch, Decay, Drive and Low cut; pitch defaults to tape.
- **Your plugins:** any installed AU or VST3 effect, with its controls.
- **Suggested edits:** a dozen candidate edits are rendered and judged by your taste model; you get the best three
  (different kinds) plus a wildcard. Rate them 👍/👎 (optionally *too much*, *too subtle*, *sounds processed*,
  *wrong mood*) and it learns which moves you like, and how strong. They're worked out in the background when the
  editor opens.
- **Variations:** generative reworks chosen by what you've liked.

## Taste

- Learns from what you keep and hide, collections and what you've heard, and from the stems you keep or throw out in Studio.
- **How recommendations work:** one shared taste model ranks "for you", the crate, discover, sets, Fits my track,
  drum kits, Studio's one-shots and pads, the edit suggestions' judge, and adds its say to the Studio dice.
  - It is a Bayesian model of the sound you like (CLAP embeddings, with a smooth nonlinear term), the sample's type
    and measurements, and each song's and artist's own lift, shrunk by how much songs differ.
  - A favorite counts yes; a sample you heard and didn't star counts no; one you never heard counts nothing. A stem
    you kept in Studio is evidence about the same taste, weighted by how far Studio choices follow it.
  - It knows how sure it is: **discover** is a draw from that uncertainty, so a sound it hasn't seen you rate gets a
    fair chance.
  - It refits in the background (10-15 s) after you rate or listen, never while a mix plays; meanwhile the previous fit serves, so **why
    this** and the Taste page can lag a fresh rating by a few seconds.
  - **Today's vibe** still uses the earlier model, which weighs recent listening.
- **The switch:** in **Settings**, **Taste**, under *Which model deals*:
  - `samples` is **new** (the shared model) or **old** (the earlier blend).
  - `mix` is **new** (guesses + taste), **w0** (the guesses alone) or **old** (the weights learned before, which
    measured no better than chance).
  - `fit` (one-shots and pads) is **new** (the sample's notes against each bar's chords and the key) or **old** (the
    sample's chroma against the bars').
  - `stemfit` (stem parts) is **new** (half each bar's chord, half the notes its bars play), **chords** (each bar's
    chord alone) or **old** (the bars' chroma, pitched stem tracks only).
  - Saved in `_data/reco/settings.json`.
- **What is logged:** every Studio deal is an impression (what else was on offer, each one's chance, the model that
  dealt it); what became of each part (replaced, kept, saved, rated…) is an outcome. The "for you" and discover
  rankings the page is served are logged too, once per ranking (the top 50 with their scores and the model). This is
  what lets a later model be tested against how the current one dealt.
- **Why this** (Details, on any sample): its rank, what drove it (the model, closeness to a like, its song), what pulled it
  up or down, and the liked samples it's closest to.
- **Taste** (in **Settings**): honest held-out accuracy over time for the model in use, *How well each recommender predicts
  you* (every surface's latest harness result: the model in use, the one it replaced, the interval, or "too little
  data"; **Measure again** runs every task in the background), what it has learned in words (still read from the
  earlier model, and labeled so), where it's wrong, and which samples would teach it most.
- **`digitalcrate reco eval`** measures every recommender on held-out data, read-only: by song, forward in time, by
  sample. `--task mashup_part`, `--quick`, `--show` (the last results). `digitalcrate reco log` lists what is logged.
  Results go to `_data/reco/runs/`.
- **Your styles:** songs are tagged with 400 Discogs styles from their audio; the ones behind your likes guide
  **Scout** and suggest new artists via ListenBrainz.

## Scout

In **Import**. Finds new music to sample on YouTube. Nothing enters the library until you press **Add source**.

- **Listen for** **Voice**, **Pads and textures**, or **Your styles**. It listens to a minute of each result (the
  middle of long videos) and scores it for that. Playlists, DJ mixes and music videos are skipped.
- Finds are **grouped by search** and ranked within their kind. The times on each play its three best moments; the title opens
  YouTube at the best one.
- **More like this** on a good find listens through its channel and searches built from its title and artist, with titles
  that promise what you're after ("acapella", "drone") first.
- **Add source** downloads it and prepares it for every tool, or cuts samples only, as chosen above the finds ([Importing](#importing)). An acapella or a drone without a steady
  4/4 gives samples but is left out of Studio.
- Dismissing one and **Add source** both teach the ranking: closer to what you added, further from what you dismissed.
- **Dig deeper** repeats a search further down YouTube's results.
- The daily run deletes the previews of finds over 14 days old that you skipped or added (or that were filtered out);
  finds still waiting keep theirs.
- **Daily finds:** once a day while the app is open, it runs up to three searches by itself (more like your latest
  add, your best search again, one you haven't tried) and shows the results at the top. **Daily finds** turns it off.

## Organizing

- **Collections** (in **Sketches**; add from an open sample's Send): named sets of samples for a project, also kept as folders of links in `Collections/`.
- **Sets** (in **Sketches**): your kept samples grouped into sets of 3–6 that all fit together, each with what would complete it.
- **The project's key and tempo** (in the tray, or from Live with **Link**): with **In key** on, previews, the sketchpad and
  exports conform to them.

## Mining and sources

- **Import** has a line for each way in: **A link, a file or a folder**; **Your music folder**, which mines more of your own
  songs (*Breadth*, new artists across genres; *Most promising*; or *Like my kept samples*) with a preview first; and
  **Scout**. Below them, **Running now**, **Library analysis** (whole-library passes: styles, lyrics, credits) and
  **Past runs**.
- **First run:** the app asks for your folders, mines a first batch, and opens the library. **Settings**, **Folders** changes
  them later; **Turn DigitalCrate off** is there too.
- **Sample credits:** songs MusicBrainz lists as sample-based are skipped. If MusicBrainz can't be reached, the
  song is tried again next time rather than marked as checked.
- **Long songs:** a song over 60 minutes is skipped as *too long*.
- **Mining again** (`--reprocess`) keeps a song's old samples until its new ones are written; a run that stops halfway
  leaves them as they were.
- **Keys:** a sample is filed in the key of the chords its song plays around it, or the song's key when those aren't clear.
  Samples mined before December 2026 took their key from their own sound, overtones and all, which was often a fifth too
  high. `digitalcrate keycheck` lists those that both the song's chords and the sample's own notes say are wrong, `--apply` makes a backup and corrects them, `--undo` puts them back.
  It leaves your edits and file names alone, and any sample a saved sketch, mix, layer or beat uses, so those sound as saved.
- **Backups:** `digitalcrate backup --install` saves ratings, favorites, sketches, edits and config nightly (14 kept);
  `--restore FILE` puts one back. A night that was missed (the Mac off, the drive away) is made up for while the app is
  open, and the page says so when the last backup is more than 3 days old. A damaged database is never backed up over
  the good copies.
- **When something goes wrong on the page** a short message says so, and the details go to `_data/page_errors.log` in
  your library. It stays on your Mac; send it along with a bug report. It can name the songs you had open.

## Export

**Filters**, **Export N listed** exports what the list shows, and **Sketches** exports a kit, a set or a collection: to
`Ableton User Library/Samples/DigitalCrate/…` with an `_info.csv`, optionally conformed to a key and tempo, with
MIDI for tonal samples and a Drum Rack (drum hits start on the hit; the first 92 samples). Samples with a sustain loop
get it baked in, stored in the WAV (the `smpl` chunk most samplers read), and a Simpler preset (`.adv`) next to them
that holds on the loop while a key is down. From the CLI:
`digitalcrate export --favorites --rack --key Fm --bpm 124`.

## Check a mix

**Check a mix** (at the right of the top bar) measures a finished mix and says, in plain words, whether it is
ready to release and what to do if not. It doesn't change the audio: it tells you which devices to put on Live's Main
track.

- **What to check:** drop a bounce on the page, choose the file, or paste its path (WAV, AIFF, FLAC; an MP3 works
  but its peaks are a little off). In Studio, **record and check** plays the mix and records 30 s to 2 min
  of the mixer's output (after MASTER when it is on); that is a sketch of the finished track, so check the Live
  bounce before release.
- **The answer first:** one line such as "Ready to release with +2.0 dB of gain", or what to fix. Below it, a card
  per topic, each with its number, a verdict (**Fine**, **Worth a look**, **Fix**), why it matters and what to do;
  **How to do it in Live** opens the steps.
- **What it measures:**
  - *Loudness* (integrated, LUFS, as streaming services measure it). Spotify and YouTube play music at about
    -14 LUFS, Apple Music at -16. A quiet mix with room under its peaks is told how much gain to add with no limiter;
    a quiet, dynamic piece whose peaks are already high is told to stay as it is rather than be limited up to -14.
    A loud master is told it will be turned down, so nothing is gained by pushing it.
  - *True peak* (dBTP, between the samples): -1 dBTP or lower, so encoding to MP3 or AAC doesn't clip.
  - *Clipping:* flat tops in the waveform, which a limiter can't undo.
  - *Dynamics:* the loudness range (LU) and how far the peaks stand above the average. Very even but not squashed
    means "add no compression".
  - *Low end in mono* (below 120 Hz) and the *stereo* width overall, for phones, small speakers, clubs and vinyl.
  - *DC offset*, *tone* (described, not judged, without a reference), *the start* and *the ending* (a cut-off end,
    too little or too much silence, the length of the fade) and *delivery* (format and bit depth).
- **Charts:** short-term loudness over the whole track, with -14 and your average marked; and the band balance, the
  share of the energy in each octave. Hover either for the values.
- **On the Main track in Live:** the devices in order (Utility for Bass Mono or DC, an optional EQ Eight, Utility for
  the gain, a Limiter at -1 dB with True Peak on), then bounce and check the bounce here.
- **References (optional):** add released tracks you'd like yours to sit beside, by path or by dropping them on the
  reference box. Their loudness, peaks, range, width and band shares appear in a table next to yours, their balance
  in the chart, and a few cards compare the two. They are only measured: never copied, never kept, and a dropped one
  is forgotten when the page closes. The advice still aims at the streaming targets, not at a reference's loudness.

## Keyboard and MIDI

- ↓/↑ (J/K) move through the list with a preview (P toggles it), Enter edits, F keeps, X hides, C puts in a collection,
  A adds to the sketch, / searches, ? lists everything.
- **Esc** closes what is on top, one thing a press: a menu or an explanation, then an open dialog, then a track's editor. An export
  being written keeps its dialog open until it is done.
- **MIDI controller** (in **Settings**): map play, next, keep, hide and the chop pads (*learn*, then the pad). Chrome, Edge or Firefox.
  Under **Mixtape** there, each control of a transition learns a knob or fader (turn it a little), and **Record** a pad or button. One knob may
  have several controls, as a kind has only some of them: the same four faders for *EQ blend* and for the four parts.
- **Vocal Chopper:** with a Vocal Chopper selected in Studio, **A W S E D F T G Y H U J K O L P ;** play its chops from
  C3 up (Live's computer keyboard: **Z X** octave, **C V** velocity), MIDI notes from C3 (60) up play them too, and
  pitch bend and the mod wheel turn its wheel. **⌘A** over its waveform selects every chop.
- **Sample Chops:** with a Sample Chops track selected in Studio, **1 2 3 4 · Q W E R · A S D F · Z X C V** play its
  sixteen chops, top row first. With **Record** on, what you play is written into its lane.

## How it works

```mermaid
flowchart LR
  A[Your music] -->|scan| DB[(SQLite)]
  A -->|scout: CLAP on snippets| R[ranking]
  R --> P
  subgraph P[process / drums, per track]
    direction TB
    d[tempo · beats · key] --> s{drums or bass?}
    s -->|yes| sep[Demucs / RoFormer stems]
    s -->|no| raw[original mix]
    sep --> cut[phrases · chops · loops · one-shots]
    raw --> cut
    cut --> q[cleanliness · CLAP · key · note]
  end
  P --> DB --> B[build: moods · compatibility · kits] --> L[SampleLibrary/ + Browser.html]
  DB --> S[serve: search · conform · sketchpad · chords · racks]
```

- **Mining:** Essentia (tempo, key) and Beat This! (beats, downbeats). Stems (Demucs, MelBand RoFormer) only when drums
  or bass are present. Candidates are scored 0–1 for cleanliness; ≥ 0.40 is kept.
- **Drums:** Demucs drums → MDX23C DrumSep → one-shots, combinations and 1/2/4-bar loops.
- **Source policy:** producers known for building on samples are reference only, never sampled; hip-hop is
  vocals only. Extend it in `digitalcrate.toml`.
- **Compatibility:** harmony (Camelot + chroma) × tempo × role and sound. Bars you keep while a mix plays have no chroma
  until nothing plays and they are measured; until then their harmony is told by the key alone. What goes well with them is
  listed on their page from then on, too.
- **Taste:** a hierarchical Bayesian logistic regression (Laplace posterior) on CLAP principal directions, a
  Gaussian-process term through 400 landmark sounds, the sample's metadata, and song and artist random effects, with
  every prior's strength set by the evidence and the probabilities calibrated. Studio choices enter with their own
  offset and a learned trust. See [docs/plans/recommend.md](plans/recommend.md).
- **Conforming:** the smallest pitch shift to the key; Signalsmith Stretch or tape-style Re-Pitch, picked in blind
  listening tests.
- **Chords:** basic-pitch notes + chroma, mood-colored vocabulary, beam search with voice-leading terms.
- **Groove:** onsets from each prepared song's drums stem (librosa at 5.8 ms, set back to the attack), laid on the
  song's bar lines in sixteenths, less how far its beats lag its hits (its *lag*, 10–17 ms on the songs measured, so
  a straight song reads straight); the median offset of each of the sixteen slots is the song's groove, and the
  median of the odd ones its swing. A part is bent to the target by one Signalsmith Stretch stream over the whole
  loop (the engine the tempo fit already uses, its state carried through the map as Live's Complex mode carries a
  clip through its warp markers): every hit of the bar is a point of the map, placed on its 16th, the stretch
  between hits spread evenly; nothing is cut or restarted. The stream is a small C++ shim round the vendored
  header, built once with clang++ into the library's build folder.
- **Sustain loops:** inside the steady part of a sound, the loop end's waveform is matched against every earlier
  position (normalized cross-correlation), checked for level and timbre, and the seam's spectral jump is measured;
  a short crossfade is baked in when needed. About 55% of sustained samples loop cleanly.
- **Separation grain:** a sample cut from a stem is compared with the original mix at the same spot; a separation
  mask that flickers from frame to frame between 1 and 8 kHz is the watery "musical noise" separators leave. Grainy
  cuts are tagged and rank lower, and `grain --recut` cuts them again with Demucs's fine-tuned model (`htdemucs_ft`,
  which mining now uses: far less grainy in blind listening) in place, keeping favorites and sketches pointing at
  them.
- **Takes:** samples of one song that don't overlap and are of similar length group when they are the same drum
  type and close in sound (drums), share at least half their sung words (vocals), or (keys, strings, pads and
  melodies, as one family) sound nearly alike and play the same notes, or play the same notes with a similar sound
  and the same loudness shape over time: the same figure again in a changed arrangement.
- **Pads:** chords from [madmom](https://github.com/CPJKU/madmom)'s deep-chroma chord recognizer. A pad holds at
  most 2 distinct chords, with its chroma close to its average throughout and a steady level. Mining also looks for
  pads on purpose: stretches of the instrument stem that hold 1–2 chords, cut into 2, 4 or 8 bars starting on the
  chord change (or 6–12 s without a steady tempo).
- **Song sections:** [All-In-One](https://github.com/mir-aidj/all-in-one) (optional), with its neighborhood
  attention reimplemented in plain PyTorch so it needs no compiled NATTEN. Mining reuses its stems (about 5 s a song);
  exposed sections get a small bonus and loops avoid crossing a section change.

## Command line

```text
scan [--root DIR]                  catalog the music folder
scout                              rank tracks for sample-worthy material
process [filters]                  --artist A --match S --genre G --all --top N [--for vocals|pads|rnb]
                                   --drum-only --reprocess --mashup --words --build --everything --samples-only
drums --top N                      mine percussion
build                              moods, compatibility, kits, folder views, Browser.html
serve [--port 8765] · open · app   the app
firstrun [--mine N]                what the setup page runs
status                             how many tracks are in each state
trash [--empty]                    deleted samples
taste                              how well the taste model predicts you (reco eval --task sample_taste --quick)
reco eval [--task T] [--quick]     every recommender on held-out data (read-only); reco eval --show, reco log
ingest URL|FILE|FOLDER …           add sources and prepare them for every tool (--samples-only: just cut samples)
ready [--list] [--limit N]         bring songs imported before up to date: whatever a tool still needs of them
export --favorites|--kit K|--ids … [--rack] [--key Fm --bpm 124]
backup [--install] [--restore ZIP]
ytscout "query" [--mode voice|pads|guided]   also --more VIDEO_ID, --auto (the daily finds)
styles · lyrics · credits          whole-library passes
notes [--limit N]                  measure one-shots' and pads' notes and tuning, for Studio's harmony fit
policy                             apply the source policy to every track
loops [--redo]                     find sustain loops in pads, drones and held chords
pads [--redo] [--no-move]          label chords of sustained samples; move non-pads to Strings & Orchestral
drumcheck [--out F] [--apply] [--undo]   check drum one-shots against their sound (dry run by default)
filecheck [--out F] [--apply] [--undo]   find misfiled genres and voices (dry run by default)
keycheck [--apply] [--undo]         samples filed in a key their song isn't playing; a dry run unless --apply
pads --mine [--limit N]            look at mined songs again for pads only (adds, removes nothing)
grain [--recut]                    score stem samples for separation grain; --recut: cut grainy ones again
stems [--random N] [--limit N]     prepare songs for Studio (favorites' sources + N random, 40 by default)
stems --new-artists · FOLDER …     songs by artists Studio lacks; every mined song under these folders
stems --tops-only · --chords-only  Tops, or chords and keys, for songs already prepared
stems --groove-only                onsets and groove (swing), for songs already prepared
sections [--limit N]               song sections (needs All-In-One)
reloop [--fix]                     re-cut older loops onto downbeats
```

### Filing check

`digitalcrate filecheck` looks for songs in the wrong genre family and instruments filed as voices. It is a dry run: it
writes nothing, and prints counts, examples and three lists to look at yourself. `--out FILE` saves everything.

- **Genres:** songs mined after the last `digitalcrate styles` have no styles, so an untagged song had nothing to say
  what it is. `--apply` tags them; the page's families change with the next `digitalcrate build`.
- **Voices:** songs without drums are mined without separation, and a solo violin, harpsichord or flute could pass for
  a singer. `--apply` moves the clear ones to the folder of the instrument they sound like. Favorites, collections,
  sketches, saved mixes, layers and beats follow the file.
- **Left alone:** samples you moved, artists in `[genres]`, and clips with sung words in them.
- **Undo:** `filecheck --undo` puts back everything it changed. A clip you've moved again since stays where you put it.
- **Only listed:** artists whose tags and sound disagree, clips in instrument folders that may be voices, and
  instruments that may have ended up in a separated song's vocals. The check isn't reliable enough there to move them.

Close the app before `--apply` or `--undo`, and run `digitalcrate build` after. Neither runs while a job does. See
[docs/plans/file-check.md](plans/file-check.md) for the measurements.

## The library on disk

```
SampleLibrary/
  Vocals/ · Vocal Atmospheres/ · Pads & Atmospheres/ · Strings & Orchestral/ · Chords & Keys/
  Melodies & Leads/ · Textures & Field/ · Bass & Sub/ · Percussion/      split by subtype
  Edits/ · Favorites/ · Collections/ · Kits/ · _By Key/ · _By Tempo/
  _Reference/ (never exported) · _data/ (database, trash)
```

File names carry what Ableton's search needs: `VoxChop_05A-Cm-Ab_136bpm_Artist-Title_1m42s_ae127b.wav`. Add the folder
in Live under *Places → Add Folder…*.

## Configuration

Setup saves folders to `~/.config/digitalcrate/digitalcrate.toml`; a `digitalcrate.toml` in the repo (see
`digitalcrate.example.toml`) or `DIGITALCRATE_MUSIC` / `DIGITALCRATE_LIBRARY` / `DIGITALCRATE_ABLETON_SAMPLES` override
it. A `[genres]` table (`"Artist" = "Folk"`) fixes wrong genre tags. A song's family comes from that table, then its tag,
then the artist's other tags, then the styles heard in its audio (tagged as songs are mined); with none of these it is
*Other*. Studio's render cache (`_data/stems/cache`) is kept under 6 GB, least
recently used files deleted first and made again when needed: `render_cache_gb` in the config file or
`DIGITALCRATE_RENDER_CACHE_GB` changes it (`DIGITALCRATE_RENDER_CACHE_GB=0`: no cap). Thresholds: `digitalcrate/config.py`. Models:
[`models/README.md`](../models/README.md). `tools/pictures.py` takes the README's pictures, from a copy
of a library of freely licensed songs. `tools/perf.py` times page load, every tab and opening a saved mix; run it against a mirror of your
library (`perf.py mirror`, then `perf.py serve`), which reads your audio but can't write to the library.

Jobs the app starts run below it: library passes at the lowest CPU and disk priority, ingest and scouting a step
higher, mining runs just under the app, so playing and browsing stay quick while they work. One heavy job (mining,
ingest, scouting) and one library pass run at a time; others wait their turn.
