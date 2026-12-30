"""The website's pictures, clips and sounds, taken from the running app by tag, with the video's recorder (tools/trailer.py).

    python tools/site_shots.py TAG [NAME ...]     all of a tag's, or the ones named

It needs the video's library, of freely licensed songs only (TRAILER_ENV and TRAILER_URL: see tools/trailer.py). Muted: a sound is taken
inside the page. It writes to site/media/TAG: NAME.png (twice the size it is shown at), NAME.mp4 with NAME.jpg (no sound), NAME.m4a.
"""
import asyncio
import base64
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("TRAILER_OUT", tempfile.mkdtemp(prefix="site-shots-"))
sys.path.insert(0, str(ROOT / "tools"))
import site_marks  # noqa: E402
import site_shots_films as F  # noqa: E402
import site_shots_instruments as I  # noqa: E402
import site_shots_library as L  # noqa: E402
import site_shots_mixtape as X  # noqa: E402
import site_shots_places as W  # noqa: E402
import trailer as T  # noqa: E402
from site_sound import gain_to, leveled, save_sound  # noqa: E402

MEDIA = ROOT / "site" / "media"
HORNS = yaml.safe_load((ROOT / "site" / "shots.yml").read_text())     # the mix all of it shows, its snapshots and tracks by what they are
SNAP, TRACK = HORNS["snapshots"], HORNS["tracks"]
L.ID.update(HORNS["samples"])
I.MIX.update(HORNS["mixes"])
I.SNAP.update(SNAP)
X.NAME.update(tape=HORNS["tape"], apart=HORNS["apart"])
F.PLAN.update(HORNS)
W.MIX.update(name=HORNS["mix"], song=HORNS["song"], bounces=HORNS["bounces"])
HIGH, WIDE = 900, 1280     # the window for pictures: higher than the film's, and as narrow as Studio's bar allows, so that they can be read on a page
FILM = 1280, 720      # and for clips


# what a number may not lie on: every line of text, button, field and slider that can be seen in this part of the page
TAKEN = """([x,y,w,h])=>{const out=[];     // (a dialog or a menu over it: not seen)
 const over=(e,r)=>{const t=document.elementFromPoint(Math.min(innerWidth-2,Math.max(1,r.left+r.width/2)),Math.min(innerHeight-2,Math.max(1,r.top+r.height/2)));return t&&!t.contains(e)&&!e.contains(t)&&t.closest('dialog,[role=dialog],[role=menu],[role=listbox],.trmenu,.sh-menu,.sh-pop,.sh-ways,.colpop,.lypop,.mt-beat,.sh-keep,.mbox,#modal,#sk,.dock,#mxlayers')};
 const add=(e,r)=>{if(r.width>1&&r.height>1&&r.right>x&&r.left<x+w&&r.bottom>y&&r.top<y+h&&!over(e,r)){
  const a=Math.max(x,r.left),b=Math.max(y,r.top),c=Math.min(x+w,r.right)-a,d=Math.min(y+h,r.bottom)-b;if(c>4&&d>6)out.push([a,b,c,d])}};     // (what the picture's edge cuts off isn't in the way)
 const seen=e=>{const s=getComputedStyle(e);return e.getClientRects().length&&s.visibility!=='hidden'&&+s.opacity>.05&&parseFloat(s.fontSize)>1};
 document.querySelectorAll('button,input,select,textarea,[role=slider],[role=option]').forEach(e=>{if(seen(e))add(e,e.getBoundingClientRect())});
 const t=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);for(let n;n=t.nextNode();){if(!n.nodeValue.trim()||!n.parentElement||!seen(n.parentElement))continue;
  const r=document.createRange();r.selectNodeContents(n);[...r.getClientRects()].forEach(q=>add(n.parentElement,q))}return out}"""


class Shots(T.Take):
    def __init__(self, browser, tag, names, film):
        super().__init__(browser, tag, film=True)
        self.tag, self.names, self.cuts, self.sharp, self.bad = tag, names, [], not film, []

    def wants(self, *names):
        return not self.names or any(n in self.names for n in names)

    async def still(self, name, sel, marks=None, pad=10, width=None, at=None):
        """A part of the page as a picture (or `at`: left, top, width, height). marks {name: selector, or left, top, width, height}: what a page may
        point at in it; their places go beside it, in shares of the picture (NAME.json), and each look of the site draws them its own way."""
        if not self.sharp or not self.wants(name):
            return
        out = MEDIA / self.tag / f"{name}.png"
        if at:
            x, y, w, h = at
        else:
            bb = await self.page.locator(sel).first.bounding_box()
            x, y = max(0, bb["x"] - pad), max(0, bb["y"] - pad)
            w, h = min(T.PW - x, (width or bb["width"]) + 2 * pad), min(HIGH - y, bb["height"] + 2 * pad)
        places, boxes = [], []
        for label, s in (marks or {}).items():
            b = s if isinstance(s, (list, tuple)) else await self.page.locator(s).first.evaluate("e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]}")
            places.append(dict(name=label, box=[round(100 * v, 2) for v in ((b[0] - x) / w, (b[1] - y) / h, b[2] / w, b[3] / h)]))
            boxes.append((b[0] - x, b[1] - y, b[2], b[3]))
        taken = [(a - x, b - y, c, d) for a, b, c, d in await self.page.evaluate(TAKEN, [x, y, w, h])] if boxes else []
        for p, at_ in zip(places, site_marks.place(boxes, taken, w, h, site_marks.size(w))):
            if at_ is None:
                self.bad.append(f"{self.tag}/{name}: no room for the number of “{p['name']}”")
                k = places.index(p)
                near = [[round(v) for v in b] for b in taken if site_marks.hit(b, (boxes[k][0] - 40, boxes[k][1] - 40, boxes[k][2] + 80, boxes[k][3] + 80))]
                print("    in the way of", [round(v) for v in boxes[k]], "in", round(w), "x", round(h), ":", near)
            else:
                p["tag"] = site_marks.shares(at_, w, h)
        with tempfile.NamedTemporaryFile(suffix=".png") as f:
            await self.page.evaluate("document.documentElement.lastElementChild.style.visibility='hidden'")     # (the dot that shows the mouse in a clip)
            await self.page.screenshot(path=f.name, clip=dict(x=x, y=y, width=w, height=h))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f.name, "-vf",
                            "split[a][b];[a]palettegen=max_colors=256:reserve_transparent=0[p];[b][p]paletteuse=dither=none", "-frames:v", "1", str(out)], check=True)
        out.with_suffix(".json").write_text(json.dumps(places))
        print(f"  {name}.png {out.stat().st_size // 1024} KB, {len(places)} marks")

    async def span(self, *sels, pad=8, right=None):
        """The place that holds all of these: left, top, width, height, inside the window."""
        bb = [await self.page.locator(s).first.bounding_box() for s in sels]
        x, y = max(0, min(b["x"] for b in bb) - pad), max(0, min(b["y"] for b in bb) - pad)
        far, low = (right or max(b["x"] + b["width"] for b in bb)) + pad, max(b["y"] + b["height"] for b in bb) + pad
        return x, y, min(T.PW, far) - x, min(HIGH, low) - y

    async def bars_from(self, a, b, n):
        """n whole bars on from the bar line marked a: marked b."""
        bar = await self.page.evaluate("240/CRATE.MX.bpm")
        at = self.marks[a] + n * bar
        await self.wait(max(0, at - await self.page.evaluate("(performance.timeOrigin+performance.now())/1000")))
        await self.mark(b, at)

    def cut(self, name, a, b, sound):
        """Afterward: from one moment to another as a sound, or (sound None) as a clip with its sound. sound: the group it belongs to: those of a group
        keep their levels beside each other, and the loudest of them is as loud as everything else on the site (LOUD)."""
        if self.wants(name):
            self.cuts.append((name, a, b, sound))

    def finish(self):
        import soundfile as sf
        m = {k: v - self.marks["begin"] for k, v in self.marks.items()}
        wav, sr = sf.read(T.CLIPS / f"{self.name}.wav", dtype="float32")
        seg = lambda a, b: wav[int(m[a] * sr):int(m[b] * sr)]
        gain = {g: min(gain_to(seg(a, b), sr) for _, a, b, s in self.cuts if s == g) for g in {s for *_, s in self.cuts if s}}
        for name, a, b, group in self.cuts:
            out = MEDIA / self.tag / name
            x = seg(a, b)
            x = leveled(x, sr, gain[group] if group else gain_to(x, sr))
            if group:
                save_sound(out, x, sr)
                continue
            with tempfile.NamedTemporaryFile(suffix=".wav") as f:
                sf.write(f.name, x, sr)
                src = ["-ss", f"{m[a]:.3f}", "-t", f"{m[b] - m[a]:.3f}", "-i", str(T.CLIPS / f"{self.name}.mp4"), "-i", f.name]
                subprocess.run(["ffmpeg", "-v", "error", "-y", *src, "-map", "0:v", "-map", "1:a", "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-crf", "26", "-preset", "veryslow",
                                "-tune", "stillimage", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "112k", "-movflags", "+faststart", f"{out}.mp4"], check=True)
            at = m.get("poster", m[a] + 2) - m[a]
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", f"{out}.mp4", "-frames:v", "1", "-q:v", "4", f"{out}.jpg"], check=True)
            out.with_suffix(".mp4.json").write_text(json.dumps(dict(secs=round(m[b] - m[a], 2))))
            print(f"  {name}.mp4 {m[b] - m[a]:.1f} s, {Path(f'{out}.mp4').stat().st_size // 1024} KB")


async def chopper(t, snap=SNAP["beat"]):
    """The mix whose voice is a Vocal Chopper's, playing: the chopper's id."""
    pg = t.page
    await t.open()
    await T.open_mix(t, HORNS["mixes"]["chopper"], snap)
    await I.quiet(t)
    await pg.click("#mxadd")
    await t.still("add", "#mxaddmodal", {"Vocal Chopper": '[data-mxaddpick="vchop"]'}, pad=16)
    await pg.keyboard.press("Escape")
    vc = await pg.evaluate("CRATE.MX.order.find(id=>CRATE.MX.slots[id].stem==='skip')")
    await I.opened(t, vc)
    await pg.click("#mxplay")
    if await pg.locator(f'[data-tredit="{vc}:vary"][aria-expanded=true]').count():
        await pg.click(f'[data-tredit="{vc}:vary"]')
    await I.up(t, f'[data-mxrow="{vc}"]')
    await pg.wait_for_timeout(2500)
    return vc


async def vocal_chopper_stills(t):
    vc = await chopper(t)
    pg, row = t.page, f'[data-mxrow="{vc}"]'
    voice = f"{row} .vcloops"
    bb = await pg.locator(voice).bounding_box()
    await t.still("voices", voice, {"Hear it": f'[data-vvhear="{vc}:0"]', "Next": f'{voice} button:has-text("Next")', "Choose…": f'{voice} button:has-text("Choose")'},
                  at=(bb["x"] - 4, bb["y"] + 2, 760, bb["height"] - 4))
    await pg.click("#mxplay")   # (still: the line at rest)
    await pg.wait_for_timeout(700)
    lane = await pg.locator(f"{row} .vcroll").bounding_box()
    await pg.keyboard.down("s")
    await pg.wait_for_timeout(150)
    await t.still("keys", None, {"The S key": f'[data-vcrow="{vc}:2"] .vcl'}, at=(lane["x"], lane["y"], 620, lane["height"]))
    await pg.keyboard.up("s")
    await pg.wait_for_timeout(300)
    hits = await pg.evaluate("""s=>{const on=[...document.querySelectorAll(s+' .vcroll .mxskc.on')],a=on.find(e=>e.classList.contains('st'));let b=a;while(b.nextElementSibling&&b.nextElementSibling.classList.contains('on')&&!b.nextElementSibling.classList.contains('st'))b=b.nextElementSibling;
        const p=a.getBoundingClientRect(),q=b.getBoundingClientRect(),off=[...a.parentElement.querySelectorAll('.mxskc:not(.on):not(.rep)')].at(3).getBoundingClientRect();return [[p.left,p.top,q.right-p.left,p.height],[q.right-5,q.top,10,q.height],[off.left,off.top,off.width,off.height]]}""", row)
    await t.still("roll", None, {"A word": hits[0], "Its right edge": hits[1], "An empty step": hits[2]}, at=(lane["x"], lane["y"], 760, lane["height"]))
    sec = f'[data-vcsec="{vc}:1"]'
    w, q = await pg.evaluate("s=>{const f=e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]},e=document.querySelector(s);return [f(e.closest('.vcwave')),f(e)]}", sec)
    await t.still("cuts", None, {"A word": q, "Its edge": [q[0] + q[2] - 6, q[1], 12, q[3]]}, at=(max(w[0], q[0] - 240), w[1], 640, w[3]))
    await pg.click(f'[data-tredit="{vc}:pitch"]')
    await pg.wait_for_selector(".trdock [data-mxtune]")
    card = ".trdock [data-dev=tune]"
    await pg.locator(card).evaluate("e=>e.scrollIntoView({block:'center'})")
    await t.still("tune", card, {"Tune": f"{card} [data-mxtune]", "Strength": f'{card} [aria-label="Strength"]', "Transpose": f'{card} [aria-label="Transpose"]'}, pad=0)


# ---------- the mix as it is: Studio, Tracks from songs, Snapshots, Sound, the dice

async def mix(t, snap="all", play=False, name=None):
    """The mix at one of its snapshots, from its top. -> row(what): the selector of a track by what it is"""
    await t.open()
    await T.open_mix(t, name or HORNS["mix"], SNAP[snap])
    if play:
        await t.page.click("#mxplay")
        await t.page.wait_for_timeout(3000)
    await top(t)
    return lambda what: f'[data-mxrow="{TRACK[what]}"]'


async def top(t):
    await t.page.evaluate("document.querySelectorAll('main,html').forEach(e=>{e.style.scrollBehavior='auto';e.scrollTop=0})")
    await t.page.wait_for_timeout(300)


span = lambda t, *a, **k: t.span(*a, **k)


async def edit(t, row, mode):
    """A track's editor open: Shape, Pitch or FX."""
    b = t.page.locator(f'{row} [data-tredit$=":{mode}"]')
    if await b.get_attribute("aria-expanded") != "true":
        await b.click()
    await t.page.wait_for_selector(".trdock")
    await t.page.wait_for_timeout(700)


async def menu(t, row):
    await t.page.click(f"{row} [data-trmore]")
    await t.page.wait_for_selector(f"{row} .trmenu")


async def new_mix(t):
    """A new mix with one track, playing: drums, of the song the mix's own are from."""
    pg, songs = t.page, [HORNS["first"]]

    async def deal(route, body):
        if body.get("stem") == "drums" and songs:
            await route.continue_(post_data=T.json.dumps(dict(body, track=songs.pop(0))))
            return True
    t.on(r"/api/stems/pick$", deal)
    await t.open()
    await t.place("mashup")
    await pg.wait_for_timeout(1500)
    await pg.click("#mxfile")
    await pg.click("#mxnew")
    await pg.wait_for_timeout(600)
    if await pg.locator("#mxnew").is_visible():     # (it asks first where there is work not saved)
        await pg.click("#mxnew")
    await pg.click('[data-mxroll="drums"]')     # (a new mix has an empty track of each kind)
    await t.until("(CRATE.MX.slots.drums||{}).buf")
    await pg.wait_for_timeout(1500)
    if not await pg.evaluate("CRATE.MX.on"):
        await pg.click("#mxplay")
    await pg.wait_for_timeout(2500)
    await top(t)


async def home_stills(t):
    """The whole window while a mix of five songs plays: what is seen until the introduction is there."""
    await mix(t, "all")
    await t.page.click("#mxplay")
    await t.page.wait_for_timeout(9000)
    await t.still("still", None, {}, at=(0, 0, T.PW, T.PW * 9 / 16))
    if t.sharp and t.wants("social"):
        await social(t.page.context.browser)


async def social(browser):
    """What is shown where somebody posts a link to the site (1200 x 630): the name, the line and the still of the home page. It is in site/look, since no page shows it."""
    import site_check as K
    facts, uri = K.front("index.md")[0], lambda f, kind: f"data:{kind};base64," + base64.b64encode(f.read_bytes()).decode()
    pg = await browser.new_page(viewport=dict(width=1200, height=630), device_scale_factor=1)
    await pg.set_content(f"""<style>@font-face{{font-family:H;src:url({uri(ROOT / "site/look/hanken.woff2", "font/woff2")});font-weight:300 800}}
        body{{margin:0;height:630px;overflow:hidden;background:#fff;color:#141316;text-align:center;font-family:H}}h1{{margin:0;padding-top:42px;font-weight:600;font-size:112px;line-height:1;letter-spacing:-.035em}}
        p{{margin:16px 0 34px;font-weight:500;font-size:35px;line-height:1.2;letter-spacing:-.018em}}img{{display:block;width:1010px;margin:0 auto;border-radius:12px}}</style>
        <h1>{facts["title"]}</h1><p>{facts["summary"]}</p><img src="{uri(MEDIA / "home/still.png", "image/png")}">""")
    await pg.evaluate("document.fonts.ready")
    await pg.wait_for_timeout(300)
    await pg.screenshot(path=str(ROOT / "site/look/social.jpg"), type="jpeg", quality=90)
    await pg.close()


async def studio_stills(t):
    if t.wants("first"):
        await new_mix(t)
        await t.still("first", None, {"The die": '[data-mxroll="drums"]'}, at=await span(t, "#mxlayersbtn", "#mxexport", '[data-mxrow="drums"]', '[data-mxrow="bass"]', pad=8))
    row = await mix(t, "all")
    pg, wave = t.page, lambda r: f"{r} .trwave, {r} canvas"
    await t.still("stack", None, {"The first song": f"{row('voice')} .trsrc", "The second": f"{row('horns')} .trsrc", "The third": f"{row('keys')} .trsrc"},
                  at=await span(t, "#mxlayersbtn", "#snbar", row("keys"), right=T.PW - 8))
    await t.still("bars", row("bass"), {}, pad=0)
    await edit(t, row("horns"), "fx")
    await t.still("place", None, {"EQ": ".trdock [data-dev=eq]", "Reverb": ".trdock [data-dev=rev]"}, at=await span(t, row("horns"), ".trdock"))
    await pg.keyboard.press("Escape")
    await pg.click("#mxadd")
    await t.still("add", "#mxaddmodal", {n: f'[data-mxaddpick="{k}"]' for n, k in (("One-shot", "oneshot"), ("Drum rack", "rack"), ("Vocal Chopper", "vchop"), ("Step Slicer", "skip"))}, pad=16)
    await pg.keyboard.press("Escape")
    await pg.click("#snplay")
    await pg.wait_for_selector("#pbm")
    await pg.wait_for_timeout(2500)
    await t.still("strip", "#pb", {"Master": "#pbm", "auto": "#pbauto"}, pad=0)


async def song_tracks_stills(t):
    row = await mix(t, "all")
    pg, keys = t.page, row("keys")
    await pg.click("#mxadd")
    await t.still("add", "#mxaddmodal", {n: f'[data-mxaddpick="{k}"]' for n, k in (("Drums", "drums"), ("Bass", "bass"), ("Other", "other"), ("Tops", "tops"), ("Vocals", "vocals"))}, pad=16)
    await pg.keyboard.press("Escape")
    await pg.click(f"{keys} .trname")
    await pg.wait_for_timeout(1500)

    async def drag(a, b):     # along the waveform, in shares of its width: the loop is its middle third, a bar a twelfth
        box = await pg.locator(f"{keys} canvas").first.bounding_box()
        at = lambda v: (box["x"] + box["width"] * v, box["y"] + box["height"] / 2)
        await pg.mouse.move(*at(a))
        await pg.mouse.down()
        await pg.mouse.move(*at(b), steps=10)
        await pg.mouse.up()
        await pg.mouse.move(5, 5)
        await pg.wait_for_timeout(3500)
    await t.still("wave", keys, {}, pad=0)
    await drag(2 / 3 - .001, 2 / 3 - 2 / 12)
    await t.still("length", keys, {}, pad=0)
    await pg.keyboard.press("Meta+z")
    await pg.wait_for_timeout(3000)
    await drag(.5, .5 - 2 / 12)
    await t.still("move", keys, {}, pad=0)
    await pg.keyboard.press("Meta+z")
    await pg.wait_for_timeout(3000)
    b = await pg.locator(f"{keys} canvas").first.bounding_box()
    y = b["y"] + b["height"] / 2
    await pg.keyboard.down("Meta")
    await pg.mouse.move(b["x"] + b["width"] * .74, y)
    await pg.mouse.down()
    await pg.mouse.move(b["x"] + b["width"] * .88, y, steps=6)
    await pg.mouse.up()
    await pg.keyboard.up("Meta")
    await pg.wait_for_timeout(3000)
    await t.still("pieces", keys, {}, pad=0)


async def snapshots_stills(t):
    row = await mix(t, "voice")
    pg = t.page
    if t.wants("first"):     # (a new mix, right after the first press)
        await new_mix(t)
        await pg.click("#sncap")
        await pg.wait_for_timeout(800)
        await t.still("first", None, {"+ Snapshot": "#sncap", "A": '[data-sn="0"]'}, at=await span(t, "#snbar >> text=/^snapshots$/i", '[data-sn="0"]', "#sncap", pad=9))
        row = await mix(t, "voice")
    chips = ("#snbar >> text=/^snapshots$/i", '[data-sn="0"]', '[data-sn="5"]')
    await t.still("more", None, {"The one you hear": f'[data-sn="{SNAP["voice"]}"]'}, at=await span(t, *chips, pad=9))
    await pg.locator(f'[data-sn="{SNAP["voice"]}"]').dblclick()
    await pg.wait_for_selector("#snname")
    await t.still("name", None, {"The name": "#snname"}, at=await span(t, *chips, pad=9))
    await pg.keyboard.press("Escape")
    await pg.click("#snplay")
    await pg.wait_for_selector("#pbm")
    await pg.wait_for_timeout(2500)
    await t.still("strip", "#pb", {"Master": "#pbm"}, pad=0)
    x, y, w, h = await span(t, ".pbx >> nth=1", ".pbx >> nth=2", pad=4)
    await t.still("tracks", None, {"The kind": "[data-pbstyle] >> nth=1", "The bars": "[data-pbwin] >> nth=1"}, at=(8, y, T.PW - 16, h))
    await pg.click("#pbauto")
    x, y, w, h = await span(t, "#pbplay", "#pbauto", "#pbhold", pad=8)
    await t.still("auto", None, {"auto": "#pbauto", "hold": "#pbhold"}, at=(8, y, T.PW - 16, h))


async def sound_stills(t):
    row = await mix(t, "all")
    pg = t.page
    await t.still("levels", None, {"The sliders": await span(t, *(f"{row(x)} [data-mxdb]" for x in ("horns", "keys", "bass", "drums")), pad=6)},
                  at=await span(t, row("horns"), row("drums"), pad=0))
    for name, what, mode, marks in (("shape", "voice", "shape", {"Fade in": ".trdock >> text=/^fade in/", "Fade out": ".trdock >> text=/^fade out/"}),
                                    ("pitch", "horns", "pitch", {"Suggested shifts": ".trdock >> text=Suggested shifts"}),
                                    ("eq", "keys", "fx", {}), ("room", "horns", "fx", {"Room": ".trdock [data-dev=rev] >> text=/^Room/"})):
        await edit(t, row(what), mode)
        if name == "pitch":
            await pg.click("[data-mxprsuggest]")
            await pg.wait_for_timeout(1500)
        if name == "eq":     # the low cut drawn up, off the bass
            b = await pg.locator(".trdock .eq8graph circle").first.bounding_box()
            x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
            await pg.mouse.move(x, y)
            await pg.mouse.down()
            await pg.mouse.move(x + 100, y, steps=8)
            await pg.mouse.up()
            await pg.wait_for_timeout(600)
        card = {"eq": ".trdock [data-dev=eq]", "room": ".trdock [data-dev=rev]"}.get(name)
        await t.still(name, card, marks, pad=6) if card else await t.still(name, None, marks, at=await span(t, row(what), ".trdock"))
        await pg.keyboard.press("Escape")
        await top(t)
    await pg.click("#mxbusfx")
    await pg.wait_for_timeout(700)
    await pg.locator("#mxbusdock").evaluate("e=>e.scrollIntoView({block:'center'})")
    await pg.wait_for_timeout(400)
    await t.still("bus", "#mxbusdock", {"Glue": "#mxglue", "Master": "#mxmaster"}, pad=6)


async def dice_stills(t):
    row = await mix(t, "all")
    pg, bass = t.page, row("bass")
    await t.still("die", bass, {"The die": f"[data-mxroll=\"{TRACK['bass']}\"]"}, pad=0)
    await pg.click(f"[data-mxsolo=\"{TRACK['bass']}\"]")
    await t.still("solo", None, {"S": f"[data-mxsolo=\"{TRACK['bass']}\"]"}, at=await span(t, row("keys"), bass, row("drums"), pad=0))
    await pg.click(f"[data-mxsolo=\"{TRACK['bass']}\"]")
    await menu(t, bass)
    await pg.click(f"[data-mxbest=\"{TRACK['bass']}\"]")
    await pg.wait_for_selector("[data-mxbestpick]", timeout=60000)
    await pg.locator(".mxbest").evaluate("e=>e.style.maxWidth='600px'")     # (a list of four, as it is in a narrow window)
    await t.still("best", ".mxbest", {"The best": "[data-mxbestpick] >> nth=0"}, pad=6)
    await pg.keyboard.press("Escape")
    await pg.click(f"{bass} .trname")
    await t.still("thumbs", bass, {"The heart": f"{bass} [data-mxfav]", "The thumb down": f"{bass} [data-mxnope]"}, pad=0)
    await menu(t, row("voice"))
    await pg.click(f"[data-mxlock=\"{TRACK['voice']}\"]")
    await pg.wait_for_timeout(800)
    if not await pg.locator(f"{row('voice')} .trmenu").is_visible():
        await menu(t, row("voice"))
    lock = f"[data-mxlock=\"{TRACK['voice']}\"]"
    await t.still("all", None, {"All": "#mxall", "Keep on all": lock}, at=await span(t, "#mxlayersbtn", "#mxexport", row("voice"), lock, pad=12))


async def groove_stills(t):
    row = await mix(t, "all")
    pg, drums = t.page, row("drums")
    await pg.click(f"[data-mxsolo=\"{TRACK['drums']}\"]")
    await t.still("solo", None, {"S": f"[data-mxsolo=\"{TRACK['drums']}\"]"}, at=await span(t, row("bass"), drums, pad=0))
    await pg.click(f"[data-mxsolo=\"{TRACK['drums']}\"]")
    await top(t)
    for name, value in (("menu", TRACK["drums"]), ("compare", "none"), ("straight", "straight")):
        await pg.select_option("#mxgroove", value)
        await pg.wait_for_timeout(2500)
        await t.still(name, None, {"Groove": "#mxgroove"}, at=await span(t, "#mxplay", "#mxgroovehits", "#mxkey", "#mxgroove", pad=8, right=690))


async def keep_stills(t):
    pg = t.page
    cdp = await t.ctx.new_cdp_session(pg)     # (without it a browser that isn't seen never starts what records the last bars)
    go = lambda e: asyncio.ensure_future(cdp.send("Target.sendMessageToTarget", dict(sessionId=e["sessionId"], message=json.dumps(dict(id=1, method="Runtime.runIfWaitingForDebugger")))))
    cdp.on("Target.attachedToTarget", go)
    await cdp.send("Target.setAutoAttach", dict(autoAttach=True, waitForDebuggerOnStart=False, flatten=False))
    await mix(t, "all")
    await pg.click("#mxplay")
    await pg.wait_for_timeout(50000)     # (sixteen bars at 86, and a little)
    await t.until("!document.querySelector('#shkeep').disabled", 30)
    bar = await span(t, "#shtop", pad=0)
    await t.still("button", None, {"Keep the last bars": "#shkeep"}, at=(560, bar[1], T.PW - 560, bar[3] + 6))
    await pg.click("#shkeep")
    await pg.wait_for_selector(".sh-keep")
    await pg.wait_for_timeout(500)
    panel = lambda: span(t, "#shkeep", ".sh-keep", pad=14)
    await t.still("panel", None, {}, at=await panel())
    await pg.click('.sh-keep [data-kpn="4"]')
    await pg.wait_for_timeout(300)
    await t.still("choose", None, {"4 bars": '.sh-keep [data-kpn="4"]', "Hear it": ".sh-keep [data-kp=hear]"}, at=await panel())
    await pg.fill(".sh-keep input[type=text]", "Horns, everything")
    await pg.click(".sh-keep [data-kp=keep]")
    await pg.wait_for_selector(".sh-keep [data-kp=open]", timeout=60000)
    await pg.click(".sh-keep [data-kp=open]")
    await pg.wait_for_selector(".sh-sv .sh-toolrow")
    await pg.wait_for_timeout(2500)
    await t.still("library", ".sh-sv .sh-one", {}, pad=8)
    await pg.click("#shkway button")
    await pg.wait_for_timeout(1500)
    await pg.click("#shkeep")
    await pg.click('.sh-keep [data-kpn="4"]')
    await pg.fill(".sh-keep input[type=text]", "Horns, everything")
    await pg.click(".sh-keep [data-kp=keep]")
    await pg.wait_for_selector(".sh-keep [data-kp=mix]", timeout=60000)
    n = await pg.evaluate("CRATE.MX.order.length")
    await pg.click(".sh-keep [data-kp=mix]")
    await t.until(f"CRATE.MX.order.length>{n}&&(p=>p&&p.buf)(CRATE.MX.slots[CRATE.MX.order.at(-1)])", 60)
    await pg.wait_for_timeout(1500)
    new = await pg.evaluate("CRATE.MX.order.at(-1)")
    await pg.locator(f'[data-mxrow="{new}"]').scroll_into_view_if_needed()
    await pg.wait_for_timeout(500)
    await t.still("track", f'[data-mxrow="{new}"]', {"S": f'[data-mxsolo="{new}"]'}, pad=2)


async def layers_stills(t):
    row = await mix(t, "all")
    pg = t.page
    for what, tags in (("bass", "warm"), ("drums", "slow, dusty"), ("keys", "warm, dark"), ("horns", "dark, intro")):
        await pg.click(f"{row(what)} .trname")
        await pg.wait_for_timeout(500)
        heart = f"[data-mxfav=\"{TRACK[what]}\"]"
        if await pg.get_attribute(heart, "aria-pressed") != "true":
            await pg.click(heart)
            await pg.wait_for_selector("[data-lypopin]")
            await pg.fill("[data-lypopin]", tags)
            if what == "horns":
                await pg.wait_for_timeout(300)
                await t.still("heart", None, {"The heart": heart, "Its tags": "[data-lypopin]"}, at=await span(t, row(what), ".lypop", pad=8))
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(600)
            await pg.click("[data-lypopx]")
        await pg.wait_for_timeout(300)
    await pg.click("#mxlayersbtn")
    await pg.wait_for_selector("#mxlayers .lyrow")
    await pg.wait_for_timeout(700)
    await t.still("panel", None, {}, at=await span(t, "#mxlayers .lyhead", "#mxlayers .lyrow >> nth=-1", pad=10))
    await pg.click('#lytagbar [data-lysel="dark"]')
    await pg.wait_for_timeout(500)
    await t.still("find", None, {"A tag": '#lytagbar [data-lysel="dark"]', "Hear it": "#mxlayers [data-lyaud] >> nth=0"}, at=await span(t, "#mxlayers .lyhead", "#mxlayers .lyrow >> nth=-1", pad=8))
    await t.still("use", None, {"put in": "#mxlayers [data-lyput] >> nth=0", "+ track": "#mxlayers [data-lynew] >> nth=0"}, at=await span(t, "#mxlayers .lyrow >> nth=0", pad=10))


async def sampling_stills(t):
    """For somebody new: a list of voices, then a mix that grows by one part."""
    pg = t.page
    await L.library(t, "Vocals")
    await t.still("vocals", None, {"Vocals": '#shlist .sh-cats button:has-text("Vocals")'}, at=await L.rows(t, 5, "#shlist"))
    row = await mix(t, "all")
    await pg.evaluate("""k=>{const M=CRATE.MX;for(const id of M.order.slice())if(!k.includes(id)){const b=document.querySelector(`[data-mxrow="${id}"] [data-mxmute="${id}"]`);if(b&&!M.slots[id].mute)b.click()}}""", [TRACK["voice"], TRACK["drums"]])
    await pg.wait_for_timeout(800)
    await t.still("stems", None, {"A voice": f"{row('voice')} .trname", "Drums": f"{row('drums')} .trname"}, at=await span(t, row("voice"), row("drums"), pad=2))
    await top(t)
    await t.still("tempo", None, {"Tempo": "#mxbpm"}, at=await span(t, "#mxplay", "#mxbpm", "#mxkey", "#mxgroove", pad=8, right=560))
    await edit(t, row("voice"), "pitch")
    await t.still("pitch", None, {"Semitones": ".trdock >> text=/^Semitones/"}, at=await span(t, row("voice"), ".trdock"))
    await pg.keyboard.press("Escape")
    await mix(t, "all")
    await t.still("loop", None, {"+ Snapshot": "#sncap"}, at=await span(t, "#mxlayersbtn", "#snbar", row("keys"), right=T.PW - 8))


async def vary_stills(t):
    pg = t.page
    top_, _ = await I.start(t, "slicer")
    row = f'[data-mxrow="{top_}"]'
    await t.still("before", None, {}, at=await span(t, row, pad=0))
    await menu(t, row)
    await pg.click(f'[data-mxvary="{top_}"]')
    await pg.wait_for_selector(".mxv .mxv-rows")
    for _ in range(8):      # (a set with an idea in more than one place)
        await pg.wait_for_timeout(1200)
        if await pg.evaluate("[...document.querySelectorAll('.mxv [data-vk]')].filter(e=>!/^(As it is|Left out)/.test((e.selectedOptions?e.selectedOptions[0]:e).textContent.trim())).length>1"):
            break
        await pg.click('.mxv [data-v="more"]')
    await I.up(t, ".mxv")
    await t.still("list", ".mxv", {}, pad=6)
    await pg.click(".mxv .mxv-hear >> nth=2")
    await pg.wait_for_timeout(6000)
    await t.still("listen", ".mxv", {"It plays": ".mxv .mxv-row.on .mxv-hear"}, pad=6)
    await t.still("choose", None, {"What it does": ".mxv [data-vk] >> nth=2", "Another set": '.mxv [data-v="more"]'}, at=await span(t, ".mxv", pad=6))
    await t.still("keep", None, {"Keep": '.mxv [data-v="keep"]', "Close": '.mxv [data-v="close"]'}, at=await span(t, ".mxv", pad=6))
    await pg.click('.mxv [data-v="close"]')


async def beat_1_stills(t):
    row = await mix(t, "all")
    pg, keys = t.page, row("keys")
    await menu(t, keys)
    item = f'{keys} .trmenu >> text=/^Beat 1/'
    await t.still("open", None, {"Beat 1…": item}, at=await span(t, f"{keys} [data-trmore]", f"{keys} .trmenu", pad=10))
    await pg.click(item)
    await pg.wait_for_selector(".mt-beat:visible")
    await t.until("document.querySelectorAll('.mt-beats i').length>4", 60)
    await pg.wait_for_timeout(2500)
    for name, marks in (("panel", {}), ("move", {"Earlier": '.mt-beat:visible [data-b1="-1"]', "Later": '.mt-beat:visible [data-b1="1"]'}), ("keep", {"That's right": '.mt-beat:visible [data-b1="right"]'})):
        await t.still(name, ".mt-beat:visible", marks, pad=14)
    await pg.click('.mt-beat:visible [data-b1="close"]')


# {tag: its pictures}; its clips and sounds: site_shots_films.FILMS
STILLS = {"vocal-chopper": vocal_chopper_stills, "home": home_stills, "studio": studio_stills, "song-tracks": song_tracks_stills, "snapshots": snapshots_stills, "sound": sound_stills, "dice": dice_stills,
          "groove": groove_stills, "keep": keep_stills, "layers": layers_stills, "vary": vary_stills, "beat-1": beat_1_stills, "sampling": sampling_stills,
          **L.PAGES, **I.PAGES, **X.PAGES, **W.PAGES}
TAGS = sorted({*STILLS, *F.FILMS})


async def main(tag, names):
    bad = []
    from playwright.async_api import async_playwright
    (MEDIA / tag).mkdir(parents=True, exist_ok=True)
    T.CLIPS.mkdir(parents=True, exist_ok=True)
    film, made = F.FILMS.get(tag, (None, set()))
    async with async_playwright() as p:
        for go in (film, STILLS.get(tag)):
            if go is None or names and not (made & set(names) if go is film else set(names) - made):
                continue
            (T.PW, T.PH), high, scale = (FILM, FILM[1], T.W / FILM[0]) if go is film else ((WIDE, T.PH), HIGH, 2)
            b = await p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio", f"--force-device-scale-factor={scale}", f"--window-size={T.PW},{high}"])
            async with Shots(b, tag, names, go is film) as t:
                await go(t)
                if go is film and t.cuts:
                    t.finish()
                bad += t.bad
            await b.close()
    if bad:
        raise SystemExit("\n".join(bad))


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in TAGS:
        raise SystemExit(__doc__ + "\nTags: " + ", ".join(TAGS))
    proc = T.server()
    try:
        asyncio.run(main(sys.argv[1], sys.argv[2:]))
    finally:
        if proc:
            proc.send_signal(signal.SIGINT)
            proc.wait(10)
