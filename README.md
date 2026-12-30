# DigitalCrate

<img src="digitalcrate/static/icon.png" alt="DigitalCrate icon" width="140" align="right">

[![tests](https://github.com/DigitalCrateStudio/DigitalCrate/actions/workflows/tests.yml/badge.svg)](https://github.com/DigitalCrateStudio/DigitalCrate/actions/workflows/tests.yml)

**Turn your record collection into a playable sample library.** Find the clean moments in the music you own (exposed
vocals, pads, chords, textures, drum hits), combine them, and take them into Ableton Live.

https://github.com/user-attachments/assets/912a32d1-0390-4848-b3c8-fa9d306ffbb7

**[Try the mix in your browser](https://digitalcratestudio.github.io/DigitalCrate/)**. Bring in the voice, keys, bass and drums from four different songs. Then make your own beat.

- **Library:** browse samples cut from your own songs, sorted by type, key, tempo and mood.
- **Sketches:** put a few samples together in one key and tempo, and add drums.
- **Studio:** build mashups and whole tracks from the parts of different songs.
- **Mixtape:** mix whole songs, one into the next.
- **Ableton Live:** export any of it, and keep working on it there.

Your songs are analyzed on your own Mac, and the music files themselves are never changed.

## Install

You need a Mac with Apple Silicon. Paste this into Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/DigitalCrateStudio/DigitalCrate/main/install.sh | bash
```

You'll find **DigitalCrate** in the Applications folder of your home folder. To update, run the command again. If you'd
rather have the newest code than the latest release, put `DIGITALCRATE_CHANNEL=main` before `bash`.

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

## Your first session

1. **Choose your music.** When you first open the app, pick your music folder and the size of a first batch: 10, 25 or
   60 songs, which takes about 40 minutes to 4 hours. The songs most likely to have good samples come first.
2. **Listen.** In **Library**, pick a type such as Vocals or Pads and click a row. Move with **↓** and **↑**. Press **F**
   to keep a sample and **X** to hide it. After a dozen or so, the list starts to follow your taste.
3. **Find a match.** Open a sample and look under **Goes well with**. Click one to hear the two together.
4. **Make a sketch.** Press **A** to add samples to the **Sketch** at the foot of the window, or start from a kit in
   **Sketches**.
5. **Try Studio.** Open **Studio** and press the die on a track to try a part. Press **+ Snapshot** to keep a version you
   like.
6. **Make a Mixtape.** Open **Mixtape**, add a few songs, press **Suggest an order**, then **Play all**.
7. **Take it to Live.** Drag a sample into Live by the grip at its left edge, or press **Ableton…** to export a whole mix.

## Library

![A sample open beside the list, with its tools and what goes well with it](docs/img/library.png)

- Browse by type, by song and artist, or on a **Map** where similar sounds are close together. Look in the **Crate** for a
  new selection every day.
- Search by sound ("dusty piano chords, melancholy, -drums"), by the words sung, or with a song or YouTube link as an
  example.
- Drop in a bounce of your own track under **Fits my track**, and get samples ranked by how well they fit it.
- Trim, stretch, repitch, reverse or loop a sample, with your own AU and VST3 effects if you like.
- Cut a sample into chops and play them on the keys, or make a playable instrument from a pad.
- Find chords and basslines that fit a sample, and save them as MIDI.

| Chords for a loop | A vocal, chopped |
|---|---|
| ![Chord progressions that fit an organ loop](docs/img/chords.png) | ![A vocal cut into sixteen chops, one on each key](docs/img/chop.png) |

The more samples you keep and hide, the better the list matches your taste. Open **Why this** to see why a sample is near
the top.

## Sketches

![A sketch with two loops and a drum lane](docs/img/sketch.png)

- Layer up to 8 samples in one key and tempo. Trim, fade, loop, solo and mix each one.
- Set up sections, such as AABA, and choose what plays in each.
- Program drums from your own songs in the 16-step drum lane, with swing, flams and a human touch. Use **Complete the
  kit** to find hits that sound recorded together.

<a id="mashup"></a>

## Studio

![A mix in Studio with four snapshots: drums, bass and keys from two songs, a pad, a Step Slicer and a Vocal Chopper](docs/img/studio.png)

- **Try parts.** Press the die on a track to hear drums, bass, vocals or other parts that fit what's playing. Keep what you
  like, and the next ones will be closer to your taste.
- **Add instruments:**
  - **Step Slicer:** jump between loops from different songs, a step at a time.
  - **Vocal Chopper:** play whole words from several singers, on notes that fit the chords.
  - **Sample Chops:** play sixteen bars of a song on sixteen keys, record it, and move chops to other notes.
  - **One-shots, pads and drum racks:** place samples from your library on a step grid.
- **Make patterns change.** In **Variations**, give a note a chance, or play it only on some loops. In **Explore**, try other
  ideas for your pattern before you keep one.
- **Shape the sound.** Open **Shape**, **Pitch** or **FX** on any track, with an EQ, delay, reverb and Spatial FX. Set a
  **Master Groove** to give every track the feel of one of them.
- **Put it in order.** Keep versions as **Snapshots**, and blend from one to the next in the **Play strip**.
- **Keep what you just heard.** Press **Keep the last bars** to save it as a sample.
- **Use any song.** If no beat was found in a song, press **Set the beat…** and tap along. If it has none, drag over a stretch
  and use it as a loop.

## Mixtape

![A transition in Mixtape, with the two songs lined up bar by bar and the kinds of transition beside them](docs/img/mixtape.png)

- Start with **Suggest an order**, or compare **Other orders** and how well each one fits.
- Pick from 14 kinds of transition, from a slow blend to **One part at a time**, where drums, bass, music and voice change one
  after another. Drag it longer, or try another take.
- Move the crossfader, filters and faders by hand while it plays, and record it.
- See the whole mix in the **Timeline**, and click anywhere to play from there.

![The same mix in the Timeline](docs/img/timeline.png)

## Ableton Live

- Open a mix from **Studio** in Live with a scene for each snapshot, or as an arrangement that follows the play strip. Most effects
  are set up with Live's own devices, so you can keep changing them.
- Open a **Mixtape** in Live with one track per song, and edit its tempo, fades, filters and echoes. For one finished file,
  use **Export audio**.
- Export samples as folders, stems, MIDI or Drum Racks.

Before you release a track, open **Check a mix** to see its loudness, peaks, low end and stereo image, and what to change
in Live. Your file is not changed.

## Adding music

- Under **Import**, paste a link, drop in a file or folder, or cut samples from more of your music folder.
- Songs that are known to contain samples are skipped, so you don't sample a sample.
- Use **Scout** to look for new music on YouTube, by raw singing, sustained pads or styles you like.

## How it works

Each song is analyzed for tempo, beats and key, separated into stems where drums or bass are in the way, and cut into
phrases, chops, loops and one-shots. Each cut is scored for how clean it is, and only the good ones are kept.

Read the **[guide](docs/guide.md)** for every feature, the command line and the settings.

## Limitations

- **A Mac with Apple Silicon is required.**
- Live sets and Drum Racks are made for **Ableton Live 12**.
- Stems are separated very well, not perfectly. Listen before you commit to one.
- The app is for one person on one Mac.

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

For the introduction, we sampled and remixed four recordings. We used the voice from
[Traveling Lights](https://ccmixter.org/files/lisadb/56847) by DeBenedictis (lisadb) and the bass from
[Hope is a Dangerous Thing](https://ccmixter.org/files/admiralbob77/57345) by Admiral Bob under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
We used the keys from [Wet](https://freemusicarchive.org/music/Michett/Palettes/Michett-Wet) by Michett and the drums from
[Naked Street](https://freemusicarchive.org/music/Cosmic_Analog_Ensemble/Deltas_of_Matacumbo/Cosmic_Analog_Ensemble_-_-Deltas_Of_Matacumbo-_-_32_Naked_Street) by Cosmic Analog Ensemble under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The songs in the pictures are freely licensed, and were cut up and remixed: [Ketsa](https://freemusicarchive.org/music/Ketsa/cc-by-free-to-use-for-anything/)
([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), [Tours](https://freemusicarchive.org/music/Tours/Enthusiast/Tours_-_Enthusiast/)
([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)), [HoliznaCC0](https://freemusicarchive.org/music/holiznacc0/public-domain-lofi/one-night-in-france-lofi-nostalgic-chill/)
(CC0) and two [Musopen](https://musopen.org) recordings (CC0 and public domain).

**License:** [AGPL-3.0](LICENSE) (Essentia is AGPL-3.0).

DigitalCrate is an independent project. It is not affiliated with, authorized by or endorsed by Ableton AG. Ableton and Live are
trademarks of Ableton AG.
