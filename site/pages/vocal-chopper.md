---
tag: vocal-chopper
title: Vocal Chopper
summary: Cut a voice into words, play them on your keyboard, and write new lines with them in the key of your mix.
clip: clip
clip_says: "A phrase cut into words, playing a line of its own in the mix. Then a few words played by hand, on the keys A, S, W and D."
next: [explore, variations, live-export]
checked: 0.2.1
---

## What you can do

Take a few seconds of singing from one or two of your songs and play its words like an instrument. You decide the order, the rhythm and
the notes, and they stay in the key and tempo of your [mix]{mix}.

> **In Live, this is like** a Simpler in Slice mode with a MIDI clip under it. Two things differ: the slices are whole words, not
> [transients]{transient}, and each one is tuned to the key as it plays.

## Sounds to compare

::: compare The same line, before and after Tune
sung | As it was sung
tuned | Tune on, in the key of the mix
:::

::: compare The voice, and what became of it
phrase | The phrase in the song
line | Its words in a new line
inmix | The line in the mix
:::

## Steps

1. ### Add one
   In **Studio**, press the round **+** under your tracks and choose **Vocal Chopper**. You don't have to pick a song: you start with
   two voices that suit your mix, and hear a first line from the next bar.
   ![The list of tracks to add, with Vocal Chopper marked](add)

2. ### Choose the voices
   Click a voice to hear it as it was sung. Press **Next** for another one, or **Choose…** to pick from a list or type the name of any song
   you have. Open **Its bars…** there to take another part of the same song. When you change a voice, your notes and settings stay.
   ![The voices above the waveform](voices)

3. ### Play it
   With the track selected, play your computer's keys: **A** is the first word, then **W**, **S**, **E**, **D** and on, laid out as in Live.
   Press **Z** and **X** for an octave down or up. Notes from a MIDI keyboard work too, from C3.
   ![The words on their keys, the one that sounds lit](keys)

4. ### Write a line
   Click an empty step to put a word there, drag it to move it, and drag its right edge to make it longer. Or press **Generate** for a new
   line, and turn **density** up or down for more or fewer words.
   ![The piano roll, a row for each word](roll)

5. ### Move the cuts
   Drag the edge of a colored section to start or end a word somewhere else; you hear it as you drag. Click the waveform where there is no
   section to add a word of your own.
   ![Colored sections on the waveform, the edges to drag marked](cuts)

6. ### Decide how it sings
   Open **Pitch**. With **Tune** on, you hear every word on a note of the key: turn **Strength** up for the hard, stepped sound, down for the
   voice as it was sung. Move the whole line up or down with **Transpose**.
   ![The Pitch tab with Tune, Strength and Glide](tune)

## Details

??? The waveform
What you see is only what is sung: silences longer than 0.2 s are cut out. Hold **⌘** and scroll to zoom. Each colored section is one word,
named after its key. Set **Start** and **End** beside the waveform to the millisecond.

??? The notes
Your words are matched to the chords of the other tracks when a line is written. They don't change on their own after that. If you have
changed the other tracks, choose **Notes from the chords** in the track's **⋯** menu to match them again.

??? Density, run and Accent
Choose how many words you want with **density**: at 50% you get about four a bar. Turn it down and the least important words go; turn it back up and
the same ones return. Choose how long words are held with **run**, at
least and at most, in steps. Make one word in three stand out with **Accent**.

??? Clean voices
You hear each song's lead singer alone, with most backing voices and [reverb]{reverb} taken off. Cleaning takes a few minutes a song and
happens when nothing plays; until then you hear the voice as it is. To have it sooner, press **Clean these voices now**.

??? The pitch wheel
Drag the wheel beside the roll to bend everything you hear by up to 7 [semitones]{semitone}. Let go and it springs back. Turn the pitch bend
or the mod wheel of a MIDI keyboard and you do the same.

??? Cut it all yourself
Choose **Clear chops** in the **⋯** menu to start with an empty waveform, then click where each word should be. Choose **Find chops** to have
the words found for you again.

??? More than one voice
Set **Loops** to between 1 and 8 voices, and **Bars** to how much of each song you want. Turn a voice's **st** to move only its words up or down.

## In Live

Press **Ableton…** at the top of Studio. In the set you get the words as an instrument, one on each key from C3 up, and a MIDI clip with your
line. Edit the clip like any other. If you used **Variations**, you find every pass written out in it.

## If something is wrong

??? I hear nothing when I press a key
Click the track first, and click outside any text field. You always play the track that is selected.

??? The words sound cut off or unclear
Drag the section's edge a little further. If you still hear drums or reverb behind the voice, press **Clean these voices now** and wait for it
to finish.

??? It clashes with my chords
Check the **Key** at the top of Studio first. Then choose **Notes from the chords** in the **⋯** menu.

??? No voice is offered
Only songs that are ready for Studio are offered. Songs you imported with **Samples only** have no separate voice: import them again without it.
