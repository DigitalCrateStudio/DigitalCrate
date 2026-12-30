---
tag: start
title: Get started
summary: Install the app, let it listen to ten of your songs, and make a first sketch.
place: About 15 minutes of your time, and 40 minutes in which the Mac works alone
next: [library, studio, live-export]
checked: 0.2.1
---

## Before you begin

You need a Mac with Apple Silicon, about 5 GB of free space for the listening models, and a folder with songs you own: MP3, FLAC, WAV, AIFF
or M4A. Your songs are only read. Nothing in the folder is changed, and your songs stay on your Mac.

## Steps

1. ### Install it
   Open **Terminal**, paste the line from the [home page](index.html) and press Return. You find **DigitalCrate** in the Applications folder of
   your home folder. To update later, run the same line again.

2. ### Choose your music folder
   When you first open the app, choose the folder with your songs, and where your samples should go. A folder on an external drive is fine for
   either.
   ![The first screen, with the music folder and the folder for samples](folders)

3. ### Start with ten songs
   Choose **10 songs** and press **Start mining**. The songs most likely to have good samples are taken first. This takes about 40 minutes.
   Close the window if you like: the work goes on, and the Library opens when the first samples are there.
   ![The three sizes for a first batch](size)

4. ### Listen, and keep what you like
   In **Library**, choose a type such as **Vocals** or **Pads** and click a row. Go on with **↓** and **↑**. Press **F** to keep a
   [sample]{sample} and **X** to hide it. After a dozen or so, sort by **For you** and your own taste comes first.
   ![The Library with one sample open](library)

5. ### Put two together
   Open a sample and look under **Goes well with**. Click a row there to hear both at once. If you like the pair, press
   **Add both to sketch**.
   ![Two samples playing together](pair)

6. ### Finish the sketch in Live
   Open **Sketch** at the foot of the window. Add a third sample or some drums, then press **Open in Live**. You get a Live set with a track for
   each sample, in one key and tempo.
   ![A sketch with three lanes](sketch)

## Where to go next

Ten songs are enough to see how it works. With more you find much more that fits: under **Import**, add a link, a file or a folder, or take more songs from
your music folder. Then try the first of these.

- To find sounds for something you are working on, read [Find something that fits my track](library.html).
- To put parts of different songs together, open **Studio** and press the die on a track.
- To mix whole songs, open **Mixtape**, add a few and press **Suggest an order**.

## If something is wrong

??? It says a tool is missing
The app needs ffmpeg and rubberband to read and stretch audio. The installer normally adds them. The line to run in Terminal is on the
screen; run it, then reload the page.

??? The first batch stopped
Open the app again and press **Try again**. Songs that are done are not done twice.

??? Fewer samples than I hoped for
You get most samples from songs in which a voice, a pad or a drum can be heard almost alone. From dense, loud songs you get few; from soul, jazz,
folk, ambient and film music often many.
