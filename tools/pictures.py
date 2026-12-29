"""Take the README's pictures from the running app: stills, small enough to load at once.

    DIGITALCRATE_URL=http://localhost:8766/ python tools/pictures.py [out_dir] [only ...]

They come from a library of freely licensed songs only (the demo library of tools/trailer.py), never from your own: the
songs' names can be read in them, and the README credits them. Serve a COPY of it: a deal, an order and a chop are asked
of the server as a person would, and some of that is kept there. Muted; nothing is heard. The parts and chops are
dealt, so each run looks a little different: look at the pictures before you use them.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import frame as fr  # (this folder's)

URL = os.environ.get("DIGITALCRATE_URL", "http://localhost:8766/")
ARGS = sys.argv[1:]
OUT = Path(ARGS.pop(0)) if ARGS and "/" in ARGS[0] else Path(__file__).resolve().parent.parent / "docs" / "img"
W, H, SCALE = 1440, 900, 4 / 3


def small(png, out):
    """A PNG with 256 colors of its own: a third of the size, and the text as sharp."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(png), "-vf",
                    "split[a][b];[a]palettegen=max_colors=256:reserve_transparent=0[p];[b][p]paletteuse=dither=none",
                    "-frames:v", "1", str(out)], check=True)


def shot(page, name, el=None, clip=None):
    page.mouse.move(2, 60)
    page.wait_for_timeout(400)
    with tempfile.TemporaryDirectory() as t:
        raw = Path(t) / "raw.png"
        (page.locator(el).first if el else page).screenshot(path=str(raw), **(dict(clip=clip) if clip else {}))
        out = OUT / f"{name}.png"
        small(raw, out)
    print(f"{out.name}: {out.stat().st_size // 1024} KB")


def find(page, cat, title, longest=False):
    """The index of a sample of this category from this song: the shortest or the longest."""
    return page.evaluate("""([c,t,l])=>S.map((s,i)=>[i,s[F.dur]]).filter(([i])=>S[i][F.cat]===c&&S[i][F.title].startsWith(t))
        .sort((a,b)=>l?b[1]-a[1]:a[1]-b[1]).map(x=>x[0])[0]""", [cat, title, longest])


def library(page):
    page.evaluate("i=>select(i)", find(page, "Chords & Keys", "Night Jazz", True))
    page.wait_for_timeout(1500)
    shot(page, "library")


def sketch(page):
    fr.place(page, "sketches")
    page.wait_for_timeout(1500)
    page.locator("#list").get_by_text("Guitar and brass").first.click()
    page.wait_for_function("SK.lanes.length>=3 && SK.lanes.every(l=>l.state!=='loading')", timeout=120000)
    fr.sketch(page)
    page.wait_for_timeout(4000)
    shot(page, "sketch")


def chords(page):
    page.evaluate("i=>select(i)", find(page, "Chords & Keys", "Night Jazz", True))
    fr.tool(page, "#chordsopen")
    page.wait_for_timeout(6000)
    shot(page, "chords")


def chop(page):
    page.evaluate("i=>select(i)", find(page, "Vocals", "Soul Sync", True))
    fr.tool(page, "#padsopen")
    page.wait_for_selector("#pads .pad", timeout=60000)
    page.wait_for_timeout(1000)
    shot(page, "chop")


def studio(page):
    """A saved mix, with a Step Slicer and a Vocal Chopper added to it and kept in its snapshot."""
    fr.place(page, "mashup")
    page.click("#mxfile")
    page.click("#mxload")
    page.click('#mxopen .mxorow:has-text("Slow morning")')
    page.wait_for_selector("[data-sn]", timeout=60000)
    page.wait_for_timeout(3000)
    page.locator("[data-sn]").nth(3).click()  # (the one with every part)
    page.wait_for_timeout(5000)
    for kind in ("skip", "vchop"):
        page.click("#mxadd")
        page.click(f'#mxaddmodal [data-mxaddpick="{kind}"]')
        page.wait_for_timeout(15000)
    page.click("#snrep")
    page.wait_for_timeout(800)
    page.keyboard.press("Meta+s")
    page.wait_for_timeout(5000)
    page.evaluate("scrollTo(0,0)")
    shot(page, "studio")


def mixtape(page):
    fr.place(page, "mixtape")
    page.click("text=Add songs >> nth=0")
    for song in ("Soul Syrup", "Dawn Faded", "Enthusiast", "One Night In France"):
        page.fill("#mtq", song)
        page.wait_for_timeout(1500)
        page.click(f'.mt-add .mt-al [role=option]:has-text("{song}")')
    page.click("[data-mt=put]")
    page.wait_for_timeout(20000)
    page.click("[data-mt=suggest]")
    page.wait_for_timeout(9000)
    page.fill("#mtname", "Late, slowly")
    page.keyboard.press("Enter")
    if page.is_visible("[data-mt=shut]"):
        page.click("[data-mt=shut]")
    page.wait_for_timeout(4000)
    shot(page, "mixtape")
    page.click("[data-mt=vline]")
    page.wait_for_timeout(5000)
    shot(page, "timeline")


TALL = {"studio": 1060}
ALL = [library, sketch, chords, chop, studio, mixtape]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        for f in ALL:
            if ARGS and f.__name__ not in ARGS:
                continue
            page = b.new_context(viewport=dict(width=W, height=TALL.get(f.__name__, H)), device_scale_factor=SCALE).new_page()
            page.goto(fr.url(URL))
            fr.settle(page)
            page.wait_for_timeout(800)
            f(page)
            page.context.close()
        b.close()


if __name__ == "__main__":
    main()
