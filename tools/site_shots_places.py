"""The website's pictures of Set the beat, Check a mix, the export, Settings, Link, Import, Scout and the first start (tools/site_shots.py runs them).
Each function is one page.

Nothing here leaves the Mac or changes anything outside the video's library: every request to another server is stopped, and what would search
YouTube, join a Link session on your network or import songs is answered here, with made-up songs. Folders are shown as they would be on
anybody's Mac.
"""
import json
import re
import time
from urllib.parse import urlparse

import site_shots_instruments as I
import site_shots_library as L
import trailer as T

MIX = {}      # name: the mix that is open; song: the title of one without a beat; bounces: a mix to check, and the same made ready (site/shots.yml)
MUSIC, SAMPLES = "/Users/you/Music", "/Volumes/Samples/SampleLibrary"


async def here(t):
    """Only the video's own server is asked."""
    ours = urlparse(T.URL).netloc

    async def stop(route):
        url = urlparse(route.request.url)
        await (route.abort() if url.scheme in ("http", "https") and url.netloc != ours else route.fallback())
    await t.ctx.route("**/*", stop)


async def answer(t, pattern, make):
    """Answered here: make(what was sent, or None) -> JSON. The server is not asked."""
    async def go(route):
        await route.fulfill(json=make(route.request.post_data_json if route.request.method == "POST" else None))
    await t.page.route(pattern, go)


async def place(t, name, sub=None):
    await t.open()
    await t.place(name)
    await t.page.wait_for_selector("#shpane:visible" if name != "check" else ".mcbox:visible")
    if sub:
        await t.page.click(f"[data-shsub={sub}]")
    await t.page.wait_for_timeout(1500)
    await I.quiet(t)


async def framed(t, *sels, pad=8):
    """The place of what is in the page inside the page: left, top, width, height."""
    f = t.page.frame_locator(".sh-frame")
    for s in sels:
        await f.locator(s).first.wait_for()
    bb = [await f.locator(s).first.bounding_box() for s in sels]
    x, y = min(b["x"] for b in bb) - pad, min(b["y"] for b in bb) - pad
    return x, y, max(b["x"] + b["width"] for b in bb) + pad - x, max(b["y"] + b["height"] for b in bb) + pad - y


async def inside(t, sel):
    return list(await framed(t, sel, pad=0))


# ---------- a song without a beat

async def set_the_beat(t):
    pg, box = t.page, "dialog.sb"
    await t.open()
    await T.open_mix(t, MIX["name"], I.SNAP["all"])
    await I.quiet(t)
    k = "vocals"
    await pg.click(f'[data-mxrow="{k}"] [data-trmore]')
    await pg.click(f'[data-mxrow="{k}"] [data-mxfind]')
    await pg.fill("#mxq", MIX["song"].split()[0])
    await pg.wait_for_selector(".mxnobeat [data-setbeat]")
    await pg.wait_for_timeout(700)
    await t.still("find", None, {"Set the beat…": ".mxnobeat [data-setbeat]"}, at=await t.span(f'[data-mxrow="{k}"]', ".mxfind", pad=2))
    await pg.click(".mxnobeat [data-setbeat]")
    await pg.wait_for_selector(f"{box} [data-sb=take]:visible", timeout=90000)
    await pg.wait_for_timeout(700)
    await t.still("tap", box, {"Take": f"{box} [data-sb=take]", "Tap": f"{box} [data-sb=tap]"}, pad=0)
    await pg.click(f"{box} [data-sb=take]")
    await pg.wait_for_selector(f"{box} .check:visible")
    await pg.click(f"{box} [data-at=start]")
    await pg.wait_for_timeout(6500)
    await pg.click(f"{box} [data-at=end]")
    await pg.wait_for_timeout(6500)
    if await pg.locator(f"{box} [data-sb=click]").evaluate("b=>!!b.querySelector('rect')"):     # (it goes round: stopped)
        await pg.click(f"{box} [data-sb=click]")
    await pg.wait_for_timeout(500)
    check = await t.span(f"{box} [data-sb=click]", f"{box} [data-sb='nud+']", f"{box} .how", f"{box} [data-sb='one-']", pad=12)
    await t.still("check", None, {"End": f"{box} [data-at=end]", "Tempo by ear": f"{box} [data-sb='nud-']"}, at=check)
    await t.still("one", None, {"Earlier": f"{box} [data-sb='one-']", "Later": f"{box} [data-sb='one+']"}, at=check)
    await pg.click(f"{box} [data-kind=none]")
    await pg.wait_for_selector(f"{box} .wave:visible")
    wave = await pg.locator(f"{box} .wave").bounding_box()
    at = lambda v: wave["x"] + wave["width"] * v      # noqa: E731
    await pg.mouse.move(at(.42), wave["y"] + 40)
    await pg.mouse.down()
    await pg.mouse.move(at(.42 + 11.2 / 208), wave["y"] + 40, steps=8)      # (about four bars at 86)
    await pg.mouse.up()
    await pg.wait_for_timeout(900)
    await t.still("none", box, {"It has none": f"{box} [data-kind=none]", "The stretch": f"{box} .wave", "Add it to the mix": f"{box} [data-sb=fadd]"}, pad=0)
    await pg.click(f"{box} [data-sb=close]")      # (nothing is kept)


# ---------- a finished mix

async def check_a_mix(t):
    pg = t.page
    await place(t, "check")
    x, y, w, h = await t.span(".mchead", "#mcgo", ".sh-mcm >> nth=0", pad=0)
    await t.still("drop", None, {"Drop it here": "#mcdrop"}, at=(x, y, 860, min(h, 370)))
    for name, n in (("answer", 0), ("again", 1)):
        await pg.set_input_files("#mcfile", str(T.ENV.parent / MIX["bounces"][n]))
        await t.until(f"(document.querySelector('.mcfile')||{{textContent:''}}).textContent.startsWith({json.dumps(MIX['bounces'][n])})", 60)
        await pg.wait_for_timeout(1200)
        await pg.evaluate("document.querySelectorAll('.sh-place,.mcbox,.mcbox *').forEach(e=>{if(e.scrollTop)e.scrollTop=0})")
        await t.still(name, None, {"The answer": ".mcsum"}, at=await t.span(".mcsum", ".mcstats", pad=10))
        if n:
            continue
        await pg.click(".mccard .mclive summary >> nth=0")
        await pg.wait_for_timeout(500)
        await t.still("cards", None, {"The verdict": ".mccard >> nth=0 >> .mcv", "How to do it in Live": ".mccard .mclive summary >> nth=0"},
                      at=await t.span(".mccard >> nth=0", ".mccard >> nth=3", pad=8))


async def live_export(t):
    pg, box = t.page, "#mxexmodal"
    await t.open()
    await T.open_mix(t, MIX["name"], I.SNAP["all"])
    await I.quiet(t)
    await pg.click("#mxexport")
    await pg.wait_for_selector(box)
    await pg.wait_for_timeout(2500)
    await t.still("options", box, {"Layout": "#mxexlay", "Effects": "#mxexfx", "Save the set": "#mxexgo"}, pad=12)
    for name, sel, value in (("layout", "#mxexlay", "strip"), ("effects", "#mxexfx", "rendered")):
        values = await pg.eval_on_selector_all(f"{sel} option", "l=>l.map(o=>[o.value,o.textContent])")
        print("   ", name, values)
        if value in [v for v, _ in values]:
            await pg.select_option(sel, value)
            await pg.wait_for_timeout(1500)
        x, y, w, h = await t.span(f"{box} h2", f"{box} .mxexgrid", pad=12)
        await t.still(name, None, {name.capitalize(): sel}, at=(x, y, w, h - 10))
    await pg.click(f"{box} [data-close]")


# ---------- Settings, and the foot of the window

FOLDERS = dict(configured=True, has_library=True, music=MUSIC, library=SAMPLES, free_gb=412, tools=dict(ffmpeg=True, rubberband=True), job=None)


async def settings(t):
    pg = t.page
    await t.ctx.grant_permissions(["midi", "midi-sysex"])
    if t.wants("recent"):      # (something to undo: two samples kept or hidden, and taken back afterward)
        await L.library(t, "Vocals")
        for n, what in ((1, "fav"), (3, "nope"), (4, "fav")):
            await pg.locator(f"#list .sh-row >> nth={n}").hover()
            await pg.click(f"#list .sh-row >> nth={n} >> [data-{what}]")
            await pg.wait_for_timeout(900)
        await t.place("settings")
        await pg.click("[data-shsub=recent]")
        await pg.wait_for_selector("#shrecent button")
        await I.quiet(t)
        await t.still("recent", None, {"Undo": "#shrecent button >> nth=0"}, at=await t.span("#shhost h2, #shhost b", "#actpop", pad=12))
        for _ in range(3):
            if await pg.locator("#shrecent button:not([disabled])").count():
                await pg.click("#shrecent button:not([disabled]) >> nth=0")
                await pg.wait_for_timeout(900)
    await answer(t, "**/api/setup/state", lambda _: FOLDERS)
    await answer(t, "**/api/setup/count", lambda _: dict(n=1240))
    await place(t, "settings")
    await t.still("open", "#shpane", {"Folders": "[data-shsub=folders]", "MIDI controller": "[data-shsub=midi]", "Recent actions": "[data-shsub=recent]"},
                  at=await t.span("#shpane b", "[data-shsub=off]", pad=14))
    await pg.click("[data-shsub=folders]")
    await pg.wait_for_timeout(2500)
    await t.still("folders", None, {"Your songs": await inside(t, "#pickm"), "Your samples": await inside(t, "#pickl")}, at=await framed(t, ".card >> nth=0", ".card >> nth=1", "#save"))
    await pg.click("[data-shsub=midi]")
    await pg.wait_for_selector("#shhost [data-midilearn]")
    await pg.click("#shhost [data-midilearn] >> nth=2")
    await pg.wait_for_timeout(700)
    await t.still("midi", None, {"Learn": "#shhost [data-midilearn] >> nth=0", "It waits for your pad": "#shhost [data-midilearn] >> nth=2"},
                  at=await t.span("#shhost h2", "#shhost [data-midilearn] >> nth=0", "#shhost [data-midilearn] >> nth=8", pad=14))


async def link(t):
    pg, began = t.page, time.time()
    # (a real press joins every Link session on the network: this is what Live would say)
    await answer(t, "**/api/link", lambda _: dict(ok=True, peers=1, tempo=86.0, beat=(time.time() - began) * 86 / 60, playing=False))
    await L.in_sketch(t, "strings", "keys", "bass")
    foot = await t.span("#shtray", pad=0)
    right = (T.PW - 620, foot[1], 620, foot[3])
    await pg.click("#shtray [data-sh=link]")
    await pg.wait_for_selector(".sh-linkbox:visible")
    await pg.click("#pjlink")
    await t.until("/^Live: /.test(document.getElementById('pjlk').textContent)", 20)
    await pg.wait_for_timeout(700)
    await t.still("here", None, {"Link": "#shtray [data-sh=link]", "Follow Live's tempo": "#pjlink"}, at=await t.span(".sh-linkbox", "#shtray .sh-proj", pad=12))
    await pg.keyboard.press("Escape")
    await pg.click("#skplay")
    await pg.wait_for_timeout(2500)
    await I.quiet(t)
    await t.still("play", None, {"The tempo of both": "#shtray .sh-proj .sh-num"}, at=await t.span("#sk", "#shtray", pad=0))
    await pg.evaluate("CRATE.skStop()")
    await t.still("key", None, {"Key": "#shtray .sh-keys, #shtray .sh-proj .sh-pick", "In key": "#shtray .sh-proj .sh-tog"}, at=right)


# ---------- Import and Scout

RUN = dict(id="run", kind="process", target="10 songs", running=True, finished=False, building=False, progress=[4, 10], eta="22 min", samples=104, songs=4, errors=0,
           now="Ada Quill – Night Bus Home", tail=["Ada Quill – Tin Roof: 31 samples", "The Low Tides – Paper Boats: 22 samples", "Ben Ash – Slow Harbor: 27 samples", "Ada Quill – Night Bus Home: listening"])


PLAN = dict(mode="breadth", n=10, artists=9, new_artists=7, genres=[["Soul & R&B", 4], ["Jazz", 3], ["Ambient", 2], ["Pop", 1]],
            examples=["Ada Quill – Night Bus Home", "The Low Tides – Paper Boats", "Ben Ash – Slow Harbor", "Marl & Fen – Salt and Wire", "Ines Vale – Second Window", "Old Harbor Trio – Late Ferry"])


async def importing(t):
    pg = t.page
    await place(t, "import")
    await t.still("ways", "#shpane", {"A link, a file or a folder": "[data-shsub=add]", "Your music folder": "[data-shsub=music]", "Scout": "[data-shsub=Y]"}, at=await t.span("#shpane b", "[data-shsub=past]", pad=14))
    await pg.click("[data-shsub=add]")
    await pg.wait_for_selector("#shhost .im")
    await pg.wait_for_timeout(2500)
    await t.still("what", None, {"Every tool": "#shhost .im label >> nth=0", "Samples only": "#shhost .im label >> nth=1"}, at=await t.span("#shhost .im", pad=12))
    cost = await pg.evaluate("fetch('api/import?own=1').then(r=>r.json())")      # (what a song takes, as the app says it)
    ten = lambda k: dict(songs=10, **{x: 10 * cost[k][x] for x in ("secs", "clean", "gb")})      # noqa: E731
    await answer(t, "**/api/activity/plan", lambda _: dict(PLAN, cost=dict(all=ten("all"), samples=ten("samples"), free=412)))
    await answer(t, "**/api/activity/start", lambda _: dict(error="nothing is imported for a picture"))
    await pg.click("[data-shsub=music]")
    f = pg.frame_locator(".sh-frame")
    await f.locator("#preview").wait_for()
    await pg.wait_for_timeout(1500)
    await f.locator("#n").evaluate("e=>{e.value=10;for(const x of ['input','change'])e.dispatchEvent(new Event(x,{bubbles:true}));const b=e.shProxy&&e.shProxy.querySelector('b');if(b)b.textContent='10'}")
    await f.locator("#preview").click()
    await f.locator("#plan b").first.wait_for()
    await pg.wait_for_timeout(1500)
    await t.still("preview", None, {"Preview": await inside(t, "#preview"), "Start": await inside(t, "#start")}, at=await framed(t, "section.card:has(#preview)", pad=4))
    if t.wants("running"):      # (a run as it looks on its way, on the page's own numbers: nothing is imported for a picture)
        async def running(route):
            r = await route.fetch()
            await route.fulfill(json=dict(await r.json(), jobs=[dict(RUN, started=time.time() - 1080)], paused=None))
        await pg.route("**/api/activity", running)
        await place(t, "import", "running")
        await pg.frame_locator(".sh-frame").locator(".job .bar").wait_for()
        await pg.wait_for_timeout(1200)
        await t.still("running", None, {"How far it is": await inside(t, ".job .bar")}, at=await framed(t, "section.card:has(#jobs)", pad=4))


def find(k, title, channel, query, pct, voice, other, moments, **more):
    return dict(dict(id=f"made-up-{k}", url=f"https://example.invalid/{k}", title=title, channel=channel, query=query, pct=pct, vocal=voice, neg=other, taste=voice * .8, picks=0, mode="voice", style="",
                     status="scored", seen=1, auto=0, mine=None, views=1800 * (9 - k), duration=140 + 31 * k, created_at=time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()), moments=[[m, ""] for m in moments]), **more)


ASKED = "singing in an empty church"
FINDS = [find(1, "Night Bus Home (one voice, one microphone)", "Ada Quill", ASKED, 96, .93, .08, (41, 88, 17)), find(2, "Evening practice, old chapel", "The Low Tides", ASKED, 91, .86, .15, (12, 63, 104)),
         find(3, "Paper Boats, take 3", "Ben Ash", ASKED, 84, .8, .22, (30, 71, 125)), find(4, "Slow Harbor, sung on the stairs", "Marl & Fen", ASKED, 77, .74, .3, (9, 52, 96))]


async def scout(t):
    pg = t.page
    found = []      # (nothing is searched: these finds are made up, and so are the names)

    def said(sent):
        if sent is not None:
            found[:] = FINDS
            return dict(job="scout")
        return dict(results=found, presets=dict(voice=[ASKED, "choir rehearsal", "voice memo of a song", "lullaby, no music", "a cappella cover"], pads=["organ drone", "tape loop, strings"]),
                    learned=dict(added=3, dismissed=2), auto=dict(enabled=False))
    await answer(t, "**/api/ytscout", said)
    await answer(t, "**/api/ytscout/**", lambda _: {})
    await answer(t, "**/api/related-artists", lambda _: dict(artists=[]))
    looks = []

    def job(_):
        if not found:
            return []
        looks.append(1)
        run = len(looks) < 2
        return [dict(id="scout", target=ASKED, running=run, ok=not run, tail=["listening"] if run else ["SUMMARY " + json.dumps(dict(listened=15, already=0, filtered=3, too_short=0, failed=0))])]
    await answer(t, re.compile(r"/api/jobs\?kind=ytscout"), job)
    await answer(t, "**/api/ingest", lambda _: dict(error="nothing is imported for a picture"))
    await place(t, "import", "Y")
    await pg.wait_for_selector("#ytgo")
    await pg.click(".ythead .edrow .sh-pick")
    await pg.wait_for_selector(".sh-menu:visible")
    await pg.wait_for_timeout(400)
    await t.still("for", None, {"Listen for": ".ythead .edrow .sh-pick"}, at=await t.span(".ythead", ".sh-menu:visible", pad=8))
    await pg.keyboard.press("Escape")
    await pg.fill("#ytq", ASKED)
    await pg.click("#ytgo")
    await pg.wait_for_selector("#ytlist .yt >> nth=3")
    await pg.wait_for_timeout(4000)
    await I.quiet(t)
    row = "#ytlist .yt >> nth=0"
    await t.still("search", None, {"What you look for": "#ytq", "Scout": "#ytgo"}, at=await t.span(".ythead", "#ytlist .yt >> nth=2", pad=8))
    one = await t.span(row, pad=8)
    await t.still("moments", None, {"A moment": f"{row} >> [data-ytsnip] >> nth=0", "Its title": f"{row} >> .name a"}, at=one)
    await t.still("more", None, {"More like this": f"{row} >> [data-ytmore]"}, at=one)
    await t.still("add", None, {"Add source": f"{row} >> [data-ytadd]"}, at=one)


# ---------- the first start

async def first(t):
    """The two screens before there is a library."""
    pg = t.page
    new = dict(configured=False, has_library=False, music="", library="/Users/you/SampleLibrary", free_gb=412, tools=dict(ffmpeg=True, rubberband=True), job=None)
    await answer(t, "**/api/setup/state", lambda _: new)
    await answer(t, "**/api/setup/count", lambda _: dict(n=1240))
    await answer(t, "**/api/setup/save", lambda _: {})
    await answer(t, "**/api/setup/start", lambda _: {})
    if t.wants("folders"):
        await pg.goto(T.URL + "setup")
        await pg.fill("#music", MUSIC)
        await pg.press("#music", "Tab")
        await pg.wait_for_selector("#mfound.ok")
        await pg.fill("#lib", SAMPLES)
        await pg.press("#lib", "Tab")
        await pg.evaluate("document.activeElement.blur()")
        await pg.mouse.move(3, 440)
        await pg.wait_for_timeout(700)
        await t.still("folders", None, {"Your songs": "#pickm", "Your samples": "#pickl"}, at=await t.span("h1", "#save", ".card >> nth=1", pad=12))
    if t.wants("size"):
        async def page(route):      # (the same page at another address: at /setup it shows the folders)
            r = await route.fetch(url=T.URL + "setup")
            await route.fulfill(response=r)
        await pg.route("**/first", page)
        new.update(configured=True, music=MUSIC, library=SAMPLES)
        await pg.goto(T.URL + "first")
        await pg.click('[data-n="10"]')
        await pg.mouse.move(3, 440)
        await pg.wait_for_timeout(500)
        await t.still("size", ".card >> nth=1", {"10 songs": '[data-n="10"]', "Start mining": "#start"}, pad=0)


async def start(t):
    if t.wants("library", "pair", "sketch"):
        await L.start(t)
    if t.wants("folders", "size"):
        await first(t)


def alone(page):
    async def go(t):
        await here(t)
        await page(t)
    return go


PAGES = {tag: alone(go) for tag, go in {"set-the-beat": set_the_beat, "check-a-mix": check_a_mix, "live-export": live_export, "settings": settings, "link": link, "import": importing,
                                        "scout": scout, "start": start}.items()}
