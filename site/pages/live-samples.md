---
tag: live-samples
title: Samples into Live
summary: Drag a sample straight onto a track, or export many at once in your key and tempo.
next: [live-export, sketches, playable]
checked: 0.2.1
---

## What you can do

When you find the right sound, you want it in your set at once. Take it by its grip and drop it where it belongs.

> **In Live, this is like** dragging a file from Finder. You see where it will land, on a track, in a slot or on a pad.

## Steps

1. ### Take it by the grip
   Put the pointer on the dots at the left edge of a row. They light up. Press and pull.
   ![The dots of a row](grip)

2. ### Drop it in Live
   Keep holding and move over to Live's window. Let go over an audio track or an empty clip slot to get a clip, or over a Simpler or a pad of a
   Drum Rack to play the sample with keys.

3. ### Or send it
   Open the sample, press **Send**, and choose **Export to Ableton**. You find it in your User Library.
   ![The menu under Send](send)

4. ### Many at once
   Narrow the list with **Filters**, then press **Export** at the foot of the filters. Choose whether the copies are in your project's key and tempo.
   ![Exporting a list](many)

## Details

??? As it was cut, or fitted
A sample you drag comes as it was cut. An exported copy can be moved to your key and tempo.

??? With a Drum Rack
When you export drums, tick **Also build a Drum Rack** and you get them on pads.

??? A window to drag from
If Live doesn't take a row, choose **Drag window** under **Send**. Drag from that small window instead.

## In Live

A dragged sample is a normal clip. A sustained sound that was exported has its loop stored in the file.

## If something is wrong

??? Live doesn't take it
Press on the dots, not on the row beside them, and wait until they light up. If it still fails, use the **Drag window**.

??? The dots never light up
Apple's command line tools are missing. Type `xcode-select --install` in Terminal, then open the app again.

??? It has the wrong tempo
Turn on **Warp** in Live, or export it with your tempo.
