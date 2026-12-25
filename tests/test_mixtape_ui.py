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
        self.asking, self.shift = 0, {}   # how many second opinions are out; {id: seconds its bars moved by}
        self.beat, self.vague = {}, set()   # {id: how far the user moved beat 1}; songs whose beat 1 the detectors disagree on
        self.into, self.clash = 0, {}   # the bar the new song comes in at, as suggested; {(a, b): the stretch that clashes}

    def shape(self, st, a, b):
        """What a join is: as suggested, or with what the user set (Addition 2), brought to what there is room for."""
        x, y = self.songs[a]["bpm"], self.songs[b]["bpm"]
        far = abs(x / y - 1) * 50 if x and y else 99
        sug = dict(out=96, into=self.into, bars=None if far > 4 else 16 if far < 2.2 else 8, blend="fade" if far > 4 else "slow")
        room = dict(out=[64, 112], into=[0, 64], bars=[] if far > 4 else [4, 8, 16, 24, 32])
        e = next((j for j in st["joins"] if (j["a"], j["b"]) == (a, b)), {})
        now = dict(sug, **{k: v for k, v in e.items() if k in sug})
        now["out"], now["into"] = (min(max(now[k], room[k][0]), room[k][1]) for k in ("out", "into"))
        now["swap"] = e.get("swap", now["bars"] // 2) if now["bars"] and now["blend"] in ("slow", "xfade", "filter") else None
        say = dict(slow="both are full there, so they can stay long", xfade="short enough for two voices", filter="the first ends bright", echo="it stops on a phrase", cut="the second starts with a bang", fade="nothing has to line up")
        three = ["fade", "echo", "cut"] if far > 4 else ["slow", "filter", "xfade"]
        kept = any({a, b} == set(p) for p in st.get("apart", []))
        return dict(now, **(dict(apart=True) if kept else {}), by="you" if len(e) > 2 else "suggested", suggested=sug, room=room, styles=[dict(blend=k, bars=now["bars"], word="Easy", say=say[k]) for k in three], clutter=self.clash.get((a, b)))

    def __call__(self, route):
        u = urlparse(route.request.url)
        what = u.path.split("/api/mixtape/")[1]
        body = json.loads(route.request.post_data) if route.request.method == "POST" else None
        what = "view" if what == "preview" and body.get("view") else "listen" if what == "beat1/listen" else what   # (held and failed by itself)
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

    def picture(self, a, b, s, secs):
        """The view of the agreement's Addition 1: both songs on the file's clock, leaning to the tempo they meet at."""
        x, y = self.songs[a]["bpm"] or 100, self.songs[b]["bpm"] or 100
        o0, o1 = self.over[0] * self.secs, self.over[1] * self.secs + secs - self.secs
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
        m2 = o0 + (o1 - o0) * s["swap"] / s["bars"] if s["swap"] else m
        return dict(rate=50, a=side(a, x, 0, o1, s["out"], [[o0, 1], [m, 1], [o1, 0]], [[m2 - w, 1], [m2 + w, 0]] if on else [[0, 1]]), b=side(b, y, o0, secs, s["into"], [[o0, 0], [m, 1]], [[m2 - w, 0], [m2 + w, 1]] if on else [[0, 1]]),
                    swap=[m2 - w, m2 + w] if s["swap"] else None, tempo=tempo)

    def one(self, i):
        return dict(moved=self.beat.get(i, 0), by="you" if i in self.beat else "found", sure=i in self.beat or i not in self.vague) if self.songs[i]["bpm"] else None

    def do_beat1(self, body, q):
        self.beat.pop(body["id"], None)
        if body["moved"] is not None:
            self.beat[body["id"]] = body["moved"]
        return dict(beat1=self.one(body["id"]))

    def do_listen(self, body, q):
        return dict(url=f"/api/mixtape/clicks/{body['id']}-{body['moved']}.wav", secs=12.0, beats=[[.1 + k * .5, (k - 2 - body["moved"]) % 4 + 1] for k in range(24)])

    def do_clicks(self, body, q):
        return wav(12.0)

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
            return dict(beat1=self.one(i), track=i, artist=s["artist"], title=s["title"], duration=s["secs"], semis=sem, change=0.0, how="as is", say="1 semitone up, its tempo kept" if sem else "as recorded",
                        tempo=dict(bpm=s["bpm"], played=s["bpm"], grid="steady" if s["bpm"] else "none"),
                        key=dict(start=k("G" if sem else s["a"]), end=k("G" if sem else s["b"]), start_was=k(s["a"]), end_was=k(s["b"]), unsure=s["a"] is None))

        def join(a, b):
            j = join_of(a, b)
            if j.get("apart"):
                j["why"].insert(0, dict(what="apart", cost=0, say="you keep these two apart", size="big"))
            return j

        def join_of(a, b):
            s = self.shape(st, a, b)
            x, y = self.songs[a]["bpm"], self.songs[b]["bpm"]
            far = abs(x / y - 1) * 50 if x and y else 99
            if far > 4:
                say = f"{x:.0f} into {y:.0f}: needs {far:.1f}% of each, the limit is 4%" if x and y else "one of them has no steady beat to match"
                return dict(s, a=a, b=b, on=False, out_s=self.songs[a]["secs"] - 40, into_s=0.0, loop=None, word="Off the beat", secs=24.0, tempo=dict(a=x, b=y, meet=None, change_a=0.0, change_b=0.0),
                            why=[dict(what="tempo", cost=1.6, say=say, size="big"), dict(what="energy", cost=0, say="the energy carries on", size="none")])
            meet, bars = (x + y) / 2, s["bars"]
            word = "Easy" if far < 1.3 else "Works" if far < 2.3 else "Rough"
            why = [dict(what="place", cost=.4, say=f"{bars} bars together; " + ("both sing for 2 bars" if word != "Easy" else "nobody sings there"), size="some"),
                   dict(what="tempo", cost=.1, say=f"{x:g} into {y:g}: meet at {meet:.1f}, {far:.1f}% each", size="small"),
                   dict(what="key", cost=.1, say=f"{self.songs[a]['b']} into {self.songs[b]['a']}: close, one note differs", size="small"),
                   dict(what="energy", cost=0, say="the energy carries on", size="none")] + ([dict(what="thin", cost=.1, say="thin in the middle: the second is still in its quiet intro", size="small")] if b == 8 else [])
            return dict(s, a=a, b=b, on=True, out_s=self.songs[a]["secs"] - 50 + self.shift.get(a, 0), into_s=0.0, loop=None, word=word, secs=None, tempo=dict(a=x, b=y, meet=meet, change_a=100 * (meet / x - 1), change_b=100 * (meet / y - 1)), why=why)
        ok = [i for i in st["songs"] if i not in self.unread and i not in self.bad]
        both = st["songs"] + st["aside"]
        return dict(order=ok, songs=[song(i) for i in ok], joins=[join(a, b) for a, b in zip(st["songs"], st["songs"][1:]) if a in ok and b in ok], not_placed=list(not_placed), notes=[],
                    asking=self.asking, words={}, bpm=None, limits=st["limits"], waiting=[i for i in both if i in self.unread], failed={str(i): self.bad[i] for i in both if i in self.bad},
                    length=sum(self.songs[i]["secs"] - 20 for i in ok), songs_aside=[song(i) for i in st["aside"] if i not in self.unread and i not in self.bad])

    def do_plan(self, body, q):
        return dict(state=body["state"], plan=self.judge(body["state"]))

    def do_suggest(self, body, q):
        st = body["state"]
        every = st["songs"] + st["aside"]
        ok = [i for i in every if i not in self.unread and i not in self.bad]
        fits = sorted((i for i in ok if (self.songs[i]["bpm"] or 0) > 110), key=lambda i: self.songs[i]["bpm"])
        out = [dict(track=i, fact="tempo", say="no steady beat found" if not self.songs[i]["bpm"] else "92, and the nearest song is 118: needs 13.3% of each, the limit is 4%") for i in ok if i not in fits]
        for i in list(fits):                                        # songs kept apart: the later one goes where it may, or nowhere
            near = lambda l: any({a, b} == set(p) for p in st.get("apart", []) for a, b in zip(l, l[1:]))  # noqa: E731
            if near(fits[:fits.index(i) + 1]):
                rest = [x for x in fits if x != i]
                fits = next((l for l in (rest[:k] + [i] + rest[k:] for k in range(len(rest) + 1)) if not near(l)), rest)
                if i not in fits:
                    out.append(dict(track=i, fact="apart", say="you keep it apart from “Tin Roof”"))
        st = dict(st, songs=fits + [i for i in every if i not in ok], aside=[x["track"] for x in out], semis={"4": 1} if 4 in fits else {})
        return dict(state=st, plan=self.judge(st, out))

    def do_preview(self, body, q):
        s = self.shape(body["state"], body["a"], body["b"])
        k = f"{body['a']}-{body['b']}{self.salt}-" + "-".join(str(s[x]) for x in ("out", "into", "bars", "blend", "swap"))
        long = (self.over[1] - self.over[0]) * self.secs * (s["bars"] / s["suggested"]["bars"] if s["bars"] else 1)
        r = {"secs": self.secs * (1 - self.over[1] + self.over[0]) + long, "from": 100.0, "over": [self.secs * self.over[0], self.secs * self.over[0] + long], "key": k}
        self.last = r["secs"]
        if not self.no_view:
            r["view"] = self.picture(body["a"], body["b"], s, r["secs"])
        return r if body.get("view") else dict(r, url=f"/api/mixtape/audio/{k}.wav")

    do_view = do_preview

    def do_audio(self, body, q):
        return wav(self.last)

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


def open_page(browser, base, stand, size=(1280, 800), draft=None, go=True, clock=False):
    ctx = browser.new_context(viewport=dict(width=size[0], height=size[1]))
    ctx.grant_permissions(["clipboard-read", "clipboard-write"])
    ctx.route("**/api/mixtape/**", stand)
    if draft:
        ctx.add_init_script(f"if(!sessionStorage.getItem('put')){{sessionStorage.setItem('put',1);localStorage.setItem('dcMixtape',{json.dumps(json.dumps(draft))})}}")
    pg = ctx.new_page()
    pg.errors, pg.stand = [], stand
    pg.on("pageerror", lambda e: pg.errors.append(f"{e} | {(e.stack or '')[:400]}"))
    if clock:
        pg.clock.install()                                          # (it runs as ever; the test can jump ahead: later())
    pg.goto(base + "Browser.html?shell=2")
    pg.wait_for_function(LISTED + "&&window.SHELL&&SHELL.ready&&SHELL.mixtape", timeout=60000)
    if go:
        pg.click("#shtop [data-sh=mixtape]")
        pg.wait_for_selector("#mixtape:visible")
    return pg


@pytest.fixture
def make(base, browser):
    made = []

    def f(n=12, songs=None, aside=(), size=(1280, 800), stand=None, go=True, clock=False, **state):
        d = dict(st=dict(dict(v=1, name="", songs=songs, aside=list(aside)), **state), why={}, saved=None) if songs is not None else None
        pg = open_page(browser, base, stand or Stand(n), size, d, go, clock)
        made.append(pg)
        if songs and go:
            settled(pg)
        return pg
    yield f
    for pg in made:
        pg.context.close()
        assert not pg.errors, pg.errors


def until(pg, cond, what="", secs=30):
    """waits for something the stand-in knows (a call that came), however slow the machine is"""
    end = time.monotonic() + secs
    while not cond():
        assert time.monotonic() < end, what or "waited too long"
        pg.wait_for_timeout(20)


def held(stand, what):
    return [k for k, h in enumerate(stand.held) if h[0] == what]


def still(pg):
    """the plan and the picture are those of the state as it is now"""
    pg.wait_for_function("SHELL.mixtape.settled")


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
    settled(pg)                                                     # (a line that comes in between would move the rows)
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
    assert "'beat1.js','mixtape-view.js','mixtape.js'" in urllib.request.urlopen(base + "studio/shell.js").read().decode()
    for f, kind in (("mixtape.js", "javascript"), ("mixtape-view.js", "javascript"), ("beat1.js", "javascript"), ("beat1.css", "css"), ("mixtape.css", "css")):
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
    until(pg, lambda: held(stand, "plan") and stand.of("read"))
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
    until(pg, lambda: len(stand.held) == 1)
    pg.fill("#mtq", "undertow 29")
    until(pg, lambda: len(stand.held) == 2)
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
        until(pg, lambda: len(pg.stand.held) == 5 - i)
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
    pg.wait_for_function("SHELL.mixtape.ready.length===2")
    ahead = pg.stand.of("preview")
    assert [(p["a"], p["b"], p.get("ahead")) for p in ahead] == [(1, 2, True), (2, 3, True)]
    n = len(pg.stand.calls)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.click("[data-mt=next]")
    playing(pg, "2>3")
    pg.wait_for_function("SHELL.mixtape.ready.includes('3>4')")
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
    until(pg, lambda: any((p["a"], p["b"]) == (1, 2) for p in stand.of("preview")))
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
    assert pg.evaluate("made") <= 2 and pg.evaluate("SHELL.mixtape.picture.left>left0+.5") and pg.evaluate("SHELL.mixtape.picture.tiles") <= 5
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
    until(pg, lambda: held(stand, "view"))
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    until(pg, lambda: len(held(stand, "view")) == 2)
    late = held(stand, "view")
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


# --------------------------------------------------------------------------------------------- shaping a join

def shaping(make, songs=(1, 2, 3), **kw):
    stand = kw.pop("stand", None) or Stand()
    stand.secs, stand.over, stand.into = 72.0, (.3, .3 + 16 * 240 / 120.5 / 72), 16   # (16 bars at the tempo the first two meet at)
    pg = make(stand=stand, songs=list(songs), **kw)
    drawn(pg)
    still(pg)
    pg.wait_for_function("SHELL.mixtape.ready.length>=1")
    pg.bar = pg.evaluate("(p=>(p.data.over[1]-p.data.over[0])/16*p.scale)(SHELL.mixtape.picture)")
    return pg


def spot(pg, z):
    """a place of the picture to take hold of something, on the screen"""
    b = pg.locator(".mt-pic").bounding_box()
    o0, o1 = pg.evaluate("(p=>p.data.over.map(t=>(t-p.left)*p.scale))(SHELL.mixtape.picture)")
    top, low = b["y"] + 110, b["y"] + b["height"] - 60
    return {"move": (b["x"] + o0 + 30, top), "end": (b["x"] + o1, top), "slide": (b["x"] + o1 + 40, low), "swap": (b["x"] + (o0 + o1) / 2, low)}[z]


def pull(pg, z, bars, drop=True):
    still(pg)
    x, y = spot(pg, z)
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + bars * pg.bar, y, steps=6)
    if drop:
        pg.mouse.up()


def shaped(pg):
    return pg.evaluate("SHELL.mixtape.state.joins")


def test_the_overlap_is_dragged_by_four_bars_and_both_songs_stay_together(make):
    pg = shaping(make)
    n = len(pg.stand.of("view"))
    pull(pg, "move", 7, drop=False)                                 # 7 bars: the nearest four are 8
    pg.wait_for_function("(d=>d&&d.key.includes('-104-24-'))(SHELL.mixtape.picture.data)")
    assert pg.inner_text(".mt-gh") == "From bar 105" and shaped(pg) == [] and "105" in pg.evaluate("SHELL.mixtape.picture.said")
    assert len(pg.stand.of("view")) <= n + 3 and not [p for p in pg.stand.of("preview") if p["state"]["joins"]]   # pictures only: no sound while it is held
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=104, into=24)]
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].by==='you'")
    assert not pg.is_visible(".mt-gh") and "Changed by you" in pg.inner_text(".mt-hd") and "changed by you" in pg.inner_text('.mt-join[data-join="1>2"]') and "changed by you" not in pg.inner_text('.mt-join[data-join="2>3"]')
    pg.wait_for_function("(p=>Math.abs(p.left)<.01&&!p.held)(SHELL.mixtape.picture)")
    x, y = spot(pg, "move")
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.keyboard.down("Alt")
    pg.mouse.move(x - 3 * pg.bar, y, steps=5)
    pg.keyboard.up("Alt")
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=101, into=21)]         # with Option by single bars
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].out===101")
    pull(pg, "move", 60)
    assert shaped(pg)[0]["out"] <= 112                              # no further than there is room
    for want in (101, 104, None):
        pg.click("[data-mt=undo]")
        assert (shaped(pg) or [{}])[0].get("out") == want           # one step for each drag
    assert "Changed by you" not in pg.inner_text(".mt-hd")


def test_its_length_the_new_song_and_the_bass_are_dragged_too(make):
    pg = shaping(make)
    pull(pg, "end", 6)
    assert shaped(pg) == [dict(a=1, b=2, out=96, into=16, bars=24)]   # its start stays where it is
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===24")
    assert "24 bars" in pg.inner_text(".mt-hd") and pg.inner_text("[data-mt=long]") == "24 bars"
    pg.click("[data-mt=undo]")
    drawn(pg)
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===16&&SHELL.mixtape.picture.data.key.includes('-16-slow')")
    pull(pg, "slide", 3)
    assert shaped(pg) == [dict(a=1, b=2, out=96, into=13)]          # to the right: it comes in at an earlier bar of its own
    pg.wait_for_function("SHELL.mixtape.picture.data.key.includes('-96-13-')")
    pg.click("[data-mt=undo]")
    pg.wait_for_function("SHELL.mixtape.picture.data.key.includes('-96-16-')&&SHELL.mixtape.plan.joins[0].into===16")
    pull(pg, "swap", -4)
    assert shaped(pg) == [dict(a=1, b=2, swap=4)]


def test_a_song_at_its_very_beginning_stays_there_and_the_end_of_the_room_is_told(make):
    stand = Stand()
    pg = shaping(make, stand=stand)
    stand.into = 0
    pg.hover('.mt-song[data-id="3"]')
    pg.click('.mt-song[data-id="3"] [data-mt=remove]')              # (asked again, with the new song from its first bar)
    pg.wait_for_function("SHELL.mixtape.picture.data.key.includes('-96-0-')&&SHELL.mixtape.plan.joins[0].into===0")
    pull(pg, "move", -8, drop=False)
    assert pg.inner_text(".mt-gh") == "From bar 89, Night Bus Home from its start"
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=88, into=0)]
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].out===88")
    pull(pg, "slide", 5, drop=False)
    assert pg.inner_text(".mt-gh") == "As far as it goes"
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=88, into=0)]
    pg.focus("[data-h=slide]")
    pg.keyboard.press("ArrowRight")
    assert pg.inner_text("#toast") == "That is as far as it goes"


def test_holding_does_not_fight_with_clicking_or_with_panning_close_up(make):
    pg = shaping(make)
    x, y = spot(pg, "move")
    pg.mouse.click(x, y)                                            # a click on what can be held is a click: it plays from there
    playing(pg, "1>2")
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>20")
    assert shaped(pg) == []
    pull(pg, "move", 30 / pg.bar)                                   # moved less than half the way to the next place: nothing
    assert shaped(pg) == [] and not pg.evaluate("SHELL.mixtape.picture.held")
    pg.keyboard.press(" ")
    pull(pg, "move", 8, drop=False)
    pg.keyboard.press("Escape")                                     # given up: as it was
    pg.mouse.up()
    pg.wait_for_function("SHELL.mixtape.picture.data.key.includes('-96-16-')")
    assert shaped(pg) == [] and silent(pg)
    pg.click("[data-mt=closer]")
    b = pg.locator(".mt-pic").bounding_box()
    left = pg.evaluate("SHELL.mixtape.picture.left")
    pg.mouse.move(b["x"] + 400, b["y"] + 120)
    pg.mouse.down()
    pg.mouse.move(b["x"] + 250, b["y"] + 120, steps=4)
    pg.mouse.up()
    assert shaped(pg) == [] and pg.evaluate("SHELL.mixtape.picture.left") > left + .5   # close up the waves move the picture
    lane = pg.evaluate("([x,y0,y1])=>[y0,y1].map(y=>SHELL.mixtape.picture.zone(x,y))", [b["x"] + 300, b["y"] + 45, b["y"] + b["height"] - 10])
    assert lane == ["move", "slide"]                                # the lanes along them hold the join and the new song


def test_a_style_is_chosen_beside_the_picture_and_goes_on_from_the_same_place(make):
    pg = shaping(make)
    names = pg.eval_on_selector_all(".mt-styles button", "l=>l.map(b=>[b.textContent,b.getAttribute('aria-checked')])")
    assert names == [["Slow blend", "true"], ["Filter sweep", "false"], ["Crossfade", "false"]] and pg.inner_text(".mt-say") == "Both are full there, so they can stay long"
    pg.hover(".mt-styles button >> nth=1")
    assert pg.inner_text(".mt-say") == "The first ends bright"
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.evaluate("SHELL.mixtape.hearing.a.currentTime=30;window.old=SHELL.mixtape.hearing.a")
    pg.stand.hold = {"preview"}
    pg.click(".mt-styles button >> nth=1")
    until(pg, lambda: held(pg.stand, "preview"))
    assert pg.evaluate("!old.paused&&SHELL.mixtape.hearing.a===old") and "Preparing the change" in pg.inner_text(".mt-hd")   # the old one sounds until the new one is there
    pg.stand.hold = set()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.a!==old")
    assert pg.evaluate("old.paused&&!SHELL.mixtape.hearing.a.paused&&(d=>d>-.5&&d<10)(SHELL.mixtape.hearing.a.currentTime-old.currentTime)")   # (it has gone on since)
    assert shaped(pg) == [dict(a=1, b=2, blend="filter")]
    pg.click("[data-mt=more]")
    menu = pg.inner_text(".sh-menu")
    assert all(n in menu for n in ("Slow blend", "Crossfade", "Filter sweep", "Echo out", "Cut", "Long fade")) and "Suggested" in menu
    pg.click(".sh-menu button:has-text('Echo out')")
    assert shaped(pg) == [dict(a=1, b=2, blend="echo")] and pg.inner_text(".mt-styles .sh-on") == "Echo out"
    pg.click("[data-mt=long]")
    pg.click(".sh-menu button:has-text('8 bars') >> nth=0")
    assert shaped(pg)[0]["bars"] == 8
    pg.click("[data-mt=reset]")
    assert shaped(pg) == [] and not pg.is_visible("[data-mt=reset]") and pg.inner_text(".mt-styles .sh-on") == "Slow blend"
    pg.click("[data-mt=undo]")
    assert shaped(pg)[0]["blend"] == "echo"


def test_a_choice_that_is_what_was_suggested_is_no_change(make):
    pg = shaping(make)
    pg.click(".mt-styles button >> nth=1")
    assert "Changed by you" in pg.inner_text(".mt-hd")
    pg.click(".mt-styles button >> nth=0")
    assert shaped(pg) == [] and "Changed by you" not in pg.inner_text(".mt-hd")


def test_a_join_is_shaped_by_keyboard_too(make):
    pg = shaping(make)
    pg.focus('.mt-join[data-join="1>2"] .mt-line')
    pg.keyboard.press("ArrowRight")
    pg.keyboard.press("ArrowRight")
    assert shaped(pg) == [dict(a=1, b=2, out=104, into=24)]
    pg.keyboard.press("Alt+ArrowLeft")
    assert shaped(pg)[0]["out"] == 103
    pg.keyboard.press("Shift+ArrowRight")
    assert shaped(pg)[0]["bars"] == 24
    assert pg.evaluate("document.activeElement.closest('[data-join]').dataset.join") == "1>2"
    for z, key, want in (("slide", "ArrowLeft", dict(into=24)), ("swap", "ArrowRight", dict(swap=13)), ("end", "ArrowLeft", dict(bars=16))):
        pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===SHELL.mixtape.state.joins[0].bars")
        pg.focus(f"[data-h={z}]")
        pg.keyboard.press(key)
        assert want.items() <= shaped(pg)[0].items(), z
    assert pg.get_attribute("[data-h=end]", "aria-valuetext") == "16 bars" and "Left and Right" in pg.get_attribute('.mt-line >> nth=0', "title")
    for _ in range(6):
        pg.keyboard.press("Meta+z")
    assert shaped(pg) == []
    pg.click("#mtname")
    pg.keyboard.press("ArrowRight")
    assert shaped(pg) == []                                         # in a text field they are the field's own


def test_suggest_keeps_the_joins_you_shaped_and_says_how_many(make):
    pg = shaping(make, songs=(3, 1, 5, 9, 2))                       # 1>5 stays; 3>1 does not
    for k in ("3>1", "1>5"):
        pg.click(f'.mt-join[data-join="{k}"] .mt-line')
        drawn(pg, k)
        pg.click(".mt-styles button >> nth=2")
    assert len(shaped(pg)) == 2
    pg.click("[data-mt=suggest]")
    pg.wait_for_function("document.getElementById('toast').textContent.includes('Kept 1 of 2 joins you changed')")
    assert order(pg) == [1, 5, 9, 2, 3] and len(shaped(pg)) == 2 and pg.locator(".mt-join:has-text('changed by you')").count() == 1
    drag(pg, 3, '.mt-song[data-id="1"]')                            # neighbors again: it counts again
    settled(pg)
    assert "changed by you" in pg.inner_text('.mt-join[data-join="3>1"]')


def test_where_the_chords_clash_is_marked_with_its_reason(make):
    stand = Stand()
    stand.clash = {(1, 2): dict(share=.3, what="chords", **{"from": 6, "to": 11}), (2, 3): dict(share=.4, what="voices", **{"from": 0, "to": 6})}
    pg = shaping(make, stand=stand)
    assert "Chords clash" in pg.evaluate("SHELL.mixtape.picture.said") and "clash from bar 7 to 11 of the join" in pg.inner_text(".mt-why")
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    drawn(pg, "2>3")
    assert "Chords clash" not in pg.evaluate("SHELL.mixtape.picture.said") and "Clash" not in pg.inner_text(".mt-why")


def test_a_late_trial_picture_never_replaces_the_join(make):
    pg = shaping(make)
    still(pg)
    pg.stand.hold = {"view"}
    pull(pg, "move", 8, drop=False)
    until(pg, lambda: held(pg.stand, "view"))
    pg.keyboard.press("Escape")
    pg.mouse.up()
    pg.stand.hold = set()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_timeout(200)
    assert "-96-16-" in pg.evaluate("SHELL.mixtape.picture.data.key") and shaped(pg) == []


def test_a_failed_song_can_be_tried_again(make):
    stand = Stand()
    stand.bad = {2: "the disk was not there"}
    pg = make(stand=stand, songs=[1, 2, 3])
    pg.wait_for_selector("[data-mt=retry]")
    stand.bad, stand.unread = {}, {2}
    pg.click("[data-mt=retry]")
    assert "Reading" in pg.inner_text('.mt-song[data-id="2"]')
    pg.wait_for_function("!document.querySelector('[data-mt=retry]')")
    assert stand.of("read")[0] == dict(ids=[2], first=True)
    stand.read(2)
    pg.wait_for_selector('.mt-join[data-join="1>2"]')
    settled(pg)


# --------------------------------------------------------------------------------------------- songs kept apart

def test_two_songs_are_kept_apart_from_the_next_suggestion_on_and_may_meet_again(make):
    pg = make(songs=[1, 5, 9, 2])
    still(pg)
    pg.click('.mt-join[data-join="1>5"] .mt-line')
    still(pg)
    assert pg.inner_text(".mt-ca [data-mt=apart]") == "Keep these apart" and not pg.locator(".mt-shape [data-mt=apart]").count()
    pg.click("[data-mt=apart]")
    assert pg.evaluate("SHELL.mixtape.state.apart") == [[1, 5]] and order(pg) == [1, 5, 9, 2]   # nothing is moved by it
    assert "Suggest an order will keep them apart" in pg.inner_text("#toast")
    still(pg)
    assert "You keep these apart" in pg.inner_text(".mt-pane") and pg.inner_text(".mt-ca [data-mt=apart]") == "Let them meet"
    assert "you keep these apart" in pg.inner_text('.mt-join[data-join="1>5"]') and "Easy" in pg.inner_text('.mt-join[data-join="1>5"]')
    pg.click('.mt-join[data-join="1>5"] .mt-play')                  # it still plays, and can still be shaped
    playing(pg, "1>5")
    pg.click(".mt-styles button >> nth=1")
    assert len(shaped(pg)) == 1
    pg.click("[data-mt=undo]")
    pg.click("[data-mt=undo]")
    assert pg.evaluate("SHELL.mixtape.state.apart") == []           # one step
    pg.click("[data-mt=redo]")
    still(pg)
    pg.click("[data-mt=apart]")
    assert pg.evaluate("SHELL.mixtape.state.apart") == [] and pg.inner_text(".mt-ca [data-mt=apart]") == "Keep these apart"
    pg.click("[data-mt=apart]")
    pg.click("#toast button")                                       # the offer: an order now
    pg.wait_for_function("document.getElementById('toast').textContent.includes('in order')")
    assert [1, 5] not in [sorted(p) for p in zip(order(pg), order(pg)[1:])] and sorted(order(pg)) == [1, 2, 5, 9]


def test_a_song_kept_apart_from_all_there_is_says_so_under_not_placed(make):
    pg = make(songs=[1, 5], apart=[[5, 1]])                         # (in either order)
    pg.click("[data-mt=suggest]")
    pg.wait_for_function("SHELL.mixtape.state.aside.length===1")
    assert "You keep it apart from “Tin Roof”" in pg.inner_text(".mt-aside")


def test_the_songs_kept_apart_are_listed_in_the_menu_each_with_a_way_back(make):
    pg = make(songs=[1, 2, 3], apart=[[1, 5], [2, 3]], name="Late Drive")
    pg.click("[data-mt=save]")
    pg.wait_for_function("!document.querySelector('.mt-un:not([hidden])')")
    assert pg.stand.saved["Late Drive"][0]["apart"] == [[1, 5], [2, 3]]
    pick(pg, "Songs kept apart (2)")
    pg.wait_for_selector(".sh-menu:has-text('Tin Roof and Salt')")  # (one of them is not in the list any more)
    pg.click(".sh-menu button:has-text('Tin Roof and Salt')")
    assert pg.evaluate("SHELL.mixtape.state.apart") == [[2, 3]]
    pg.click(".sh-menu button:has-text('Night Bus Home and Low Tide')")
    assert pg.evaluate("SHELL.mixtape.state.apart") == []
    pg.click("[data-mt=menu]")
    pg.wait_for_selector(".sh-menu")
    assert "kept apart" not in pg.inner_text(".sh-menu")
    pg.keyboard.press("Escape")
    pg.click("[data-mt=undo]")
    assert pg.evaluate("SHELL.mixtape.state.apart") == [[2, 3]]


def test_a_draft_from_before_there_were_songs_kept_apart_is_not_called_unsaved(make):
    pg = make(songs=[1, 2], name="Late Drive")
    pg.click("[data-mt=save]")
    pg.wait_for_function("document.querySelector('.mt-un').hidden")
    pg.evaluate("""()=>{const d=JSON.parse(localStorage.dcMixtape),s=JSON.parse(d.saved.J);delete d.st.apart;delete s.apart;d.saved.J=JSON.stringify(s);localStorage.dcMixtape=JSON.stringify(d)}""")
    pg.reload()
    pg.wait_for_function("window.SHELL&&SHELL.ready&&SHELL.mixtape")
    pg.click("#shtop [data-sh=mixtape]")
    settled(pg)
    assert not pg.is_visible(".mt-un")


# --------------------------------------------------------------------------------------------- beat 1

def clicking(pg, i, moved):
    pg.wait_for_function("([i,m])=>(b=>b&&b.id===i&&b.a&&!b.a.paused&&b.sounds===m)(SHELL.mixtape.beat)", arg=[i, moved])


def ones(pg):
    return pg.eval_on_selector_all(".mt-beats i", "l=>l.map((e,i)=>e.matches('.mt-one')?i:-1).filter(i=>i>=0)")


def test_beat_1_is_heard_moved_and_kept_and_undone(make):
    stand = Stand()
    stand.vague = {2}
    pg = make(stand=stand, songs=[1, 2, 3])
    still(pg)
    assert pg.locator(".mt-song .mt-ask1").count() == 1 and pg.inner_text('.mt-song[data-id="2"] .mt-b1') == "Check beat 1" and "Check beat 1" in pg.inner_text(".mt-cb")
    assert not pg.is_visible('.mt-song[data-id="1"] .mt-b1') and not pg.is_visible("[data-mt=check]")   # (one song: no need to go through them)
    pg.hover('.mt-song[data-id="1"]')
    assert pg.inner_text('.mt-song[data-id="1"] .mt-b1') == "Beat 1"
    pg.click('.mt-song[data-id="2"] .mt-b1')
    clicking(pg, 2, 0)
    text = pg.inner_text(".mt-beat")
    assert "Beat 1 of “Night Bus Home”" in text and "The high click should land on one." in text and "Back to what was found" not in text and "Skip" not in text
    assert ones(pg) == [2, 6, 10, 14, 18, 22]
    pg.wait_for_function("document.querySelector('.mt-beats .mt-hit')")
    pg.evaluate("SHELL.mixtape.beat.a.currentTime=5")
    pg.click(".mt-beat [data-b1='1']")
    assert ones(pg) == [3, 7, 11, 15, 19, 23]                       # it is seen at once
    clicking(pg, 2, 1)
    assert 4.9 < pg.evaluate("SHELL.mixtape.beat.a.currentTime") < 11   # and heard from the same point on
    pg.click(".mt-beat [data-b1='-1']")
    pg.click(".mt-beat [data-b1='-1']")
    clicking(pg, 2, 3)
    assert ones(pg) == [1, 5, 9, 13, 17, 21] and not stand.of("beat1")
    n = len(stand.of("plan"))
    pg.click(".mt-beat [data-b1=right]")
    pg.wait_for_selector(".mt-beat", state="hidden")
    assert stand.of("beat1") == [dict(id=2, moved=3)] and pg.evaluate("SHELL.mixtape.beat===null")
    until(pg, lambda: len(stand.of("plan")) == n + 1)               # its joins are judged again
    still(pg)
    assert not pg.locator(".mt-ask1").count() and order(pg) == [1, 2, 3]
    pg.click('.mt-cb .mt-b1')
    clicking(pg, 2, 3)
    assert pg.is_visible(".mt-beat [data-b1=found]")
    pg.keyboard.press("Escape")
    pg.click("[data-mt=undo]")                                      # one step, back to what was found
    pg.wait_for_selector(".mt-song .mt-ask1")
    assert stand.of("beat1")[-1] == dict(id=2, moved=None)
    still(pg)
    pg.click("[data-mt=redo]")
    pg.wait_for_function("!document.querySelector('.mt-song .mt-ask1')")
    assert stand.beat == {2: 3}
    still(pg)
    pg.click('.mt-cb .mt-b1')
    pg.click(".mt-beat [data-b1=found]")
    pg.wait_for_selector(".mt-song .mt-ask1")
    assert stand.beat == {}


def later(pg):
    """the time to the next quiet look at the plan goes by; back when its answer is in"""
    n = len(pg.stand.of("plan"))
    pg.clock.fast_forward(10_000)
    until(pg, lambda: len(pg.stand.of("plan")) == n + 1)
    pg.wait_for_function("SHELL.mixtape.plan.asking===" + str(pg.stand.asking))
    pg.evaluate("new Promise(r=>requestAnimationFrame(()=>r()))")


def test_a_note_that_comes_later_changes_nothing_else(make):
    stand = Stand()
    stand.asking = 2
    stand.saved["Late Drive"] = (dict(v=1, name="Late Drive", songs=[1, 2, 3, 4, 5, 6, 7, 8, 9], aside=[10]), "t1")
    pg = make(stand=stand, clock=True)
    pick(pg, "Late Drive")
    drawn(pg)
    still(pg)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.wait_for_function("SHELL.mixtape.ready.length===2")
    pg.evaluate("""()=>{const q=s=>document.querySelector(s),x=SHELL.mixtape;q('.mt-scroll').scrollTop=60;q('.mt-ca [data-mt=apart]').focus();
      window.was={a:x.hearing.a,cv:q('.mt-layer canvas'),row:q('.mt-song[data-id="2"]'),f:document.activeElement,top:q('.mt-scroll').scrollTop,ready:x.ready.join()};window.stops=0;x.hearing.a.addEventListener('pause',()=>stops++)}""")
    same = """()=>{const q=s=>document.querySelector(s),x=SHELL.mixtape;return {sound:x.hearing&&x.hearing.a===was.a&&!was.a.paused&&!stops,picture:q('.mt-layer canvas')===was.cv,list:q('.mt-song[data-id="2"]')===was.row,
      focus:document.activeElement===was.f,scroll:q('.mt-scroll').scrollTop===was.top,ready:x.ready.join()===was.ready}}"""
    n = {w: len(stand.of(w)) for w in ("preview", "view", "suggest", "shapes")}
    stand.vague, stand.asking = {2}, 1
    later(pg)
    assert pg.inner_text('.mt-song[data-id="2"] .mt-b1') == "Check beat 1" == pg.inner_text(".mt-cb .mt-b1") and not pg.is_visible("[data-mt=check]")
    stand.vague, stand.asking = {2, 10}, 0
    later(pg)
    assert pg.inner_text("[data-mt=check]") == "2 songs to check"
    assert set(pg.evaluate(same).values()) == {True}, pg.evaluate(same)
    assert {w: len(stand.of(w)) for w in n} == n and pg.is_disabled("[data-mt=undo]") and not pg.is_visible(".mt-un")
    n = len(stand.of("plan"))
    pg.clock.fast_forward(60_000)                                   # all are in: it is not asked again
    pg.wait_for_timeout(200)
    assert len(stand.of("plan")) == n


def test_a_note_that_comes_later_leaves_an_open_panel_and_a_drag_alone_and_joins_the_walk(make):
    stand = Stand()
    stand.vague, stand.asking = {2, 4}, 2
    pg = make(stand=stand, songs=[1, 2, 3, 4, 5], clock=True)
    still(pg)
    pg.click("[data-mt=check]")
    clicking(pg, 2, 0)
    pg.keyboard.press("ArrowRight")
    clicking(pg, 2, 1)
    pg.evaluate("window.heard=SHELL.mixtape.beat.a")
    stand.vague, stand.asking = {1, 2, 4}, 1
    later(pg)
    assert "1 of 3" in pg.inner_text(".mt-beat") and pg.evaluate("SHELL.mixtape.beat.a===heard&&!heard.paused&&SHELL.mixtape.beat.m===1&&document.activeElement.matches('.mt-beat')")
    pg.keyboard.press("Enter")
    clicking(pg, 4, 0)
    pg.keyboard.press("Enter")
    clicking(pg, 1, 0)                                              # the one that turned up comes at the end
    assert "3 of 3" in pg.inner_text(".mt-beat")
    pg.keyboard.press("Escape")
    still(pg)
    drag(pg, 5, '.mt-song[data-id="2"]', drop=False)
    n = len(stand.of("plan"))
    stand.vague = {1, 3}
    pg.clock.fast_forward(10_000)
    pg.wait_for_timeout(200)
    assert len(stand.of("plan")) == n and pg.is_visible(".mt-ghost") and pg.locator(".mt-lift").count() == 1   # it waits
    pg.mouse.up()
    assert order(pg) == [1, 5, 2, 3, 4]
    pg.wait_for_function("document.querySelector('.mt-song[data-id=\"3\"] .mt-ask1')")


def test_a_song_that_changed_with_its_second_opinion_renews_its_own_joins_only(make):
    stand = Stand()
    stand.asking = 1
    pg = make(stand=stand, songs=[1, 2, 3, 5, 9, 8], clock=True)
    still(pg)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.wait_for_function("SHELL.mixtape.ready.length===2")
    pg.evaluate("window.a0=SHELL.mixtape.hearing.a;window.cv=document.querySelector('.mt-layer canvas')")
    views = len(stand.of("view"))
    stand.shift, stand.asking = {9: .5}, 0                          # far from the join that plays
    later(pg)
    still(pg)
    assert pg.evaluate("SHELL.mixtape.hearing.a===a0&&!a0.paused&&document.querySelector('.mt-layer canvas')===cv&&SHELL.mixtape.ready.length===2") and len(stand.of("view")) == views
    stand.shift, stand.asking = {9: .5, 1: .5}, 1
    pg.click(".mt-styles button >> nth=1")                          # (any change has the plan asked for, and the looks go on)
    still(pg)
    stand.shift = {9: .5}
    pg.wait_for_function("SHELL.mixtape.ready.length===2")
    pg.evaluate("window.a0=SHELL.mixtape.hearing.a")
    views, stand.asking = len(stand.of("view")), 0
    later(pg)
    until(pg, lambda: len(stand.of("view")) == views + 1)           # the join on show is another now: its picture is asked for, the sound goes on
    assert pg.evaluate("SHELL.mixtape.hearing.a===a0&&!a0.paused")


def test_a_look_that_fails_or_comes_too_late_is_nothing_to_speak_of(make):
    stand = Stand()
    stand.asking = 1
    pg = make(stand=stand, songs=[1, 2, 3], clock=True)
    still(pg)
    stand.fail = {"plan": "busy"}
    n = len(stand.of("plan"))
    pg.clock.fast_forward(10_000)
    until(pg, lambda: len(stand.of("plan")) == n + 1)
    pg.wait_for_timeout(100)
    assert not pg.is_visible(".mt-note")
    stand.fail, stand.hold = {}, {"plan"}
    pg.clock.fast_forward(10_000)
    until(pg, lambda: held(stand, "plan"))
    stand.hold = set()
    pg.hover('.mt-song[data-id="3"]')
    pg.click('.mt-song[data-id="3"] [data-mt=remove]')
    still(pg)
    stand.release()                                                 # an answer about three songs, when there are two
    pg.wait_for_timeout(150)
    assert pg.evaluate("SHELL.mixtape.plan.order") == [1, 2]
    pg.click("#shtop [data-sh=library]")
    n = len(stand.of("plan"))
    pg.clock.fast_forward(30_000)
    pg.wait_for_timeout(150)
    assert len(stand.of("plan")) == n                               # not while another place is open


def test_closing_beat_1_changes_nothing_and_saying_it_is_right_takes_the_note_away(make):
    stand = Stand()
    stand.vague = {2}
    pg = make(stand=stand, songs=[1, 2])
    still(pg)
    for close in ("key", "cross", "outside"):
        pg.click('.mt-song[data-id="2"] .mt-b1')
        clicking(pg, 2, 0)
        pg.keyboard.press("ArrowRight")
        clicking(pg, 2, 1)
        pg.evaluate("window.heard=SHELL.mixtape.beat.a")
        if close == "key":
            pg.keyboard.press("Escape")
        elif close == "cross":
            pg.click(".mt-beat [data-b1=close]")
        else:
            pg.mouse.click(700, 100)
        assert not pg.is_visible(".mt-beat") and pg.evaluate("heard.paused"), close
    assert stand.of("beat1") == [] and pg.is_disabled("[data-mt=undo]") and pg.locator(".mt-song .mt-ask1").count() == 1
    pg.click('.mt-song[data-id="2"] .mt-b1')
    pg.keyboard.press("Enter")
    pg.wait_for_function("!document.querySelector('.mt-ask1')")
    assert stand.beat == {2: 0}


def test_the_songs_to_check_are_gone_through_by_keyboard(make):
    stand = Stand()
    stand.vague = {2, 4, 5}
    pg = make(stand=stand, songs=[1, 2, 3, 4], aside=[5])
    still(pg)
    assert pg.inner_text("[data-mt=check]") == "3 songs to check"
    before = pg.evaluate("SHELL.mixtape.current")
    pg.click("[data-mt=check]")
    clicking(pg, 2, 0)
    assert "1 of 3" in pg.inner_text(".mt-beat")
    pg.keyboard.press(" ")
    assert pg.evaluate("SHELL.mixtape.beat.a===null") and silent(pg)
    pg.keyboard.press(" ")
    clicking(pg, 2, 0)
    pg.keyboard.press("ArrowLeft")
    clicking(pg, 2, 3)
    pg.keyboard.press("ArrowRight")
    pg.keyboard.press("ArrowRight")
    clicking(pg, 2, 1)
    pg.keyboard.press("Enter")
    clicking(pg, 4, 0)                                              # on to the next one, which sounds at once
    assert "2 of 3" in pg.inner_text(".mt-beat")
    pg.click(".mt-beat [data-b1=skip]")
    clicking(pg, 5, 0)
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".mt-beat", state="hidden")
    assert stand.beat == {2: 1, 5: 0} and shaped(pg) == [] and pg.evaluate("SHELL.mixtape.current") == before   # the keys were the panel's alone
    assert not pg.is_visible("[data-mt=check]") and pg.locator(".mt-song .mt-ask1").count() == 1


def test_beat_1_and_a_join_never_sound_together_and_a_failure_is_told(make):
    stand = Stand()
    pg = make(stand=stand, songs=[1, 2, 11])
    still(pg)
    assert not pg.locator('.mt-song[data-id="11"] .mt-b1').count()  # no bars: no first beat
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.evaluate("window.join=SHELL.mixtape.hearing.a")
    pg.click(".mt-ca .mt-b1")
    clicking(pg, 1, 0)
    assert pg.evaluate("join.paused&&SHELL.mixtape.hearing===null")
    pg.evaluate("window.heard=SHELL.mixtape.beat.a;toggle(0,null)")
    assert pg.evaluate("heard.paused&&players.size===1")
    pg.evaluate("stopAll()")
    pg.click(".mt-beat [data-b1=play]")
    clicking(pg, 1, 0)
    pg.evaluate("window.heard=SHELL.mixtape.beat.a")
    pg.click("#shtop [data-sh=library]")
    assert pg.evaluate("heard.paused&&SHELL.mixtape.beat===null")
    pg.click("#shtop [data-sh=mixtape]")
    still(pg)
    stand.fail = {"listen": "the file can't be read"}
    pg.click(".mt-ca .mt-b1")
    pg.wait_for_function("document.querySelector('.mt-beat p').textContent===\"The file can't be read\"")
    stand.fail = {"beat1": "no room left on the disk"}
    pg.click(".mt-beat [data-b1=play]")
    clicking(pg, 1, 0)
    pg.click(".mt-beat [data-b1=right]")
    pg.wait_for_function("document.querySelector('.mt-beat p').textContent.includes('Not kept. No room left on the disk')")
    assert pg.is_visible(".mt-beat") and pg.is_disabled("[data-mt=undo]")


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
    for k in (" ", "ArrowUp", "ArrowDown", "Shift+ArrowLeft"):
        pg.keyboard.press(k)
    assert cur() == before and silent(pg) and len(pg.stand.of("save")) == 1 and order(pg) == [1, 2, 3] and pg.evaluate("SHELL.mixtape.state.joins.length===0")
    pg.keyboard.press("End")
    pg.keyboard.type("Two")
    pg.keyboard.press("Meta+s")                                     # but it saves, under the name as it is typed
    pg.wait_for_function("document.querySelector('[data-mt=save]').disabled")
    assert "Late Drive Two" in pg.stand.saved and pg.evaluate("document.activeElement.id") == "mtname"
    pg.keyboard.press("Escape")
    # and in another place they are that place's
    pg.click("#shtop [data-sh=library]")
    for k in ("Meta+z", " ", "ArrowDown", "Meta+s"):
        pg.keyboard.press(k)
    assert order(pg) == [1, 2, 3] and cur() == before and len(pg.stand.of("save")) == 2 and pg.evaluate("SHELL.mixtape.hearing===null")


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
    pg.wait_for_selector("#mtoffer")
    assert "First One" not in pg.stand.saved and order(pg) == []
    pg.click("#mtoffer")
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
      for(let k=0;k<10;k++){const a=performance.now();document.querySelector('.mt-song:nth-child(1) [data-mt=remove]').click();await f();out.push(performance.now()-a)}return Math.min(...out)}""")
    assert t < 200, t                                               # a change is on screen at once (about 20 ms alone; the best of ten, and room for a busy machine)
    pg.keyboard.press("ArrowDown")
    t = pg.evaluate("()=>{const out=[];for(let k=0;k<40;k++){const a=performance.now();window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowDown'}));out.push(performance.now()-a)}return out.sort((a,b)=>a-b)[10]}")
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
    assert pg.evaluate("[...document.querySelectorAll('#mixtape button')].map(b=>b.textContent.trim()).filter(t=>t&&!/^([A-Z]|\\d+ (bars|songs))/.test(t))") == []
