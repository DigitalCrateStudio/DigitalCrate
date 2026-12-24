"""The Mixtape's page (static/mixtape.js), in a real browser, muted. The server's answers are a stand-in here (Stand, below:
the agreement in docs/plans/mixtape.md's phase 1 on made-up songs), so nothing is analyzed or rendered and every case can be
had at will: a slow answer, a song that can't be used, a Mixtape saved elsewhere. The library is a page with three samples.

    pytest --ui tests/test_mixtape_ui.py
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
import wave
from urllib.parse import parse_qs, urlparse

import numpy as np
import pytest

from test_ui import _port

pytestmark = pytest.mark.ui

LIBRARY = r'''
import wave
from digitalcrate import config as C
from digitalcrate.browser import ABBR, write_page
from digitalcrate.recat import SUBTYPES
from digitalcrate.db import connect
connect()
S = []
for k, (cat, sub) in enumerate((("Pads & Atmospheres", "Pad"), ("Chords & Keys", "Piano"), ("Percussion", "Kick"))):
    rel = f"s{k}.wav"
    with wave.open(str(C.LIB_ROOT / rel), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(bytes(16000 * 8))
    S.append([f"smp{k}", rel, cat, sub, "free", "8B", "C", 100, 8.0, "Made Up", f"Sample {k}", 0.9, [], "MjI5NTI5", "C", "", 0, 1, 0.5, None, "Jazz", 1, "", "", ""])
write_page(dict(tracks={1: [0, "Made Up", "A Song", "", "An Album"]}, samples=S, born=[0] * 3, loops={}, chords={}, grainy=[], padfound=[], takes=[], sections={},
                words={}, wordless=[], partners=[[], [], []], variants={}, subtypes=SUBTYPES, overridden=[], kits=[], abbr=ABBR))
print("PAGE OK")
'''


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    pytest.importorskip("playwright")
    root = tmp_path_factory.mktemp("mixlib")
    (root / "lib").mkdir()
    (root / "music").mkdir()
    (root / "cfg.toml").write_text(f'music = "{root / "music"}"\nlibrary = "{root / "lib"}"\n')
    env = dict(os.environ, DIGITALCRATE_MUSIC=str(root / "music"), DIGITALCRATE_LIBRARY=str(root / "lib"), DIGITALCRATE_NO_DIALOG="1",
               DIGITALCRATE_CONFIG=str(root / "cfg.toml"), DIGITALCRATE_NO_SCOUT="1", DIGITALCRATE_NO_SLOT="1")
    r = subprocess.run([sys.executable, "-c", LIBRARY], env=env, capture_output=True, text=True)
    assert "PAGE OK" in r.stdout, r.stderr[-2000:]
    port = _port()
    srv = subprocess.Popen([sys.executable, "-m", "digitalcrate", "serve", "--port", str(port), "--no-browser"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    at = f"http://127.0.0.1:{port}/"
    for _ in range(90):
        try:
            urllib.request.urlopen(at + "api/ping", timeout=1)
            break
        except OSError:
            time.sleep(0.5)
    else:
        srv.terminate()
        pytest.fail("server did not start")
    yield at
    srv.terminate()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required", "--mute-audio"])
        yield b
        b.close()


# ------------------------------------------------------------------------------------------------- the stand-in

NAMES = [("The Slow Ferries", "Tin Roof", 118, "Am", "Am"), ("Ada Quill", "Night Bus Home", 123, "Am", "C"), ("Paper Harbor", "Low Tide", 128, "G", "G"),
         ("Ninth Lantern", "Copper Wire", 127, "F#", "F#"), ("Ada Quill", "Salt", 121, "Em", "Em"), ("Moth Parade", "Second Window", 124.5, None, None),
         ("Oslo Pines", "Halfway There", 120, "Dm", "Dm"), ("The Slow Ferries", "Glass Garden", 126, "Bm", "D"), ("Juno Vale", "All the Small Hours", 122, "C", "C"),
         ("Paper Harbor", "Static Bloom", 92, "F", "F"), ("Moth Parade", "Interlude for Rain", None, "Eb", "Eb"), ("Velvet Signal", "Undertow", 125, "Bm", "Bm")]


def wav(secs=6.0, rate=8000):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(int(secs * rate) * 2))
    return b.getvalue()


PLAN_OF_A_SONG = (("Intro", 16, .5), ("Verse", 32, .8), ("Chorus", 16, 1.0), ("Verse", 32, .8), ("Chorus", 24, 1.0), ("Outro", 400, .55))   # name, bars, how full


def sound_of(seed, bar, beat, full):
    """[low, mid, high] of a made-up song, 0..255, at places given in bars, `beat` the part of the beat gone by (0..1)."""
    rng = np.random.default_rng(seed)
    hum = np.convolve(rng.random(len(bar) + 8), np.ones(9) / 9, "valid")[:len(bar)]
    quarter = np.floor(bar * 4) % 4
    low = np.exp(-beat * 6) * (.95 - .2 * (quarter % 2)) + .22 * hum
    mid = .25 + .3 * hum + .55 * np.exp(-beat * 5) * (quarter % 2) + .12 * np.sin(np.pi * bar / 2 + seed)
    high = .5 * np.exp(-np.abs(beat - .5) * 14) + .5 * np.exp(-beat * 12) * (quarter % 2) + .06
    full = np.asarray(full)
    return np.clip(np.stack([low * np.where(full > .6, 1, .45), mid * full, high * (.4 + .6 * full)], -1) * 235, 0, 255).astype(int)


def part_at(bar):
    n = 0
    for name, bars, full in PLAN_OF_A_SONG:
        if bar < n + bars:
            return name, full
        n += bars
    return "Outro", .5


class Stand:
    """Answers /api/mixtape/* as the agreement says. hold: the calls kept waiting until release(); fail: {call: sentence}."""

    def __init__(self, n=12):
        self.songs, self.unread, self.bad, self.saved = {}, set(), {}, {}
        for i in range(1, n + 1):
            artist, title, bpm, a, b = NAMES[(i - 1) % len(NAMES)]
            k = (i - 1) // len(NAMES)
            self.songs[i] = dict(id=i, artist=artist, title=title + (f" {k + 1}" if k else ""), album="An Album", secs=200.0 + 7 * i, bpm=bpm, a=a, b=b, ref=i == 7)
        self.calls, self.hold, self.held, self.fail, self.done, self.clock, self.secs = [], set(), [], {}, [], 0, 6.0
        self.queued, self.salt, self.order, self.over, self.no_parts, self.no_view = [], "", None, (.3, .7), {6, 9}, False

    def __call__(self, route):
        u = urlparse(route.request.url)
        what = u.path.split("/api/mixtape/")[1]
        body = json.loads(route.request.post_data) if route.request.method == "POST" else None
        what = "view" if what == "preview" and body.get("view") else what   # (held and failed by itself)
        self.calls.append((what, body, u.query))
        go = lambda: self.answer(route, what, body, parse_qs(u.query))  # noqa: E731
        if what in self.hold:
            self.held.append((what, go))
        else:
            go()

    def release(self, k=0):
        from playwright.sync_api import Error
        try:
            self.held.pop(k)[1]()
        except Error:   # (the page let go of it meanwhile)
            pass

    def of(self, what):
        return [c[1] for c in self.calls if c[0] == what]

    def picture(self, a, b):
        """The view of the agreement's Addition 1: both songs on the file's clock, leaning to the tempo they meet at."""
        x, y, secs = self.songs[a]["bpm"] or 100, self.songs[b]["bpm"] or 100, self.secs
        o0, o1 = (v * secs for v in self.over)
        on = abs(x / y - 1) * 50 <= 4 and self.songs[a]["bpm"] and self.songs[b]["bpm"]
        meet, g = (x + y) / 2, .6 * o0
        tempo = [[0, x], [o0 - g, x], [o0, meet], [o1, meet], [o1 + g, y], [secs, y]] if on else [[0, x], [o1, x], [o1, y], [secs, y]]
        t = np.arange(int(secs * 50)) / 50

        def side(i, own, t0, t1, bar0, level, bass):
            clock = np.interp(t, *zip(*tempo)) if on else np.full(len(t), own)
            beats = np.cumsum(clock) / 3000
            beats -= np.interp(o0, t, beats) - bar0 * 4
            full = [part_at(v)[1] for v in beats / 4]
            peaks = sound_of(i, beats / 4, beats % 1, full)
            peaks[(t < t0) | (t > t1)] = 0
            at = lambda n: float(np.interp(n, beats, t))  # noqa: E731
            whole = [n for n in range(int(np.ceil(beats[0])), int(beats[-1]) + 1) if t0 - .01 <= at(n) <= t1 + .01]
            parts, n = [], 0
            for name, bars, _ in PLAN_OF_A_SONG:
                p, q = at(4 * n), at(4 * (n + bars))
                n += bars
                if min(q, t1) - max(p, t0) > .1:
                    parts.append({"from": max(p, t0), "to": min(q, t1), "name": name})
            return {"peaks": peaks.tolist(), "from": t0, "to": t1, "bars": [[at(k), k // 4 + 1] for k in whole if k % 4 == 0], "beats": [at(k) for k in whole], "level": level, "bass": bass,
                    "parts": [] if i in self.no_parts else parts, "voice": None if i in self.no_parts else [[p["from"], p["to"] - .1 * secs / 10] for p in parts if p["name"] != "Intro"][:1]}
        m = (o0 + o1) / 2
        w = (o1 - o0) / 16
        return dict(rate=50, a=side(a, x, 0, o1, 96, [[o0, 1], [m, 1], [o1, 0]], [[m - w, 1], [m + w, 0]] if on else [[0, 1]]), b=side(b, y, o0, secs, 0, [[o0, 0], [m, 1]], [[m - w, 0], [m + w, 1]] if on else [[0, 1]]),
                    swap=[m - w, m + w] if on else None, tempo=tempo)

    def do_shapes(self, body, q):
        out = {}
        for i in map(int, q["ids"][0].split(",")):
            s = self.songs[i]
            bar = 240 / s["bpm"] if s["bpm"] else 2.0
            n = int(s["secs"] / bar)
            f = np.array([part_at(k if k < n - 20 else 200)[1] for k in range(n)])
            rng = np.random.default_rng(i)
            out[i] = dict(secs=s["secs"], bars=n, at=[k * bar for k in range(n)], bands=(np.stack([f, f * .8, f * .5], -1) * (190 + 60 * rng.random((n, 1)))).astype(int).tolist(), parts=[], voice=None)
        return dict(shapes=out)

    def answer(self, route, what, body, q):
        if what in self.fail:
            return route.fulfill(status=400, json={"error": self.fail[what]})
        r = getattr(self, "do_" + what.split("/")[0])(body, q)
        if isinstance(r, bytes):
            return route.fulfill(body=r, content_type="audio/wav")
        route.fulfill(status=r.pop("_status", 200), json=r)

    def row(self, i):
        s = self.songs[i]
        return dict({k: s[k] for k in ("id", "artist", "title", "album", "secs", "ref")}, read=i not in self.unread, why=None)

    def do_songs(self, body, q):
        if "ids" in q:
            return dict(songs=[self.row(int(i)) for i in q["ids"][0].split(",") if int(i) in self.songs], total=0)
        w, off, n = q.get("q", [""])[0].lower(), int(q["offset"][0]), int(q["n"][0])
        l = sorted((s for s in self.songs.values() if w in f"{s['artist']} {s['album']} {s['title']}".lower()), key=lambda s: (s["artist"], s["title"], s["id"]))
        return dict(songs=[self.row(s["id"]) for s in l[off:off + n]], total=len(l))

    def do_read(self, body, q):
        if body:
            self.queued += [i for i in body["ids"] if i in self.unread]
        left = [i for i in dict.fromkeys(self.queued) if i in self.unread]
        return dict(doing=left[0] if left else None, left=len(left), done=self.done, failed={str(k): v for k, v in self.bad.items()})

    def read(self, i, bad=None):  # a song has been read
        self.unread.discard(i)
        if bad:
            self.bad[i] = bad
        else:
            self.done.append(i)

    def judge(self, st, not_placed=()):
        def song(i):
            s, sem = self.songs[i], st["semis"].get(str(i), 0)
            k = lambda n: n and dict(name=n, camelot="8B", sure=1.0)  # noqa: E731
            return dict(track=i, artist=s["artist"], title=s["title"], duration=s["secs"], semis=sem, change=0.0, how="as is", say="1 semitone up, its tempo kept" if sem else "as recorded",
                        tempo=dict(bpm=s["bpm"], played=s["bpm"], grid="steady" if s["bpm"] else "none"),
                        key=dict(start=k("G" if sem else s["a"]), end=k("G" if sem else s["b"]), start_was=k(s["a"]), end_was=k(s["b"]), unsure=s["a"] is None))

        def join(a, b):
            x, y = self.songs[a]["bpm"], self.songs[b]["bpm"]
            far = abs(x / y - 1) * 50 if x and y else 99
            if far > 4:
                say = f"{x:.0f} into {y:.0f}: needs {far:.1f}% of each, the limit is 4%" if x and y else "one of them has no steady beat to match"
                return dict(a=a, b=b, on=False, out=96, into=0, out_s=self.songs[a]["secs"] - 40, into_s=0.0, loop=None, word="Off the beat", blend="fade", bars=None, secs=24.0, tempo=dict(a=x, b=y, meet=None, change_a=0.0, change_b=0.0),
                            why=[dict(what="tempo", cost=1.6, say=say, size="big"), dict(what="energy", cost=0, say="the energy carries on", size="none")])
            meet, bars = (x + y) / 2, 16 if far < 2.2 else 8
            word = "Easy" if far < 1.3 else "Works" if far < 2.3 else "Rough"
            why = [dict(what="place", cost=.4, say=f"{bars} bars together; " + ("both sing for 2 bars" if word != "Easy" else "nobody sings there"), size="some"),
                   dict(what="tempo", cost=.1, say=f"{x:g} into {y:g}: meet at {meet:.1f}, {far:.1f}% each", size="small"),
                   dict(what="key", cost=.1, say=f"{self.songs[a]['b']} into {self.songs[b]['a']}: close, one note differs", size="small"),
                   dict(what="energy", cost=0, say="the energy carries on", size="none")] + ([dict(what="thin", cost=.1, say="thin in the middle: the second is still in its quiet intro", size="small")] if b == 8 else [])
            return dict(a=a, b=b, on=True, out=96, into=0, out_s=self.songs[a]["secs"] - 50, into_s=0.0, loop=None, word=word, blend="slow", bars=bars, secs=None, tempo=dict(a=x, b=y, meet=meet, change_a=100 * (meet / x - 1), change_b=100 * (meet / y - 1)), why=why)
        ok = [i for i in st["songs"] if i not in self.unread and i not in self.bad]
        both = st["songs"] + st["aside"]
        return dict(order=ok, songs=[song(i) for i in ok], joins=[join(a, b) for a, b in zip(st["songs"], st["songs"][1:]) if a in ok and b in ok], not_placed=list(not_placed), notes=[],
                    words={}, bpm=None, limits=st["limits"], waiting=[i for i in both if i in self.unread], failed={str(i): self.bad[i] for i in both if i in self.bad},
                    length=sum(self.songs[i]["secs"] - 20 for i in ok), songs_aside=[song(i) for i in st["aside"] if i not in self.unread and i not in self.bad])

    def do_plan(self, body, q):
        return dict(state=body["state"], plan=self.judge(body["state"]))

    def do_suggest(self, body, q):
        st = body["state"]
        every = st["songs"] + st["aside"]
        ok = [i for i in every if i not in self.unread and i not in self.bad]
        fits = sorted((i for i in ok if (self.songs[i]["bpm"] or 0) > 110), key=lambda i: self.songs[i]["bpm"])
        out = [dict(track=i, fact="tempo", say="no steady beat found" if not self.songs[i]["bpm"] else "92, and the nearest song is 118: needs 13.3% of each, the limit is 4%") for i in ok if i not in fits]
        st = dict(st, songs=fits + [i for i in every if i not in ok], aside=[x["track"] for x in out], semis={"4": 1} if 4 in fits else {})
        return dict(state=st, plan=self.judge(st, out))

    def do_preview(self, body, q):
        k = f"{body['a']}-{body['b']}{self.salt}"
        r = {"secs": self.secs, "from": 100.0, "over": [self.secs * v for v in self.over], "key": k}
        if not self.no_view:
            r["view"] = self.picture(body["a"], body["b"])
        return r if body.get("view") else dict(r, url=f"/api/mixtape/audio/{k}.wav")

    do_view = do_preview

    def do_audio(self, body, q):
        return wav(self.secs)

    def do_list(self, body, q):
        return dict(mixtapes=[dict(name=k, songs=len(v[0]["songs"]), updated_at=v[1]) for k, v in self.saved.items()])

    def do_open(self, body, q):
        st, at = self.saved[body["name"]]
        return dict(state=st, updated_at=at)

    def do_save(self, body, q):
        was = self.saved.get(body["name"])
        if (was[1] if was else None) != body["expected"]:
            return dict(error="it was changed somewhere else", changed=True, _status=409)
        self.clock += 1
        self.saved[body["name"]] = (body["state"], f"t{self.clock}")
        return dict(updated_at=f"t{self.clock}")

    def do_delete(self, body, q):
        self.saved.pop(body["name"])
        return dict(ok=True)


LISTED = "typeof S!=='undefined'&&document.querySelectorAll('#list .row').length>=3"


def open_page(browser, base, stand, size=(1280, 800), draft=None, go=True):
    ctx = browser.new_context(viewport=dict(width=size[0], height=size[1]))
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.route("**/api/mixtape/**", stand)
    if draft:
        ctx.add_init_script(f"if(!sessionStorage.getItem('put')){{sessionStorage.setItem('put',1);localStorage.setItem('dcMixtape',{json.dumps(json.dumps(draft))})}}")
    pg = ctx.new_page()
    pg.errors, pg.stand = [], stand
    pg.on("pageerror", lambda e: pg.errors.append(f"{e} | {(e.stack or '')[:400]}"))
    pg.goto(base + "Browser.html?shell=2")
    pg.wait_for_function(LISTED + "&&window.SHELL&&SHELL.ready&&SHELL.mixtape", timeout=60000)
    if go:
        pg.click("#shtop [data-sh=mixtape]")
        pg.wait_for_selector("#mixtape:visible")
    return pg


@pytest.fixture
def make(base, browser):
    made = []

    def f(n=12, songs=None, aside=(), size=(1280, 800), stand=None, go=True, **state):
        d = dict(st=dict(dict(v=1, name="", songs=songs, aside=list(aside)), **state), why={}, saved=None) if songs is not None else None
        pg = open_page(browser, base, stand or Stand(n), size, d, go)
        made.append(pg)
        if songs and go:
            settled(pg)
        return pg
    yield f
    for pg in made:
        pg.context.close()
        assert not pg.errors, pg.errors


def order(pg):
    return pg.evaluate("SHELL.mixtape.state.songs")


def aside(pg):
    return pg.evaluate("SHELL.mixtape.state.aside")


def settled(pg):
    """every two neighbors that can be judged have their line"""
    pg.wait_for_function("(p=>p&&p.order&&!document.querySelector('.mt-gap')||p&&(p.waiting||[]).length||p&&Object.keys(p.failed||{}).length)(SHELL.mixtape.plan)")


def joins(pg):
    return pg.eval_on_selector_all(".mt-join", "l=>l.map(e=>e.dataset.join)")


def playing(pg, k):
    pg.wait_for_function("k=>(h=>h&&h.k===k&&h.s==='play'&&!h.a.paused)(SHELL.mixtape.hearing)", arg=k)


def silent(pg):
    return pg.evaluate("SHELL.mixtape.hearing===null&&players.size===0&&!SK.playing")


def drag(pg, i, to, below=False, drop=True):
    a = pg.locator(f'.mt-song[data-id="{i}"]').bounding_box()
    pg.mouse.move(a["x"] + 90, a["y"] + a["height"] / 2)
    pg.mouse.down()
    pg.mouse.move(a["x"] + 96, a["y"] + a["height"] / 2 + 8, steps=2)
    b = pg.locator(to).bounding_box()
    pg.mouse.move(b["x"] + 90, b["y"] + b["height"] * (.8 if below else .2), steps=4)
    if drop:
        pg.mouse.up()


# --------------------------------------------------------------------------------------------- the place

def test_it_is_in_the_top_bar_after_mashup_and_only_in_the_new_layout(base, browser, make):
    pg = make(go=False)
    assert pg.eval_on_selector_all("#shtop .sh-well button", "l=>l.map(e=>e.textContent)") == ["Library", "Sketches", "Mashup", "Mixtape"]
    assert not pg.stand.calls and not pg.locator("#mixtape").is_visible()   # nothing is asked before it is opened
    pg.click("#shtop [data-sh=mixtape]")
    assert pg.get_attribute("#shtop [data-sh=mixtape]", "aria-current") == "page" and pg.is_visible("#mixtape")
    ctx = browser.new_context()
    old = ctx.new_page()
    asked = []
    old.on("request", lambda r: asked.append(r.url))
    old.goto(base + "Browser.html?shell=1")
    old.wait_for_function(LISTED)
    old.wait_for_timeout(300)
    assert not old.locator("#mixtape,[data-sh=mixtape]").count() and not [u for u in asked if "mixtape" in u]
    ctx.close()


def test_a_page_built_before_it_gets_it_as_served(base):
    """The frame's script loads it, as it does its other parts: nothing about it is written in the page."""
    page = urllib.request.urlopen(base + "Browser.html").read().decode()
    assert "mixtape" not in page and page.count("studio/shell.js") == 1
    assert "'mixtape-view.js','mixtape.js'" in urllib.request.urlopen(base + "studio/shell.js").read().decode()
    for f, kind in (("mixtape.js", "javascript"), ("mixtape-view.js", "javascript"), ("mixtape.css", "css")):
        r = urllib.request.urlopen(base + "studio/" + f)
        assert r.status == 200 and kind in r.headers["Content-Type"]


def test_an_empty_one_says_what_it_is_and_what_to_do(make):
    pg = make()
    text = pg.inner_text(".mt-empty")
    assert "every join" in text and "Suggest an order" in text
    assert pg.is_disabled("[data-mt=suggest]") and pg.is_disabled("[data-mt=save]") and not pg.is_visible(".mt-pane") and not pg.is_visible(".mt-tape") and not pg.is_visible(".mt-un")
    pg.click(".mt-empty [data-mt=add]")
    assert pg.is_visible(".mt-add") and pg.evaluate("document.activeElement.id") == "mtq"


# --------------------------------------------------------------------------------------------- adding, and being read

def test_songs_are_found_ticked_and_added_at_once_and_fill_in_as_they_are_read(make):
    stand = Stand()
    stand.unread = {2, 5}
    pg = make(stand=stand, songs=[1])
    pg.click("[data-mt=add]")
    pg.wait_for_selector(".mt-pick")
    assert pg.locator(".mt-pick").count() == 12 and "In the list" in pg.text_content(".mt-pick.mt-in")
    pg.click(".mt-pick.mt-in")
    assert pg.is_disabled("[data-mt=put]")
    pg.fill("#mtq", "ada quill")
    pg.wait_for_function("document.querySelectorAll('.mt-pick').length===2")
    pg.click(".mt-pick >> nth=0")
    pg.click(".mt-pick >> nth=1")
    pg.fill("#mtq", "low tide")                                   # what is ticked stays ticked through another search
    pg.wait_for_function("document.querySelectorAll('.mt-pick').length===1")
    pg.click(".mt-pick")
    assert pg.inner_text("[data-mt=put]") == "Add 3 songs"
    stand.hold = {"plan"}
    pg.click("[data-mt=put]")
    assert sorted(order(pg)[1:]) == [2, 3, 5] and pg.locator(".mt-songs .mt-song").count() == 4   # there before any answer
    assert "Reading 2 songs" in pg.inner_text(".mt-stat")
    pg.wait_for_timeout(150)
    stand.hold = set()
    stand.release()
    assert stand.of("read")[0] == dict(ids=[i for i in order(pg) if i in (2, 5)], first=True)
    pg.wait_for_function("document.querySelector('.mt-song[data-id=\"3\"]').innerText.includes('128')")
    assert "Reading" in pg.inner_text('.mt-song[data-id="2"]')
    stand.read(2)
    pg.wait_for_function("document.querySelector('.mt-song[data-id=\"2\"]').innerText.includes('Am / C')")
    assert "Reading 1 song" == pg.inner_text(".mt-stat")
    stand.read(5, bad="the file is damaged")
    pg.wait_for_function("document.querySelector('.mt-song[data-id=\"5\"]').innerText.includes('Can’t be used: the file is damaged')")
    assert pg.inner_text(".mt-stat") == "" and 5 in order(pg)     # it stays until it is removed
    pg.click('.mt-song[data-id="5"] [data-mt=remove]')
    assert 5 not in order(pg)


def test_a_reading_that_never_finishes_says_so(make):
    stand = Stand()
    stand.unread = {2}
    stand.do_read = lambda body, q: dict(doing=None, left=0, done=[], failed={})
    pg = make(stand=stand, songs=[1, 2])
    pg.wait_for_function("document.querySelector('.mt-song[data-id=\"2\"]').innerText.includes('did not finish')", timeout=15000)


def test_a_long_catalog_comes_in_pages_and_a_late_search_is_dropped(make):
    stand = Stand(450)
    pg = make(stand=stand)
    pg.click(".mt-tools [data-mt=add]")
    pg.wait_for_function("document.querySelectorAll('.mt-pick').length===200")
    for want in (400, 450):
        pg.evaluate("(e=>{e.scrollTop=e.scrollHeight})(document.querySelector('.mt-al'))")
        pg.wait_for_function(f"document.querySelectorAll('.mt-pick').length==={want}")
    stand.hold = {"songs"}
    pg.fill("#mtq", "salt")
    pg.wait_for_timeout(250)
    pg.fill("#mtq", "undertow 29")
    pg.wait_for_timeout(250)
    assert len(stand.held) == 2
    stand.release(1)
    pg.wait_for_function("document.querySelectorAll('.mt-pick').length===1")
    stand.release(0)
    pg.wait_for_timeout(200)
    assert "Undertow 29" in pg.inner_text(".mt-al") and pg.locator(".mt-pick").count() == 1
    pg.click(".mt-pick")
    pg.keyboard.press("Escape")
    assert not pg.is_visible(".mt-add") and pg.is_visible("#mixtape")


# --------------------------------------------------------------------------------------------- the list and its lines

def test_a_line_says_only_what_is_unusual_and_the_selected_one_says_it_all(make):
    pg = make(songs=[1, 2, 6, 4, 8, 1 + 9, 3], semis={"4": 1})
    line = lambda k: pg.inner_text(f'.mt-join[data-join="{k}"]').replace("\n", " ").strip()  # noqa: E731
    assert line("1>2") == "Works meets at 120.5 · both sing"
    assert line("2>6") == "Easy"                                    # 0.6% each: nothing to say
    assert line("6>4") == "Easy meets at 125.8 · +1" and line("4>8") == "Easy thin in the middle" and line("8>10") == "Off the beat fade over 24 seconds"
    assert "Unclear" in pg.inner_text('.mt-song[data-id="6"]') and "F# → G" in pg.inner_text('.mt-song[data-id="4"]')
    pane = pg.inner_text(".mt-pane")                                # the first is selected from the start
    assert pg.evaluate("SHELL.mixtape.current") == "1>2" and "16 bars · first 2.1% faster, second 2.0% slower" in pane and "Tin Roof" in pane and "Night Bus Home" in pane
    assert all(w in pane for w in ("Tempo", "118 into 123: meet at 120.5, 2.0% each", "Am into Am: close", "The energy carries on"))
    pg.click('.mt-join[data-join="8>10"] .mt-line')
    pane = pg.inner_text(".mt-pane")
    assert "Fade over 24 seconds" in pane and "the limit is 4%" in pane and pg.locator(".mt-join.mt-cur").get_attribute("data-join") == "8>10"
    assert len({pg.locator(f".mt-join .{c} .mt-mk").first.inner_html() for c in ("mt-easy", "mt-works", "mt-off")}) == 3   # not by color alone
    assert not re.search(r"score|cost|match", pg.inner_text("#mixtape"), re.I)
    assert re.match(r"\d+ min · 7 songs", pg.inner_text(".mt-sum"))


def test_suggest_puts_them_in_order_and_undo_brings_the_old_one_back(make):
    pg = make(songs=[3, 1, 10, 2, 4, 11])
    pg.click("[data-mt=suggest]")
    pg.wait_for_function("SHELL.mixtape.state.aside.length===2")
    assert order(pg) == [1, 2, 4, 3] and aside(pg) == [10, 11]
    assert "needs 13.3% of each, the limit is 4%" in pg.inner_text('.mt-song[data-id="10"]') and "No steady beat found" in pg.inner_text('.mt-song[data-id="11"]')
    assert "F# → G" in pg.inner_text('.mt-song[data-id="4"]')
    pg.click("[data-mt=undo]")
    assert order(pg) == [3, 1, 10, 2, 4, 11] and aside(pg) == []
    pg.click("[data-mt=redo]")
    assert order(pg) == [1, 2, 4, 3] and "13.3%" in pg.inner_text('.mt-song[data-id="10"]')


def test_a_suggestion_that_comes_after_a_change_is_left_out(make):
    pg = make(songs=[3, 1, 2])
    pg.stand.hold = {"suggest"}
    pg.click("[data-mt=suggest]")
    assert "Working out an order" in pg.inner_text(".mt-stat")
    pg.click('.mt-song[data-id="2"]', position=dict(x=200, y=10))
    pg.hover('.mt-song[data-id="2"]')
    pg.click('.mt-song[data-id="2"] [data-mt=remove]')
    pg.stand.release()
    pg.wait_for_function("document.getElementById('toast').textContent.includes('left out')")
    assert order(pg) == [3, 1] and pg.is_enabled("[data-mt=suggest]")


# --------------------------------------------------------------------------------------------- moving

def test_a_song_is_dragged_to_another_place_and_nothing_else_moves(make):
    pg = make(songs=[1, 2, 3, 4, 5])
    n = len(pg.stand.of("plan"))
    drag(pg, 5, '.mt-song[data-id="2"]')
    assert order(pg) == [1, 5, 2, 3, 4]
    settled(pg)
    assert joins(pg) == ["1>5", "5>2", "2>3", "3>4"] and pg.stand.of("plan")[-1]["state"]["songs"] == [1, 5, 2, 3, 4] and len(pg.stand.of("plan")) == n + 1
    drag(pg, 1, '.mt-song[data-id="4"]', below=True)
    assert order(pg) == [5, 2, 3, 4, 1]
    drag(pg, 5, '.mt-song[data-id="3"]', drop=False)
    assert pg.is_visible(".mt-mark") and pg.is_visible(".mt-ghost")
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert order(pg) == [5, 2, 3, 4, 1] and not pg.locator(".mt-ghost,.mt-mark").count()
    pg.keyboard.press("Meta+z")
    pg.keyboard.press("Meta+z")
    assert order(pg) == [1, 2, 3, 4, 5]                            # one step for each drag
    pg.focus('.mt-song[data-id="1"] .mt-grip')
    pg.keyboard.press("Alt+ArrowDown")
    pg.keyboard.press("Alt+ArrowDown")
    assert order(pg) == [2, 3, 1, 4, 5]


def test_a_song_goes_into_not_placed_and_back(make):
    pg = make(songs=[1, 2, 3])
    a = pg.locator('.mt-song[data-id="2"]').bounding_box()
    pg.mouse.move(a["x"] + 90, a["y"] + 15)
    pg.mouse.down()
    pg.mouse.move(a["x"] + 90, a["y"] + 40, steps=3)
    b = pg.locator(".mt-aside").bounding_box()                     # (empty, it shows while a song is held)
    pg.mouse.move(b["x"] + 90, b["y"] + 25, steps=3)
    pg.mouse.up()
    assert order(pg) == [1, 3] and aside(pg) == [2] and "You left it out" in pg.inner_text(".mt-aside")
    settled(pg)
    assert "123" in pg.inner_text('.mt-aside .mt-song[data-id="2"]')
    drag(pg, 2, '.mt-song[data-id="1"]')
    assert order(pg) == [2, 1, 3] and aside(pg) == [] and not pg.is_visible(".mt-aside")


def test_late_plans_never_overwrite_newer_ones(make):
    pg = make(songs=[1, 2, 3, 4])
    pg.stand.hold = {"plan"}
    for i in (4, 3):
        pg.hover(f'.mt-song[data-id="{i}"]')
        pg.click(f'.mt-song[data-id="{i}"] [data-mt=remove]')
        pg.wait_for_timeout(120)
    assert len(pg.stand.held) == 2
    pg.stand.release(1)
    pg.wait_for_function("SHELL.mixtape.plan.order.length===2")
    pg.stand.release(0)
    pg.wait_for_timeout(200)
    assert pg.evaluate("SHELL.mixtape.plan.order") == [1, 2] and joins(pg) == ["1>2"]


def test_a_plan_that_fails_says_so_and_can_be_asked_again(make):
    pg = make(songs=[1, 2, 3])
    pg.stand.fail = {"plan": "the songs could not be judged"}
    pg.hover('.mt-song[data-id="3"]')
    pg.click('.mt-song[data-id="3"] [data-mt=remove]')
    pg.wait_for_selector(".mt-note:visible")
    assert "The songs could not be judged" in pg.inner_text(".mt-note")
    pg.stand.fail = {}
    pg.click(".mt-note button")
    pg.wait_for_selector(".mt-note", state="hidden")
    assert order(pg) == [1, 2]


# --------------------------------------------------------------------------------------------- hearing

def test_a_join_plays_stops_and_shows_where_the_two_overlap(make):
    pg = make(songs=[1, 2, 3])
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    playing(pg, "1>2")
    bar = pg.locator(".mt-pic").bounding_box()
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>.2")
    assert pg.is_visible(".mt-pic .mt-now") and pg.is_visible(".mt-tape .mt-now")
    pg.mouse.click(bar["x"] + bar["width"] * .8, bar["y"] + 10)
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>4.6")
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    assert silent(pg)
    pg.stand.secs = 0.4
    pg.stand.salt = "x"                                             # (another sound: another key)
    drag(pg, 3, '.mt-song[data-id="1"]')
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    playing(pg, "1>2")
    pg.wait_for_function("SHELL.mixtape.hearing===null")            # to its end, then it is over


def test_the_next_join_is_prepared_ahead_and_walks_down_the_list(make):
    pg = make(songs=[1, 2, 3, 4])
    pg.wait_for_function("SHELL.mixtape.current==='1>2'")
    pg.wait_for_timeout(600)
    ahead = pg.stand.of("preview")
    assert [(p["a"], p["b"], p.get("ahead")) for p in ahead] == [(1, 2, True), (2, 3, True)]
    n = len(pg.stand.calls)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.click("[data-mt=next]")
    playing(pg, "2>3")
    pg.wait_for_timeout(500)
    later = [(w, b.get("a"), b.get("ahead")) for w, b, _ in pg.stand.calls[n:] if w == "preview"]
    assert later == [("preview", 3, True)]                          # both were there already: only the one after is asked for
    pg.click("[data-mt=next]")
    playing(pg, "3>4")
    assert pg.is_disabled("[data-mt=next]")


def test_one_that_is_not_ready_says_it_is_being_prepared_and_a_failure_is_told(make):
    stand = Stand()
    stand.hold = {"preview"}
    pg = make(stand=stand, songs=[1, 2, 3])
    pg.click('.mt-join[data-join="2>3"] .mt-play')
    pg.wait_for_selector('.mt-join[data-join="2>3"].mt-wait .mt-spin:visible')
    assert "Preparing the sound" in pg.inner_text(".mt-hd")
    drawn(pg, "2>3")                                                # its picture is there meanwhile
    pg.click('.mt-join[data-join="1>2"] .mt-play')                  # another is wanted instead: the first, when it comes, stays silent
    pg.wait_for_timeout(100)
    for k in [k for k, h in enumerate(stand.held)][::-1]:
        stand.release(k)
    playing(pg, "1>2")
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    stand.hold, stand.fail = set(), {"preview": "no room left on the disk"}
    drag(pg, 3, '.mt-song[data-id="1"]')
    settled(pg)
    pg.click('.mt-join[data-join="3>1"] .mt-play')
    pg.wait_for_selector(".mt-pane.mt-err")
    assert "No room left on the disk" in pg.inner_text(".mt-hd")
    stand.fail = {}
    pg.click("[data-mt=hear]")
    playing(pg, "3>1")


def test_only_one_thing_sounds_and_leaving_stops_it(make):
    pg = make(songs=[1, 2, 3])
    pg.evaluate("toggle(0,null)")
    pg.wait_for_function("players.size===1")
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    playing(pg, "1>2")
    assert pg.evaluate("players.size") == 0
    pg.evaluate("window.heard=SHELL.mixtape.hearing.a;toggle(0,null)")   # a sample starts: the join stops
    assert pg.evaluate("heard.paused&&SHELL.mixtape.hearing===null&&players.size===1")
    pg.evaluate("stopAll()")
    for place in ("library", "mashup", "settings"):
        pg.click("#shtop [data-sh=mixtape]")
        pg.click('.mt-join[data-join="1>2"] .mt-play')
        playing(pg, "1>2")
        pg.evaluate("window.heard=SHELL.mixtape.hearing.a")
        pg.click(f"#shtop [data-sh={place}]")
        assert pg.evaluate("heard.paused") and silent(pg) and not pg.is_visible("#mixtape"), place
    pg.click("#shtop [data-sh=mixtape]")
    pg.stand.hold, pg.stand.salt = {"preview"}, "y"
    pg.hover('.mt-song[data-id="3"]')
    pg.click('.mt-song[data-id="3"] [data-mt=remove]')
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    pg.click("#shtop [data-sh=library]")                            # left while it was being prepared: it never starts
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_timeout(300)
    assert silent(pg)


# --------------------------------------------------------------------------------------------- the pictures

def drawn(pg, k=None):
    """the picture of a join (the current one) is on screen"""
    pg.wait_for_function("k=>(p=>p.data&&p.data.k===(k||SHELL.mixtape.current)&&document.querySelector('.mt-layer canvas'))(SHELL.mixtape.picture)", arg=k)


# how many rows of the picture are solid at a time of the file, above and below the center line
SOLID = """t=>{const p=SHELL.mixtape.picture,c=document.querySelector('.mt-layer canvas'),s=c.width/parseFloat(c.style.width),n=6,x=Math.round((t-p.left)*p.scale*s),d=c.getContext('2d').getImageData(x,0,n,c.height).data;
 const top=66*s,mid=top+(c.height-32*s-top)/2,out=[0,0];for(let y=0;y<c.height;y++)for(let i=0;i<n;i++){const o=(y*n+i)*4;if(d[o+3]>240&&y>top&&y<c.height-34*s&&Math.abs(y-mid)>2)out[y<mid?0:1]++}return out.map(v=>v/n/s)}"""


def test_the_picture_of_a_join_is_there_before_its_sound(make):
    stand = Stand()
    stand.hold, stand.secs = {"preview"}, 60.0
    pg = make(stand=stand, songs=[1, 2, 3])
    drawn(pg, "1>2")
    said = pg.evaluate("SHELL.mixtape.picture.said")
    assert {"118", "meets at 120.5", "123", "Bass changes hands", "Verse", "Intro", "97", "1"} <= set(said)
    assert pg.evaluate("SHELL.mixtape.picture.data.view.a.peaks.length") == 3000 and pg.evaluate("(c=>c.width/parseFloat(c.style.width))(document.querySelector('.mt-layer canvas'))") >= 1
    before, late, after = (pg.evaluate(SOLID, t) for t in (10, 41, 55))
    assert before[0] > 20 and before[1] == 0                        # the old song alone, above
    assert after[0] == 0 and after[1] > 20                          # the new one alone, below
    assert late[0] < before[0] / 3 and late[1] > 10                 # near the end the old one is mostly turned down
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    drawn(pg, "2>3")
    assert "meets at 125.5" in pg.evaluate("SHELL.mixtape.picture.said") and "Low Tide" in pg.inner_text(".mt-cb")


def test_a_song_without_known_parts_and_a_join_off_the_beat_are_drawn_too(make):
    pg = make(songs=[6, 9, 10])
    drawn(pg)
    assert not {"Intro", "Verse"} & set(pg.evaluate("SHELL.mixtape.picture.said")) and not pg.is_visible(".mt-kv")
    pg.click('.mt-join[data-join="9>10"] .mt-line')
    drawn(pg, "9>10")
    said = pg.evaluate("SHELL.mixtape.picture.said")
    assert "Bass changes hands" not in said and not [w for w in said if "meets" in w] and "92" in said


def test_a_closer_look_shows_four_bars_and_goes_along_without_drawing_again(make):
    stand = Stand()
    stand.secs = 60.0
    pg = make(stand=stand, songs=[1, 2, 3])
    drawn(pg)
    whole = pg.evaluate("SHELL.mixtape.picture.scale")
    pg.click("[data-mt=closer]")
    bars = pg.evaluate("(p=>document.querySelector('.mt-pic').clientWidth/p.scale/(240/120.5))(SHELL.mixtape.picture)")
    assert 4 <= bars <= 4.6 and pg.inner_text("[data-mt=closer]") == "Whole join"
    box = pg.locator(".mt-pic").bounding_box()
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.evaluate("SHELL.mixtape.hearing.a.currentTime=20;window.made=0;{const c=document.createElement;document.createElement=function(n){if(n==='canvas')made++;return c.apply(this,arguments)}};0")
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>20.2")
    pg.evaluate("window.made=0;window.left0=SHELL.mixtape.picture.left")
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>21.4")
    assert pg.evaluate("made") <= 1 and pg.evaluate("SHELL.mixtape.picture.left>left0+.5") and pg.evaluate("SHELL.mixtape.picture.tiles") <= 5
    pg.keyboard.press(" ")
    pg.mouse.move(box["x"] + 300, box["y"] + 100)
    left = pg.evaluate("SHELL.mixtape.picture.left")
    pg.mouse.down()
    pg.mouse.move(box["x"] + 200, box["y"] + 100, steps=4)          # held and pulled, it moves; that is no click
    pg.mouse.up()
    assert pg.evaluate("SHELL.mixtape.picture.left") > left and silent(pg)
    pg.keyboard.press("Escape")
    assert pg.evaluate("SHELL.mixtape.picture.scale") == pytest.approx(whole)
    pg.keyboard.down("Meta")
    pg.mouse.wheel(0, -300)
    pg.keyboard.up("Meta")
    pg.wait_for_function("w=>SHELL.mixtape.picture.scale>w*1.5", arg=whole)


def test_a_late_picture_is_dropped_and_one_that_fails_leaves_the_sound(make):
    stand = Stand()
    stand.hold = {"view", "preview"}
    pg = make(stand=stand, songs=[1, 2, 3])
    pg.wait_for_timeout(200)
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    pg.wait_for_timeout(200)
    late = [k for k, h in enumerate(stand.held) if h[0] == "view"]
    assert len(late) == 2
    stand.release(late[1])
    drawn(pg, "2>3")
    stand.release(late[0])
    pg.wait_for_timeout(150)
    assert pg.evaluate("SHELL.mixtape.picture.data.k") == "2>3"
    stand.hold, stand.fail, stand.no_view = set(), {"view": "the songs could not be drawn"}, True
    drag(pg, 3, '.mt-song[data-id="1"]')
    settled(pg)
    pg.click('.mt-join[data-join="3>1"] .mt-line')
    pg.wait_for_function("document.querySelector('.mt-hd').innerText.includes('No picture of it. The songs could not be drawn')")
    pg.click("[data-mt=hear]")
    playing(pg, "3>1")


def test_the_whole_mixtape_is_one_strip_and_a_click_on_it_selects_a_join(make):
    pg = make(songs=[1, 2])
    assert not pg.is_visible(".mt-tape")                            # (two songs are one join: it is shown already)
    pg = make(songs=[1, 2, 3, 10, 5])
    drawn(pg)
    d = pg.evaluate("(({songs,joins,secs})=>({songs:songs.map(s=>[s.id,s.from,s.to,s.hue]),joins:joins.map(j=>[j.k,j.from,j.to,j.word,j.cur]),secs}))(SHELL.mixtape.tape.data)")
    assert [s[0] for s in d["songs"]] == [1, 2, 3, 10, 5] and [s[3] for s in d["songs"]] == ["a", "b", "", "", ""] and [j[4] for j in d["joins"]] == [True, False, False, False]
    assert all(a[2] == b[2] and b[1] < a[2] for a, b in zip(d["songs"], d["joins"])) and d["songs"][-1][2] == d["secs"]   # each join lies at the end of its song
    box = pg.locator(".mt-tape").bounding_box()
    k, a, b = d["joins"][2][:3]
    pg.mouse.click(box["x"] + (a + b) / 2 / d["secs"] * box["width"], box["y"] + 40)
    assert k == "3>10" and pg.evaluate("SHELL.mixtape.current") == k
    drawn(pg, k)


def test_a_songs_small_waveform_marks_what_is_heard(make):
    pg = make(songs=[1, 2, 3], aside=[10])
    pg.wait_for_function("document.querySelectorAll('.mt-sm').length===4")
    heard, skipped = (pg.eval_on_selector_all(f'.mt-song[data-id="1"] .mt-sm {p}', "l=>l[0].getAttribute('d').split('M').length") for p in ("path:not(.mt-skip)", ".mt-skip"))
    assert heard > 4 * skipped > 8
    assert pg.get_attribute('.mt-song[data-id="10"] .mt-sm path:not(.mt-skip)', "d") == ""


def test_one_opened_fresh_shows_what_is_not_placed_and_why(make):
    stand = Stand()
    stand.saved["Late Drive"] = (dict(v=1, name="Late Drive", songs=[1, 2], aside=[10]), "t1")
    say = "92, and the nearest song is 118: needs 13.3% of each, the limit is 4%"
    stand.do_plan = lambda body, q: dict(state=body["state"], plan=stand.judge(body["state"], [dict(track=i, fact="tempo", say=say) for i in body["state"]["aside"]]))
    pg = make(stand=stand)
    pick(pg, "Late Drive")
    pg.wait_for_selector('.mt-aside .mt-song[data-id="10"]')
    settled(pg)
    text = pg.inner_text('.mt-song[data-id="10"]')
    assert say in text and "\n92\n" in text and "\nF\n" in text


@pytest.mark.parametrize("width,beside", [(1000, False), (1280, True), (1700, True)])
def test_the_list_and_the_join_stand_side_by_side_where_there_is_room(make, width, beside):
    pg = make(songs=[1, 2, 3, 4, 5], size=(width, 860))
    drawn(pg)
    side, pane = pg.locator(".mt-side").bounding_box(), pg.locator(".mt-pane").bounding_box()
    if beside:
        assert pane["x"] > side["x"] + side["width"] and .36 < side["width"] / (side["width"] + pane["width"]) < .44 and abs(pane["y"] - side["y"]) < 1
    else:
        assert side["y"] >= pane["y"] + pane["height"] and side["width"] == pane["width"]
    pic, why = pg.locator(".mt-pic").bounding_box(), pg.locator(".mt-why").bounding_box()
    assert pic["height"] >= 270 and pic["width"] > .9 * pane["width"] - 40 and why["y"] >= pic["y"] + pic["height"] and why["y"] + why["height"] <= pane["y"] + pane["height"] + 1


# --------------------------------------------------------------------------------------------- the keyboard

def test_the_keys_walk_play_undo_and_save_here_and_nowhere_else(make):
    pg = make(songs=[1, 2, 3, 4], name="Late Drive")
    cur = lambda: pg.evaluate("SHELL.mixtape.current")  # noqa: E731
    pg.keyboard.press("ArrowDown")
    pg.keyboard.press("ArrowDown")
    pg.keyboard.press("ArrowDown")
    assert cur() == "3>4"
    pg.keyboard.press("ArrowUp")
    assert cur() == "2>3" and pg.evaluate("st.sel==null")
    pg.keyboard.press(" ")
    playing(pg, "2>3")
    pg.keyboard.press("ArrowDown")                                  # sounding, it goes on with the one walked to
    playing(pg, "3>4")
    pg.keyboard.press(" ")
    assert silent(pg)
    pg.click("[data-mt=undo]", force=True)                          # a button that was clicked does not keep Space
    pg.hover('.mt-song[data-id="4"]')
    pg.click('.mt-song[data-id="4"] [data-mt=remove]')
    pg.keyboard.press("Meta+z")
    assert order(pg) == [1, 2, 3, 4]
    pg.keyboard.press("Shift+Meta+z")
    assert order(pg) == [1, 2, 3]
    pg.keyboard.press("Meta+s")
    pg.wait_for_function("document.querySelector('[data-mt=save]').disabled")
    assert "Late Drive" in pg.stand.saved
    # in a text field they are the field's own
    pg.click("#mtname")
    pg.keyboard.press("End")
    before = cur()
    for k in (" ", "ArrowUp", "ArrowDown", "Meta+s"):
        pg.keyboard.press(k)
    assert cur() == before and silent(pg) and len(pg.stand.of("save")) == 1 and order(pg) == [1, 2, 3]
    pg.keyboard.press("Escape")
    # and in another place they are that place's
    pg.click("#shtop [data-sh=library]")
    for k in ("Meta+z", " ", "ArrowDown", "Meta+s"):
        pg.keyboard.press(k)
    assert order(pg) == [1, 2, 3] and cur() == before and len(pg.stand.of("save")) == 1 and pg.evaluate("SHELL.mixtape.hearing===null")


def test_coming_from_the_mashup_its_keys_do_not_go_on_under_it(make):
    pg = make(songs=[1, 2, 3], go=False)
    pg.click("#shtop [data-sh=mashup]")
    pg.wait_for_function("st.tab==='M'")
    pg.click("#shtop [data-sh=mixtape]")
    settled(pg)
    pg.keyboard.press(" ")
    playing(pg, "1>2")
    assert pg.evaluate("st.tab!=='M'&&!document.body.classList.contains('mash')")


# --------------------------------------------------------------------------------------------- saving, drafts, copying

def test_a_draft_survives_a_reload_and_says_it_is_unsaved(make):
    pg = make(songs=[1, 2, 3])
    drag(pg, 3, '.mt-song[data-id="1"]')
    pg.fill("#mtname", "Late Drive")
    pg.keyboard.press("Enter")
    assert pg.is_visible(".mt-un")
    pg.reload()
    pg.wait_for_function("window.SHELL&&SHELL.ready&&SHELL.mixtape")
    pg.click("#shtop [data-sh=mixtape]")
    settled(pg)
    assert order(pg) == [3, 1, 2] and pg.input_value("#mtname") == "Late Drive" and pg.inner_text(".mt-un") == "Unsaved"
    pg.click("[data-mt=save]")
    pg.wait_for_selector(".mt-un", state="hidden")
    pg.reload()
    pg.wait_for_function("window.SHELL&&SHELL.ready&&SHELL.mixtape")
    pg.click("#shtop [data-sh=mixtape]")
    settled(pg)
    assert not pg.is_visible(".mt-un") and pg.is_disabled("[data-mt=save]")


def pick(pg, text):
    pg.click("[data-mt=menu]")
    pg.click(f".sh-menu button:has-text('{text}')")


def test_save_open_new_and_delete(make):
    pg = make(songs=[1, 2, 3])
    pg.keyboard.press("Meta+s")                                     # without a name it asks for one, and Enter there saves
    assert pg.evaluate("document.activeElement.id") == "mtname"
    pg.keyboard.type("First One")
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.querySelector('[data-mt=save]').disabled")
    assert pg.stand.of("save")[0]["expected"] is None and pg.stand.saved["First One"][0]["songs"] == [1, 2, 3]
    pg.stand.saved["Other"] = (dict(v=1, name="Other", songs=[4, 5], aside=[]), "t9")
    pick(pg, "Other")
    pg.wait_for_function("SHELL.mixtape.state.songs.length===2")
    assert pg.input_value("#mtname") == "Other" and not pg.is_visible(".mt-un") and pg.is_disabled("[data-mt=undo]")
    settled(pg)
    pg.hover('.mt-song[data-id="5"]')
    pg.click('.mt-song[data-id="5"] [data-mt=remove]')
    pick(pg, "New Mixtape")                                         # what is not saved is asked about first
    assert "changes that are not saved" in pg.inner_text(".mt-note") and order(pg) == [4]
    pg.click(".mt-note button:has-text('Cancel')")
    assert order(pg) == [4]
    pick(pg, "New Mixtape")
    pg.click(".mt-note button:has-text('Save')")
    pg.wait_for_function("SHELL.mixtape.state.songs.length===0")
    assert pg.stand.saved["Other"][0]["songs"] == [4]
    pick(pg, "First One")
    pg.wait_for_function("SHELL.mixtape.state.songs.length===3")
    pick(pg, "Delete “First One”")
    pg.wait_for_selector("#mtback")
    assert "First One" not in pg.stand.saved and order(pg) == []
    pg.click("#mtback")
    pg.wait_for_function("SHELL.mixtape.state.songs.length===3")
    assert "First One" in pg.stand.saved and not pg.is_visible(".mt-un")


def test_one_saved_somewhere_else_is_asked_about(make):
    pg = make(songs=[1, 2, 3], name="Late Drive")
    pg.click("[data-mt=save]")
    pg.wait_for_selector(".mt-un", state="hidden")

    def elsewhere():
        pg.stand.clock += 1
        pg.stand.saved["Late Drive"] = (dict(v=1, name="Late Drive", songs=[7, 8], aside=[]), f"t{pg.stand.clock}")
        if order(pg)[0] == 1:
            drag(pg, 3, '.mt-song[data-id="1"]')
        else:
            drag(pg, 1, '.mt-song[data-id="3"]')
        pg.click("[data-mt=save]")
        pg.wait_for_selector(".mt-note:has-text('saved somewhere else')")
    elsewhere()
    assert pg.stand.saved["Late Drive"][0]["songs"] == [7, 8]       # nothing is overwritten by itself
    pg.click(".mt-note button:has-text('Save as a copy')")
    pg.wait_for_selector(".mt-un", state="hidden")
    assert pg.stand.saved["Late Drive 2"][0]["songs"] == [3, 1, 2] and pg.stand.saved["Late Drive"][0]["songs"] == [7, 8]
    pick(pg, "Late Drive")
    pg.wait_for_function("SHELL.mixtape.state.songs[0]===7")
    pg.stand.saved["Late Drive"] = (dict(v=1, name="Late Drive", songs=[9], aside=[]), "t99")
    drag(pg, 8, '.mt-song[data-id="7"]')
    pg.click("[data-mt=save]")
    pg.click(".mt-note button:has-text('Save over it')")
    pg.wait_for_selector(".mt-un", state="hidden")
    assert pg.stand.saved["Late Drive"][0]["songs"] == [8, 7]
    pg.stand.saved["Late Drive"] = (dict(v=1, name="Late Drive", songs=[9], aside=[]), "t100")
    drag(pg, 7, '.mt-song[data-id="8"]')
    pg.click("[data-mt=save]")
    pg.click(".mt-note button:has-text('Open that one')")
    pg.wait_for_function("SHELL.mixtape.state.songs[0]===9")


def test_the_running_order_is_copied_as_text(make):
    pg = make(songs=[1, 2, 6], name="Late Drive")
    pg.click("[data-mt=copy]")
    pg.wait_for_function("document.getElementById('toast').textContent==='Running order copied'")
    assert pg.evaluate("navigator.clipboard.readText()").splitlines() == [
        "Late Drive", "1. The Slow Ferries - Tin Roof · 118 bpm · Am", "2. Ada Quill - Night Bus Home · 123 bpm · Am, ends in C", "3. Moth Parade - Second Window · 124.5 bpm · Key unclear"]


# --------------------------------------------------------------------------------------------- size and sight

def test_sixty_songs_stay_quick(make):
    pg = make(n=60, songs=list(range(1, 61)))
    assert pg.locator(".mt-song").count() == 60 and pg.locator(".mt-join").count() == 59
    t = pg.evaluate("""async()=>{const f=()=>new Promise(r=>requestAnimationFrame(()=>setTimeout(r))),out=[];
      for(let k=0;k<10;k++){const a=performance.now();document.querySelector('.mt-song:nth-child(1) [data-mt=remove]').click();await f();out.push(performance.now()-a)}return out.sort((a,b)=>a-b)[5]}""")
    assert t < 100, t                                               # a change is on screen within a tenth of a second
    pg.keyboard.press("ArrowDown")
    t = pg.evaluate("()=>{const a=performance.now();for(let k=0;k<40;k++)window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown'}));return (performance.now()-a)/40}")
    assert t < 20, t
    assert pg.evaluate("(r=>{const s=document.querySelector('.mt-scroll').getBoundingClientRect(),b=r.getBoundingClientRect();return b.top>=s.top&&b.bottom<=s.bottom})(document.querySelector('.mt-join.mt-cur'))")


@pytest.mark.parametrize("width", [1000, 1280, 1700])
def test_nothing_is_cut_off_and_every_word_can_be_read(make, width):
    from test_shell_ui import FAINT
    pg = make(songs=[3, 1, 10, 2, 6, 4, 11], size=(width, 800), name="Late Drive")
    pg.click("[data-mt=suggest]")
    pg.wait_for_function("SHELL.mixtape.state.aside.length===2")
    pg.click(".mt-line >> nth=1")
    drawn(pg)
    look = "[document.documentElement,...document.querySelectorAll('#shplace,.mt-head,.mt-tools,.mt-scroll,.mt-al,.mt-pane,.mt-body')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.className)"
    assert pg.evaluate(look) == [] and [x for x in pg.evaluate(FAINT) if "mt-" in x] == []
    pg.click(".mt-tools [data-mt=add]")
    pg.wait_for_selector(".mt-pick")
    pg.click(".mt-pick:not(.mt-in) >> nth=1")
    pg.wait_for_timeout(300)
    assert pg.evaluate(look) == []
    assert [x for x in pg.evaluate(FAINT) if "mt-" in x] == []
    assert pg.evaluate("[...document.querySelectorAll('#mixtape button')].map(b=>b.textContent.trim()).filter(t=>t&&!/^[A-Z]/.test(t))") == []
