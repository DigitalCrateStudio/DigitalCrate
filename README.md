# DigitalCrate

<img src="digitalcrate/static/icon.png" alt="DigitalCrate icon" width="140" align="right">

[![tests](https://github.com/DigitalCrateStudio/DigitalCrate/actions/workflows/tests.yml/badge.svg)](https://github.com/DigitalCrateStudio/DigitalCrate/actions/workflows/tests.yml)

**Turn your record collection into a playable sample library.** DigitalCrate listens to the music you own, cuts out the
clean moments (exposed vocals, pads, chords, textures, drum hits), tags them by key, tempo, instrument and mood, and
gives you a studio to find, combine and shape them before they go into Ableton Live.

https://github.com/user-attachments/assets/6406cee2-f2c2-48e7-9744-504504cb812e

- **Mine** vocals, pads, chords, melodies, textures and drums from your own music.
- **Find** sounds by category, key or mood, by describing them, or by what fits a track you're making.
- **Combine** them in a sketchpad that keeps everything in key and on the grid, or build a track from the stems of
  different songs in Mashup.
- **Mix** whole songs in Mixtape: an order that fits, and transitions you can hear and shape.
- **Export** to Ableton: organized folders, stems, MIDI, Drum Racks and Live sets with editable devices.
- **Learn your taste** from stars, skips and listening, and rank what you haven't heard yet.

## Install

Mac with Apple Silicon. Paste into Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/DigitalCrateStudio/DigitalCrate/main/install.sh | bash
```

This installs the latest release of **DigitalCrate** in Applications. Run the command again to update. To follow
the newest code instead of releases, put `DIGITALCRATE_CHANNEL=main` before `bash`.

<details>
<summary>Install by hand / command line</summary>

```bash
git clone https://github.com/DigitalCrateStudio/DigitalCrate.git digitalcrate && cd digitalcrate
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python --no-deps -r requirements.lock
uv pip install --python .venv/bin/python --no-deps -e .
cp digitalcrate.example.toml digitalcrate.toml      # your music folder, where the library goes

source .venv/bin/activate
digitalcrate scan && digitalcrate scout             # catalog, then rank tracks
digitalcrate process --top 200                      # mine the 200 most promising
digitalcrate build && digitalcrate serve            # → http://localhost:8765
```

`--no-deps` is deliberate: one dependency pins a version that no longer installs. The first run downloads about 5 GB of
models.
</details>

## A first session

1. **Point it at your music.** The first time you open it, DigitalCrate asks for your music folder and how big a
   first batch to mine (10, 25 or 60 songs, about 40 minutes to 4 hours). It listens to a few hundred of your songs,
   mines the most promising, and opens the library.
2. **Listen.** In **Library**, pick a category such as Vocals or Pads and click a row. **↓** and **↑** preview as you
   move. **F** keeps a sample, **X** hides it. A dozen of these give the taste model something to rank by.
3. **Follow a lead.** An open sample lists what **Goes well with** it: click one to hear the pair. **Details**, **Why
   this** says why it was recommended.
4. **Sketch.** Press **A** to add samples to the **Sketch** at the foot of the window, or open a ready-made kit from
   **Sketches**. They play in one key and tempo. **Open in Live** writes the sketch as a Live set.
5. **Take one to Live.** Drag a row into Live by the grip at its left edge.
6. **Try Mashup.** The songs you import are ready for it. Open **Mashup**, deal parts with the die, keep a mix with
   **+ Snapshot**, and write it out with **Ableton…**.
7. **Make a Mixtape.** Open **Mixtape**, add a few songs, press **Suggest an order**, then **Play all**.

**How it works**, where the app shows it, explains a feature in place.

## Features

### Browse

![A sample open beside the list, with its tools and what goes well with it](docs/img/library.png)

- One window with four places: **Library**, **Sketches**, **Mashup** and **Mixtape**. What plays goes on playing as you
  move between them, with **Stop** at the top.
- Categories for vocals, pads, strings, chords, melodies, textures, bass and drums, and three more ways to
  view the library: **Songs** (artist, album, song), a daily **Crate** and a **Map** of every sample by sound.
- **Keep** and **Hide** both teach the taste model.
- **Pads** hold one or two chords and loop seamlessly; **Playable** turns one into a Simpler instrument tuned to
  its chord, with its chords as MIDI.
- **Goes well with** lists samples that fit by key, tempo and sound; a click plays the pair together.
- **Takes** groups a sound that comes round again in its song. **Recent actions** (in **Settings**) undoes a keep, a hide,
  a move or a delete.
- Arrow keys preview as you move; drag a row into Live by the grip at its left edge (⌥-drag for Finder).

### Sketchpad

![A sketch with two loops and a drum lane](docs/img/sketch.png)

- Layer up to 8 samples, all conformed to the project key and tempo.
- Trim, fade, loop, solo and mix each lane; match a loop's tempo or re-align it to the beat.
- Lay out sections (`AABA`) and choose which lanes play in each.
- Export as a bounce, stems, or an Ableton Live set. Full undo; ready-made **kits** to start from.

### Drum lane

- A 16-step sequencer for mined drum hits: velocity, flams, swing, humanize, choke groups and round-robin takes.
- **Complete the kit** finds hits from different songs that sound recorded together. **Build a kit around this** starts
  from any one hit.
- **Slice into pads** cuts a drum loop into hits you can re-sequence.
- Export a Drum Rack plus a MIDI clip of the pattern.

### Mashup

![A mashup with four snapshots: drums, bass and keys from two songs, a pad, a Step Slicer and a Vocal Chopper](docs/img/mashup.png)

**Mashup** builds a track out of stems from different songs, all on one tempo and key. The die on each track deals a
part (drums, tops, bass, vocals or other) that fits what's playing, and learns from what you keep and throw out.

- **One-shot**, **pad** and **drum rack** tracks play library samples on a step grid.
- **Step Slicer** hops between loops from different songs, step by step. **Vocal Chopper** cuts sung phrases into whole
  words and plays them on keys, in the mix's key. **Sample Chops** puts sixteen chops of a song on sixteen keys, to play
  and record.
- **Variations** changes a pattern from loop to loop: chance, fills, repeats, and a looser, more human feel.
- **Explore** offers other ideas for a pattern, each with a name. Hear one in the mix before you keep it.
- **Master Groove** gives every part the feel of one track. **Shape**, **Pitch** and **FX** are one click away on every
  track; **Spatial FX** moves a part further away, slowly if you like.
- **Snapshots** keep a mix, and the **Play strip** blends from one to the next. **Layers** holds the parts you liked, for
  any mashup.

### Mixtape

![A transition in Mixtape, with the two songs lined up bar by bar and the kinds of transition beside them](docs/img/mixtape.png)

**Mixtape** puts whole songs you own in an order where each runs into the next.

- **Suggest an order** finds the smoothest one. **Other orders** lists more, each with how well it fits.
- **Transitions** come in 13 kinds, from a slow blend to one where voice, music, bass and drums change hands one by one.
  Move and stretch one on the picture, or step through its **takes**.
- **Do it by hand:** move the crossfader, filters and faders while it plays, and **Record** keeps your moves.
- **Timeline** shows the whole mix: click anywhere to play from there.

![The same mix in the Timeline](docs/img/timeline.png)

The guide has the detail on [Mashup](docs/guide.md#mashup) and [Mixtape](docs/guide.md#mixtape).

### Ableton sets

**Ableton…** writes a mashup as a Live set with a scene for each snapshot, or an arrangement that follows the play strip,
with Live's own devices set to match your effects. A mixtape gets a track for each song, with its tempo, fades, filters
and echoes to change in Live; **Export audio** saves it as one file.

### Check a mix

**Check a mix** measures a finished mix (loudness, peaks, dynamics, low end, stereo) and says in plain words whether it is
ready to release, and what to change in Live if not. It never changes your file.

### Chords

![Chord progressions that fit an organ loop](docs/img/chords.png)

- Progressions that fit any sample's notes, flavored by its mood, with a keyboard display.
- Basslines (roots, root–fifth, walking…) to go with them.
- Export as MIDI or render straight into the sketchpad.

### Chop and Drum Racks

![A vocal cut into sixteen chops, one on each key](docs/img/chop.png)

- **Chop** slices a sample onto keys; play it and record a quantized pattern.
- **Drum Rack**, next to any song, album or artist in **Songs**, opens its drums as a playable rack, exportable to Ableton.

### Search

- **By sound:** "dusty piano chords, melancholy, -drums".
- **Feels like…** a YouTube link or a song; finds samples with the same feel (nothing is sampled from it).
- **Fits my track:** drop in a bounce of your own song. Samples come back ranked by how far they'd need to be
  shifted and stretched and how well they match its sound, each saying why. Your file is analyzed and deleted.
- **Lyrics:** search through the transcribed words.

### Editing

- An editor for trims, stretch, pitch (clean or tape), fades, reverse and seamless loops, plus your own AU and VST3
  effects.
- **Suggested edits:** a dozen are rendered and scored by the taste model. You hear the best few and rate them.

### Taste

- Keep, Hide, replays, skips, listening time and the parts you keep in Mashup train one shared model. It ranks samples,
  kits and edits, and has a say in the Mashup dice.
- **Why this** shows what pushed a sample up or down. The **Taste** page (in **Settings**) reports how well the model
  predicts you and lists the samples that would teach it the most.

### Scout

- **Scout** (in **Import**) searches YouTube for new music to sample and listens to each result. It scores each one for raw
  singing, sustained pads, or your styles (400 Discogs styles, learned from the songs you like).
- **More like this** digs through a good find's channel. Dismissing a find and **Add source** both teach the ranking.
- Once a day it brings you a few new finds by itself.

### Mining and organizing

- **Import** takes a link, a file or a folder, or mines more of your music folder, with a preview: new artists, the most
  promising songs, or more like the samples you kept.
- **Clean sources:** songs that MusicBrainz lists as sample-based are skipped, so you're never re-sampling a sample.
- **Collections**, and **sets** of favorites that fit together.
- MIDI-controller mapping and nightly backups.

## Pipeline

Each track is analyzed for tempo, beats and key, split into stems when drums or bass are in the way, and cut into
phrases, chops, loops and one-shots. Each candidate is scored for how clean and exposed it is, and only the good ones
are kept. CLAP embeddings power search, the taste model and "goes well with"; everything runs locally.

The **[guide](docs/guide.md)** covers every feature, how it works, the command line and configuration.

## Limitations

- **macOS on Apple Silicon only.**
- Built for **Ableton Live 12** (Drum Racks and Live sets use its own templates).
- Separation is very good, not perfect: listen before you commit.
- Local and single-user.

## Tests

```bash
uv pip install --python .venv/bin/python -e ".[dev]"
pytest            # unit tests (seconds)
pytest --slow     # end to end on a synthetic track
pytest --ui       # the app in a real browser (once: playwright install chromium)
```

## Credits and license

Built on [Demucs](https://github.com/facebookresearch/demucs),
[audio-separator](https://github.com/nomadkaraoke/python-audio-separator),
[LAION CLAP](https://github.com/LAION-AI/CLAP), [Essentia](https://essentia.upf.edu), [librosa](https://librosa.org),
[Rubber Band](https://breakfastquay.com/rubberband/), [Signalsmith Stretch](https://signalsmith-audio.co.uk/code/stretch/),
[WORLD](https://github.com/mmorise/World), [OpenVPI vocoders](https://github.com/openvpi/vocoders),
[basic-pitch](https://github.com/spotify/basic-pitch), [aalink](https://github.com/artfwo/aalink),
[yt-dlp](https://github.com/yt-dlp/yt-dlp), [Parselmouth](https://github.com/YannickJadoul/Parselmouth),
[mlx-whisper](https://github.com/ml-explore/mlx-examples), [Beat This!](https://github.com/CPJKU/beat_this),
[Pedalboard](https://github.com/spotify/pedalboard), [MusicBrainz](https://musicbrainz.org) and
[ListenBrainz](https://listenbrainz.org). Model licenses: [`models/README.md`](models/README.md).

The songs in the pictures are freely licensed, and were cut up and remixed: [Ketsa](https://freemusicarchive.org/music/Ketsa/cc-by-free-to-use-for-anything/)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), [Tours](https://freemusicarchive.org/music/Tours/Enthusiast/Tours_-_Enthusiast/)
([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)), [HoliznaCC0](https://freemusicarchive.org/music/holiznacc0/public-domain-lofi/one-night-in-france-lofi-nostalgic-chill/)
(CC0) and two [Musopen](https://musopen.org) recordings (CC0 and public domain).

**License:** [AGPL-3.0](LICENSE) (Essentia is AGPL-3.0).
