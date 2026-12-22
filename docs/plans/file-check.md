# Filing check: genre families and voices

Status: built (filecheck.py, `digitalcrate filecheck`). Measured on a copy of a real library: 34,000 samples from 2,466
songs. Nothing here was checked by ear; the numbers compare stored measurements with file tags, transcribed words and
recordings known to be instrumental.

## Genres

A song's family is worked out at each build, from the config's `[genres]`, its tag, the artist's other tags, then the
styles tagged from its audio. After those, CLAP used to guess from the average of the song's samples. Two gaps let
songs fall through to it:

- `digitalcrate styles` is a pass of its own, so songs mined since it last ran had no styles.
- A song whose own styles were unsure (none above 15%) was left out even when the artist's other songs were clear.

The guess is poor. On 2,081 mined songs whose family is known it was right 42% of the time. When it said "Choral &
Sacred" it was right for 39 of 337: a stem of anyone singing sounds like a choir.

Now mining tags each song's styles, an unsure song takes its artist's family when at least two of their songs, 60% of
the ones with a family and a third of all of them agree, and the rest are "Other". On the 209 mined songs with unsure
styles and a known family, had their tags been missing:

| | Songs |
| --- | --- |
| Wrong before, right now | 61 |
| Wrong before, "Other" now | 72 |
| Wrong before and now | 42 |
| Right before and now | 13 |
| Right before, "Other" now | 14 |
| Right before, wrong now | 7 |

Tags also disagree with the sound: 1,114 of 9,845 tagged songs, by 130 artists, sound like another family. Most are close
calls (Ambient or Electronic, Folk or Rock) with nothing to say which is right, so the check only lists the artists where
at least 80% of five or more songs disagree.

## Voices

A song with hardly any drums is mined whole. Nothing separated its voice, so a clip was filed under Vocals when CLAP
gave the four voice types over 55% between them. But the types it chose from had no solo violin, harpsichord, flute, or
cello, and an old recording of one landed on "a woman singing".

process.voice_scores asks again with fifteen solo instruments to choose from: the log-odds of voice against instrument,
plus half the song's average. Of the 1,176 Vocals from such songs, 74 come from recordings known to be instrumental and
415 have sung words in them:

| Score below | Moved | Known instrumental, of 74 | With sung words, of 415 |
| --- | --- | --- | --- |
| -6.5 | 51 | 43 | 0 |
| **-5.5** | 63 | 51 | 0 |
| -5.0 | 75 | 56 | 2 |
| -4.0 | 102 | 61 | 9 |

At -5.5, one of the 63 is a sung passage (two words were heard, and the check leaves it alone for that), and about five
more can't be told without listening.

## Not reliable enough to move

- **Voices filed as instruments** (74 clips): mostly a voice over accompaniment, where either folder is fair.
- **Instruments in separated vocals** (120 clips): a saxophone or synth in the vocal stem. Short chops of real, treated
  voices score the same.
- **Vocal Atmospheres:** 117 of 747 sound instrumental to CLAP, but 23 of those have sung words. It misses a voice
  under a mix, so they aren't even listed.
- The words themselves: Whisper writes subtitle credits over music without words, so those are ignored (filecheck.CREDITS).
