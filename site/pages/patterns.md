---
tag: patterns
title: Patterns and Generate
summary: Write a pattern by hand, or let one be written for you, and change how much and how often it plays.
next: [variations, explore, drum-rack]
checked: 0.2.1
---

## What you can do

One-shots, drum racks, the Step Slicer, the Vocal Chopper and Sample Chops all have a grid of steps. You use the same few moves in each: click, drag, copy. And when you don't know where to begin, press **Generate** and
change what you get.

> **In Live, this is like** a MIDI clip in the note editor, with a step sequencer's simplicity: one step, one click.

## Steps

1. ### Place steps
   Click an empty step to put something there. Click it again to take it out; on a Step Slicer or a Vocal Chopper, double-click.
   ![A grid with a few steps](steps)

2. ### Let one be written
   Press **Generate**. You get a short idea that returns and changes over the bars, with a fill at the end. Press again for another; **⌘Z** brings back the one before.
   ![A generated pattern over four bars](generate)

3. ### Set how much plays
   Drag **density** down, and the least important steps go first. Drag it up again, and the same steps come back.
   ![The density number](density)

4. ### Set how long things last
   Set **run** to the smallest and the largest number of steps: how long one voice stays, or how far apart two hits are. The next **Generate** uses it.
   ![The two numbers of run](run)

5. ### Accents
   Turn up **Accent** to make some hits stand out and the others softer.
   ![Loud and soft steps](accent)

6. ### Copy and move
   Drag over the steps to select them. Drag the selection to move it, hold **⌥** to copy it, or press **⌘D** to repeat it right after.
   ![Selected steps](select)

## Details

??? The length
Set how many bars your pattern has. A longer one starts as a repeat of what you have, so you can change only the end.

??? Keys that help
**⌘A** selects all, **Esc** nothing. **←** and **→** move what is selected by a step, with **⇧** by a bar. **Backspace** takes it out.

??? Begin with little
Press **Generate** at 30%, listen to it with the mix, and add two or three steps by hand. Compare it with a full pattern.

??? A pattern that changes by itself
Open [Variations](variations.html). For other ideas about the pattern you have, open [Explore](explore.html).

## In Live

Drum racks and the Vocal Chopper arrive as MIDI clips with every hit in its place. The others are audio loops, or chops if you choose them.

## If something is wrong

??? Generate took my own steps away
Press **⌘Z**. To keep yours, open [Explore](explore.html) instead and pin them.

??? I turn the density up and nothing is added
There may be no more room: with a large **run**, hits have to stay apart. Make its first number smaller.

??? It sounds like a machine
Turn up **Accent**, then loosen the timing a little under **Variations**, **Feel**.
