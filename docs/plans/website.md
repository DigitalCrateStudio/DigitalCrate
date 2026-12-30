# Website

A site for DigitalCrate: thorough, easy to find your way in, and easy to keep up to date.

## Readers

Written first for people who use Ableton Live and have never used this app. Someone new to sampling should get something out of every page too.

- Steps assume Live's words (clip, warp, rack, scene) and don't explain them in the text.
- Words that may be new are marked. Hover or tap for one sentence. All of them are in one glossary (`site/glossary.yml`).
- Where it helps, say what a thing is like in Live ("like a Simpler in Slice mode") and where it differs.
- No picture of Live, its icons or its logo, and none of Finder: Ableton allows screenshots only in material about its own products, unaltered. Say it in words, or show our own app.
- Names of Ableton's products only to say what the app works with, written as on Ableton's trademark list, never in the headline of the home page. Those that are used are named in the footer
  (`apart` in `site/home.yml`; a test looks). A drawing of ours doesn't look like Live either.
- **New to sampling?** is a path of its own from the home page: what a sample, a stem, a key and a tempo are, by ear, with the app.

## Writing

- The person acts, not the feature: "In Studio, build a track from…", never "Studio builds…".
- Plain headings, short sentences, American spelling, no slogans.
- What worked in one mix is an example, not a rule. A musical tip is something to try and compare; only what the app does, or what was measured, is said as a fact.

## Look

Two layouts, one site. The home page: the name, one sentence, the introduction, the install line, then a row of covers, one for each thing you may want to do.
Every other page is like the manual of a good instrument: the step on the left, its numbered picture on the right, all pages in the index.

- Everything in Hanken Grotesk, served by the site itself: titles in weight 500, the name DigitalCrate in 600. One header, one search, one footer.
- One ground, light or dark as the Mac is set. One signal color, only for what can be pressed, and the numbers that point at it.
- A cover is a record sleeve that shows what you do: a few big shapes, one idea, the piece that changes in a color of its own. The colors are the app's, on its slate, and mean what they mean there. It has to be understood
  without its title. A feature keeps its cover; it comes back small at the head of its page. The waveforms are real (`site/covers.json`).
- Gaps from one scale: 8, 16, 32, 64. Nothing lies over a cover. Contrast AA, text of 16 px or more, everything reachable by keyboard, no movement for
  those who have asked for less.

## A page

The same parts for every feature: a clip with its sound, played when it is pressed (10 to 30 s, a caption that says what is seen and heard); what you can do with it; sounds to compare; three to six steps with pictures; the
details, folded; what comes out in Live; what to do if something is wrong; what to try next.

## Ways in

In the menu: Get started, How to (the guides by what one wants to do), All features (each page under its screen, with one line) and Search. Also Get started, New to sampling, and problems by what you see or hear.
A page that isn't written yet is left out. `site.py build --draft` names it, without a link.

## Tags

- `site/features.yml`: every feature once, with its tag, name, cover, place in the app, the files and controls that belong to it, and what it depends on.
- Pages, pictures, clips and sounds carry their tag, and each page the version it was last checked against.
- `site.py check`: compares two versions. By tag: files changed; controls added, renamed or removed; features without a page. It writes a worklist
  (what changed, which page, what to do). Run it with each release; it never blocks one. With `--write` it puts the version on the pages that have
  nothing left to do. It reads the names of controls, not whether an explanation is still right.
- `site.py shots`: takes the pictures, clips and sounds again from the app, by tag, with freely licensed songs only.
- Later: the app's **?** opens the page with the same tag.

## Clips, pictures and sounds

They are made again often, so they are not in git. `site.py media pack` puts them in one file named after what is in it, which goes on a GitHub
release of its own (`site-media`); git keeps only its name and checksum (`site/media.json`). `site.py media get` brings back exactly the file a
commit names.

## Order

1. Done: the home page and one page in full (Vocal Chopper), with tags and the check.
2. Start here, New to sampling, and the goals: Find something that fits my track, Build a track from different songs, Mix whole songs, Take it all into Live.
3. Sample Chops, Step Slicer, Explore, Variations; then the rest of the features, problems, and the index of controls.
4. Short videos (1 to 2 min) for the big topics.
5. Perhaps a small part of the app to try in the browser.

## Open

- The songs: stand-ins until the music for the new video is chosen (CC0, public domain or CC BY). Then every picture, clip and sound is taken again.
- When to put it online: the workflow (`.github/workflows/site.yml`) is started by hand until then.
- `docs/guide.md` becomes the source of the details, then points to the site.
