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

from test_fix_srv import server  # noqa: F401
from test_mixtape_web import lib, sounds, taken  # noqa: F401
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
    with (root / "server.log").open("w") as log:
        srv = subprocess.Popen([sys.executable, "-m", "digitalcrate", "serve", "--port", str(port), "--no-browser"], env=env, stdout=log, stderr=subprocess.STDOUT)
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
        self.old = set()     # what it does not know yet
        self.taken = False   # the songs are prepared: joins can be made of their parts
        self.ways = ["BBBA", "BABA", "BAAB", "BBAB", "BABB", "BAAA", "BBAA", "ABBA", "AAAB", "AABA", "ABBB", "AABB", "ABAB", "ABAA"]     # whose parts are heard, best first
        self.asking, self.shift = 0, {}   # how many second opinions are out; {id: seconds its bars moved by}
        self.counted = {}    # {id: 2 or .5, as the user counts it}
        self.planned, self.keyed = [], {}   # the joins last asked about; {id: the key the user says it is in}
        self.beat, self.vague = {}, set()   # {id: how far the user moved beat 1}; songs whose beat 1 the detectors disagree on
        self.no_one = None   # why it can't be one part at a time, or None: it can
        self.into, self.clash = 0, {}   # the bar the new song comes in at, as suggested; {(a, b): the stretch that clashes}

    def shape(self, st, a, b):
        """What a join is: as suggested, or with what the user set (Addition 2), brought to what there is room for."""
        x, y = self.songs[a]["bpm"], self.songs[b]["bpm"]
        far = abs(x / y - 1) * 50 if x and y else 99
        sug = dict(out=96, into=self.into, bars=None if far > 4 else 16 if far < 2.2 else 8, blend="fade" if far > 4 else "slow", swap=None if far > 4 else 8 if far < 2.2 else 4)
        room = dict(out=[64, 112], into=[0, 64], **({} if far > 4 else dict(bars=[4, 32], start=[4, 32], end=[4, 24], stop=dict(start="before", end="a"))))
        e = next((j for j in st["joins"] if (j["a"], j["b"]) == (a, b)), {})
        now = dict(sug, **{k: v for k, v in e.items() if k in sug and k != "swap" or k in ("moves", "glide", "take", "deck")})
        now["out"], now["into"] = (min(max(now[k], room[k][0]), room[k][1]) for k in ("out", "into"))
        now["swap"] = e.get("swap", now["bars"] // 2) if now["bars"] and now["blend"] in ("slow", "xfade", "filter") else None
        cant = {} if self.taken else {k: "both songs have to be prepared for it" for k in ("stems", "chords", "quiet", "drop")}
        if self.taken and now["blend"] == "stems":
            n = now["bars"]
            lines = {k: e.get(k, v) for k, v in dict(voice=n * 3 // 4, music=n // 2, swap=n // 2, drums=n // 4).items()}
            now.update(ways=self.ways, one=self.no_one, who=self.ways[0] if self.no_one and e.get("who") == "one" else e.get("who") or self.ways[0])
            if now["who"] == "one":                       # (one part after the other: ways.one)
                lines = {k: e.get(k, v) for k, v in dict(voice=n * 7 // 8, music=n * 5 // 8 + .75, swap=n // 2, drums=n // 4).items()}
            now.update(lines, hand=dict(of=n, bass=lines["swap"], **{k: lines[k] for k in ("voice", "music", "drums")}))
        now.update(take=now.get("take", 0), deck=now.get("deck") or None, controls=self.controls(now), takes=now["blend"] not in ("cut", "stems"), does=f"take {e['take']} of it" if e.get("take") else None)
        say = dict(slow="both are full there, so they can stay long", xfade="short enough for two voices", filter="the first ends bright", echo="it stops on a phrase", cut="the second starts with a bang", fade="nothing has to line up")
        three = ["fade", "echo", "cut"] if far > 4 else ["slow", "filter", "xfade"]
        kept = any({a, b} == set(p) for p in st.get("apart", []))
        return dict(now, **(dict(apart=True) if kept else {}), by="you" if len(e) > 2 else "suggested", suggested=sug, room=room, cant=cant, styles=[dict(blend=k, bars=now["bars"], word="Easy", say=say[k]) for k in three], clutter=self.clash.get((a, b)))

    @staticmethod
    def controls(s):
        return ["voice", "music", "bass", "drums"] if s.get("hand") else dict(eq=["al", "am", "ah", "x", "bl", "bm", "bh"], filter=["al", "ahp", "alp", "x", "bl", "bhp", "blp"], fade=["x"], cut=[], echo=["al", "echo"]).get(s["blend"], ["al", "x", "bl"])

    def __call__(self, route):
        u = urlparse(route.request.url)
        what = u.path.split("/api/mixtape/")[1]
        body = json.loads(route.request.post_data) if route.request.method == "POST" else None
        what = "stretch" if what == "whole" and body.get("from") is not None else what
        if what in self.old:   # (a server from before it)
            return route.fulfill(status=404, json={"error": "unknown"}) if what != "stretch" else route.fulfill(json=self.do_whole({k: v for k, v in body.items() if k != "from"}, {}))
        what = "view" if what == "preview" and body.get("view") else "listen" if what == "beat1/listen" else what   # (held and failed by itself)
        if what in ("plan", "suggest", "weave"):
            self.planned = body["state"]["joins"]
        elif what == "preview" and body.get("ahead") and body["state"]["joins"] != self.planned:      # (another way into the same song, made ahead)
            what = "other"
        self.calls.append((what, body, u.query))
        self.file = u.path.rpartition("/")[2].removesuffix(".wav")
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
                    swap=[m2 - w, m2 + w] if s["swap"] else None, tempo=tempo, desk={k: self.stands(k, (s.get("deck") or {}).get(k), o0, o1) for k in s.get("controls", ())}, **(dict(lanes=self.lanes(s, o0, o1, secs, t)) if s.get("hand") else {}))

    @staticmethod
    def stands(k, by, o0, o1):
        """A control along the join: a fader goes over, the old low goes and the new one comes; by: where it is held, or what was played."""
        if isinstance(by, dict):
            return [[o0, by["at"]], [o1, by["at"]]]
        if isinstance(by, list):
            return [[o0 + u * (o1 - o0), v] for u, v in by]
        a, b = (1, 0) if k == "al" else (0, 1) if k in ("bl", "x", "voice", "music", "bass", "drums") else (0, 0) if k[-1] == "p" else (1, 1)
        return [[o0 + u * (o1 - o0), a + (b - a) * u] for u in (0, .5, 1)]

    def lanes(self, s, o0, o1, secs, t):
        """The parts of both songs, each changing hands on its line (Addition 3)."""
        out = []
        for part in ("voice", "music", "bass", "drums"):
            at = o0 + (o1 - o0) * s["hand"][part] / s["bars"]
            hum = (np.abs(np.sin(t * dict(voice=1.3, music=.7, bass=2.1, drums=6)[part])) * 200).astype(int)
            out.append(dict(part=part, at=at, a=dict(peaks=(hum * (t < o1)).tolist(), level=[[0, 1], [at, 1], [at + .01, 0]]), b=dict(peaks=(hum * (t > o0)).tolist(), level=[[0, 0], [at, 0], [at + .01, 1]])))
        return out

    def one(self, i):
        return dict(moved=self.beat.get(i, 0), by="you" if i in self.beat else "found", sure=i in self.beat or i not in self.vague) if self.songs[i]["bpm"] else None

    def do_beat1(self, body, q):
        self.beat.pop(body["id"], None)
        if body["moved"] is not None:
            self.beat[body["id"]] = body["moved"]
        return dict(beat1=self.one(body["id"]))

    def do_key(self, body, q):
        was = self.keyed.pop(body["id"], None)
        if body["key"] is not None:
            self.keyed[body["id"]] = body["key"]
        return dict(key=body["key"], was=was)

    def do_fix(self, body, q):
        return self.mends.pop(0)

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
        return dict({k: s[k] for k in ("id", "artist", "title", "album", "secs", "ref")}, read=i not in self.unread, why=None, bpm=None if i in self.unread else s["bpm"] or 0)

    def do_songs(self, body, q):
        if "ids" in q:
            return dict(songs=[self.row(int(i)) for i in q["ids"][0].split(",") if int(i) in self.songs], total=0)
        w, off, n = q.get("q", [""])[0].lower(), int(q["offset"][0]), int(q["n"][0])
        l = sorted((s for s in self.songs.values() if w in f"{s['artist']} {s['album']} {s['title']}".lower()), key=lambda s: (s["artist"], s["title"], s["id"]))
        lo, hi = (float(q.get(k, [0])[0]) for k in ("lo", "hi"))
        unread = sum(s["id"] in self.unread for s in l) if lo or hi else 0
        if lo or hi:
            l = [s for s in l if s["id"] not in self.unread and s["bpm"] and lo <= s["bpm"] <= (hi or 999)]
        return dict(songs=[self.row(s["id"]) for s in l[off:off + n]], total=len(l), unread=unread)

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
            s = dict(s, a=self.keyed[i], b=self.keyed[i]) if i in self.keyed else s
            k = lambda n: n and dict(name=n, camelot="8B", sure=1.0)  # noqa: E731
            return dict(beat1=self.one(i), fixed=(["key"] if i in self.keyed else []) + (["count"] if i in self.counted else []), track=i, artist=s["artist"], title=s["title"], duration=s["secs"], semis=sem, change=0.0, how="as is", say="1 semitone up, its tempo kept" if sem else "as recorded",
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
        return dict(order=ok, fit=self.fit(st, ok)["fit"], songs=[song(i) for i in ok], joins=[join(a, b) for a, b in zip(st["songs"], st["songs"][1:]) if a in ok and b in ok], not_placed=list(not_placed), notes=[],
                    asking=self.asking, words={}, bpm=None, limits=st["limits"], waiting=[i for i in both if i in self.unread], failed={str(i): self.bad[i] for i in both if i in self.bad},
                    length=sum(self.songs[i]["secs"] - 20 for i in ok), songs_aside=[song(i) for i in st["aside"] if i not in self.unread and i not in self.bad])

    def fit(self, st, ok):
        """How well an order fits, as Addition 5 has it (the numbers are made up: they only have to rank)."""
        far = [(a, b, abs(self.songs[a]["bpm"] / self.songs[b]["bpm"] - 1) * 50 if self.songs[a]["bpm"] and self.songs[b]["bpm"] else 99) for a, b in zip(ok, ok[1:])]
        word = lambda f: "Off the beat" if f > 4 else "Easy" if f < 1.3 else "Works" if f < 2.3 else "Rough"  # noqa: E731
        words = [word(f) for _, _, f in far]
        cost = dict(zip(("Easy", "Works", "Rough", "Off the beat"), (6, 14, 45, 70)))
        a, b, f = max(far, key=lambda x: x[2], default=(None, None, 0))
        return dict(fit=round(100 - sum(cost[w] for w in words) / len(words)) if words else None, words={k: words.count(w) for k, w in zip(("easy", "works", "rough", "off"), cost)},
                    weakest=a and dict(a=a, b=b, word=word(f), say="its tempo moves the most"), tempos=[[i, self.songs[i]["bpm"]] for i in ok])

    def do_orders(self, body, q):
        st = body["state"]
        ok = [i for i in st["songs"] if i not in self.unread and i not in self.bad]
        up = sorted(ok, key=lambda i: self.songs[i]["bpm"] or 0)
        half = len(up) // 2
        ways = [(up, "starts slow and climbs"), (up[::-1], "starts fast and slows down"), (up[half:] + up[:half], "begins in the middle, and climbs twice"), (up[::2] + up[1::2][::-1], "climbs, and comes back down")]
        got, seen = [], set()
        for o, say in ways:
            if tuple(o) not in seen:
                seen.add(tuple(o))
                got.append(dict(songs=o, aside=st["aside"], say="the order you have" if o == ok else say, suggested=o == up, same_start=o[0] == ok[0], same_end=o[-1] == ok[-1], moved=[], **self.fit(st, o)))
        got.sort(key=lambda o: -o["fit"])
        return dict(orders=got[:body["n"]], now=self.fit(st, ok), not_placed=[], notes=["only 4 orders of these songs fit about as well"] if body["n"] > 1 else [])

    def offered(self, st, put, among, was):
        """Addition 7: the songs that make good joins there, those of Not placed first; all of them are Easy or Works."""
        got = []
        for x in [i for i in self.songs if i not in st["songs"] and i not in self.unread and i not in self.bad]:
            new = put(x)
            near = [j for j in self.judge(new)["joins"] if x in (j["a"], j["b"])]
            if all(j["word"] in ("Easy", "Works") for j in near):
                s = self.songs[x]
                got.append(dict(track=x, artist=s["artist"], title=s["title"], secs=s["secs"], bpm=s["bpm"], semis=0, ref=s["ref"], source="aside" if x in st["aside"] else "read", fit=self.fit(st, new["songs"])["fit"],
                                joins=[self.told(j) for j in near], songs=new["songs"], aside=new["aside"]))
        got.sort(key=lambda o: (o["source"] != "aside", -o["fit"]))
        return dict(now=dict(fit=self.fit(st, st["songs"])["fit"], joins=[self.told(j) for j in self.judge(st)["joins"] if was(j)]), offers=got[:5], more=self.more, notes=[], say=None if got else among)

    more, costs = 0, ()      # costs: what each pin costs the order that is suggested, the most costly first

    @staticmethod
    def told(j):
        t = j["tempo"]
        return dict({k: j[k] for k in ("a", "b", "word", "blend", "bars", "secs")}, flaw="both sing for 2 bars" if j["word"] == "Works" else None,
                    tempo=f"{t['a']:g} into {t['b']:g}: meet at {t['meet']:.1f}" if j["on"] else None, key="close, one note differs" if j["on"] else None)

    def do_swap(self, body, q):
        st, t = body["state"], body["id"]
        put = lambda x: dict(st, songs=[x if i == t else i for i in st["songs"]], aside=[i for i in st["aside"] if i != x] + [t])  # noqa: E731
        return self.offered(st, put, "no song that is read goes well with both its neighbors", lambda j: t in (j["a"], j["b"]))

    def do_bridge(self, body, q):
        st, a, b = body["state"], body["a"], body["b"]
        at = st["songs"].index(b)
        put = lambda x: dict(st, songs=st["songs"][:at] + [x] + st["songs"][at:], aside=[i for i in st["aside"] if i != x])  # noqa: E731
        return self.offered(st, put, "no song that is read goes well with both of these", lambda j: (j["a"], j["b"]) == (a, b))

    def do_count(self, body, q):
        i, was = body["id"], self.counted.pop(body["id"], None)
        if body["count"] is not None:
            self.counted[i] = body["count"]
        self.songs[i] = dict(self.songs[i], bpm=self.songs[i]["bpm"] / (was or 1) * (body["count"] or 1))
        return dict(count=body["count"], was=was, bpm=self.songs[i]["bpm"])

    def do_plan(self, body, q):
        return dict(state=body["state"], plan=self.judge(body["state"]))

    def do_suggest(self, body, q):
        st = body["state"]
        every = st["songs"] + st["aside"]
        ok = [i for i in every if i not in self.unread and i not in self.bad]
        stay = st["songs"][:body.get("keep", 0)]                    # (woven already: they stay where they are)
        assert not self.unread & set(stay)
        fits = stay + sorted((i for i in ok if (self.songs[i]["bpm"] or 0) > 110 and i not in stay), key=lambda i: self.songs[i]["bpm"])
        out = [dict(track=i, fact="tempo", say="no steady beat found" if not self.songs[i]["bpm"] else "92, and the nearest song is 118: needs 13.3% of each, the limit is 4%") for i in ok if i not in fits]
        for i in list(fits):                                        # songs kept apart: the later one goes where it may, or nowhere
            near = lambda l: any({a, b} == set(p) for p in st.get("apart", []) for a, b in zip(l, l[1:]))  # noqa: E731
            if near(fits[:fits.index(i) + 1]):
                rest = [x for x in fits if x != i]
                fits = next((l for l in (rest[:k] + [i] + rest[k:] for k in range(len(rest) + 1)) if not near(l)), rest)
                if i not in fits:
                    out.append(dict(track=i, fact="apart", say="you keep it apart from “Tin Roof”"))
        st = dict(st, songs=fits + [i for i in every if i not in ok], aside=[x["track"] for x in out], semis={"4": 1} if 4 in fits else {})
        return dict(state=st, plan=dict(self.judge(st, out), asked=self.costs))

    def do_weave(self, body, q):
        st, on = body["state"], lambda a, b: self.shape(dict(joins=[]), a, b)["bars"]  # noqa: E731
        read = [i for i in st["songs"] if i not in self.unread]
        pairs = [p for p in zip(st["songs"], st["songs"][1:]) if set(p) <= set(read)]
        st = dict(st, joins=[dict(a=a, b=b, blend="stems", bars=32, out=96, into=0) for a, b in pairs if on(a, b)])
        left = [dict(a=a, b=b, say="their beats would have to meet for it") for a, b in pairs if not on(a, b)]
        return dict(state=st, plan=self.judge(st), woven=len(st["joins"]), left=left)

    PIECE = 4.0

    def do_whole(self, body, q):
        """Pieces of PIECE seconds, one for each join: a sound that is another at every moment, each piece some ms off the clock."""
        st = body["state"]
        n = body.get("songs") or next((k for k, i in enumerate(st["songs"]) if i in self.unread), len(st["songs"]))   # (as far as they are read)
        st = dict(st, songs=st["songs"][:n])
        n, lead, lap = n - 1, .032, .15
        key = [json.dumps([st["songs"][i:i + 2], [j for j in st["joins"] if j["a"] == st["songs"][i]]]) for i in range(n)]
        at = [dict(at=i * self.PIECE, end=(i + 1) * self.PIECE, lead=lead if i else 0, key=k) for i, k in enumerate(key)]
        if body.get("piece") is None:
            return dict(songs=n + 1, length=n * self.PIECE, fade=.03, lap=lap, pieces=at, joins=[dict(zip(("a", "b", "from", "to"), (a, b, *self.lies(st, i, a, b)))) for i, (a, b) in enumerate(zip(st["songs"], st["songs"][1:]))])
        i = body["piece"]
        return dict(key=key[i], url=f"/api/mixtape/part/{i}.wav?n={n}")

    def lies(self, st, i, a, b):
        """Where a transition lies: 2 seconds for 16 bars, from second 1 of its piece on; moved and lengthened as the state has it."""
        e = next((j for j in st["joins"] if (j["a"], j["b"]) == (a, b)), {})
        t = i * self.PIECE + 1 + (e.get("out", 96) - 96) / 16
        return t, min(t + (e.get("bars") or 16) / 8, (i + 1) * self.PIECE)

    def do_stretch(self, body, q):
        """A stretch from any second on (Addition 6): the same sound as the pieces, a few ms off the clock again."""
        n, t = len(body["state"]["songs"]) - 1, body["from"]
        return dict(at=t, end=min(t + self.LONG, n * self.PIECE), lead=min(.032, t), key=f"s{t}", url=f"/api/mixtape/part/cut-{int(t * 1000)}.wav?n={n}")

    LONG = 3.0

    def do_timeline(self, body, q):
        """Where everything lies, as whole's pieces have it: 4 seconds a transition, and a bar every half second."""
        ids = [i for i in body["state"]["songs"] if i not in self.unread and i not in self.bad]
        n = len(ids) - 1
        lie = [self.lies(body["state"], i, a, b) for i, (a, b) in enumerate(zip(ids, ids[1:]))]
        into, out = [0.0] + [a for a, _ in lie], [b for _, b in lie] + [n * self.PIECE]
        return dict(length=n * self.PIECE, songs=[{"track": i, "from": a, "to": b, "map": [[a, 0.0], [b, (b - a) * 20]]} for i, a, b in zip(ids, into, out)],
                    joins=[{"a": a, "b": b, "from": x, "to": y} for (x, y), a, b in zip(lie, ids, ids[1:])], bars=[k / 2 for k in range(int(n * self.PIECE * 2))], tempo=[])

    def do_waves(self, body, q):
        from base64 import b64encode
        return dict(waves={i: dict(rate=100, secs=30.0, bands=[b64encode(bytes(np.random.default_rng(int(i) + z).integers(40, 250, 3000).astype(np.uint8))).decode() for z in range(3)]) for i in q["ids"][0].split(",")})

    def do_part(self, body, q):
        cut, n, sr = self.file.removeprefix("cut-"), int(q["n"][0]), 44100
        i, long = int(cut), self.PIECE + .15 + .032
        rng = np.random.default_rng(5)
        y = np.convolve(rng.normal(0, 1, int((n * self.PIECE + 2) * sr)), np.ones(12) / 12, "same") * .2
        a = int((i * self.PIECE - (.032 if i else 0)) * sr) + 90 * i
        if cut != self.file:
            t, long = i / 1000, self.LONG + .15 + .032
            a = int(max(0, t - .032) * sr) + 200
        b = io.BytesIO()
        with wave.open(b, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((np.clip(y[a:a + int(long * sr)], -1, 1) * 32000).astype("<i2").tobytes())
        return b.getvalue()

    def do_render(self, body, q):
        if body and body.get("state"):
            self.out = dict(id="1", done=0, of=3, path=None, name=None, fault=None)
        elif body and body.get("stop"):
            self.out["fault"] = "stopped"
        return dict(getattr(self, "out", {}))

    plain, mb = (), 850.4      # of the Live set: the joins that sound different there, and what it weighs

    def do_set(self, body, q):
        if body and body.get("look"):
            return dict(plain=list(self.plain), mb=self.mb, folder="/Music/Samples/Mixtapes")
        if body and body.get("state"):
            self.als = dict(id="1", done=0, of=9, made=None, fault=None)
        elif body and body.get("stop"):
            self.als["fault"] = "stopped"
        return dict(getattr(self, "als", {}))

    def do_preview(self, body, q):
        s = self.shape(body["state"], body["a"], body["b"])
        k = f"{body['a']}-{body['b']}{self.salt}-" + "-".join(str(s[x]) for x in ("out", "into", "bars", "blend", "swap")) + (s.get("who") or "").replace("-", "o") + "".join(sorted(self.keyed.values()))
        long = (self.over[1] - self.over[0]) * self.secs * (s["bars"] / s["suggested"]["bars"] if s["bars"] and s["suggested"]["bars"] else 1)
        r = {"secs": self.secs * (1 - self.over[1] + self.over[0]) + long, "from": 100.0, "over": [self.secs * self.over[0], self.secs * self.over[0] + long], "key": k}
        self.last = r["secs"]
        if not self.no_view:
            r["view"] = self.picture(body["a"], body["b"], s, r["secs"])
        return r if body.get("view") else dict(r, url=f"/api/mixtape/audio/{k}.wav")

    do_view = do_other = do_preview

    def do_audio(self, body, q):
        return wav(self.last)

    def do_live(self, body, q):
        """A join for the page to mix itself: how, and by its id where the controls stand and the sound (silence)."""
        if body:
            s = self.shape(body["state"], body["a"], body["b"])
            r = self.do_view(body, q)
            n, parts = int(r["secs"] * 44100), bool(s.get("hand"))
            names = [k + x for k in s["controls"] for x in "ab"] if parts else [*s["controls"], "a", "b"]
            how = dict(n=n, sr=44100, step=128, bars=s["bars"] or 16, blend=s["blend"], taken=parts, span=r["over"], controls=s["controls"], stages=1, ch=16 if parts else 4,
                       desk=dict(ease=1, last=.5, kill=26), cut=[25, 200], bell=[1000, .7], shelf=2500)
            t = np.clip((np.arange(n // 128 + 2) * 128 / 44100 - r["over"][0]) / (r["over"][1] - r["over"][0]), 0, 1)
            rows = [1 - t if k in ("a", "al") or parts and k[-1] == "a" else t if k in ("b", "bl", "x") or parts else 0 * t if k[-1] == "p" else 0 * t + 1 for k in names]
            self.made = how, np.stack(rows).astype("<f4")
            return dict(how=how, names=names, id="live1", gain=0.0)
        how, rows = self.made
        a = int(q.get("from", [0])[0])
        return rows.tobytes() if "curves" in q else bytes(2 * how["ch"] * max(0, min(int(q["n"][0]), how["n"] - a)))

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
    assert pg.eval_on_selector_all("#shtop .sh-well button", "l=>l.map(e=>e.textContent)") == ["Library", "Sketches", "Studio", "Mixtape"]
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
    assert "'beat1.js','mixtape-view.js','mixtape-live.js','mixtape-deck.js','mixtape-orders.js','mixtape-offers.js','mixtape-set.js','mixtape-sound.js','mixtape-timeline.js','mixtape.js'" in urllib.request.urlopen(base + "studio/shell.js").read().decode()
    for f, kind in (("mixtape.js", "javascript"), ("mixtape-orders.js", "javascript"), ("mixtape-view.js", "javascript"), ("beat1.js", "javascript"), ("beat1.css", "css"), ("mixtape.css", "css")):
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


def test_every_song_shows_its_tempo_and_the_list_can_be_cleared(make):
    stand = Stand()
    stand.unread = {2}
    pg = make(stand=stand, songs=[1, 3, 4], aside=[10], semis={"4": 1}, name="Late drive")
    assert not pg.is_visible("#mthi") and pg.locator(".mt-add .mt-bpm").count() == 0
    pg.click(".mt-tools [data-mt=add]")
    pg.wait_for_selector(".mt-pick")
    tempo = lambda title: pg.text_content(f'.mt-pick:has-text("{title}") .mt-c >> nth=1')  # noqa: E731
    assert [tempo(t) for t in ("Low Tide", "Second Window", "Interlude for Rain", "Night Bus Home")] == ["128", "124.5", "–", ""]   # (the last is not read yet)
    pg.click("[data-mt=shut]")
    pg.click("[data-mt=wipe]")
    assert order(pg) == aside(pg) == [] and pg.is_visible(".mt-empty") and not pg.is_visible("[data-mt=wipe]")
    assert pg.evaluate("SHELL.mixtape.state.semis") == {} and pg.input_value("#mtname") == "Late drive"
    pg.click("#mtoffer")                                              # ("4 songs taken out": Undo)
    assert order(pg) == [1, 3, 4] and aside(pg) == [10] and pg.evaluate("SHELL.mixtape.state.semis") == {"4": 1}
    pg.click("[data-mt=wipe]")
    assert "4 songs taken out" in pg.inner_text("#toast")
    pg.click("[data-mt=undo]")
    assert order(pg) == [1, 3, 4] and aside(pg) == [10]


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
    line = lambda k: pg.inner_text(f'.mt-join[data-join="{k}"] .mt-line').replace("\n", " ").strip()  # noqa: E731
    assert line("1>2") == "Works meets at 120.5 · both sing"
    assert line("2>6") == "Easy"                                    # 0.6% each: nothing to say
    assert line("6>4") == "Easy meets at 125.8 · +1" and line("4>8") == "Easy thin in the middle" and line("8>10") == "Off the beat fade over 24 seconds"
    assert "Unclear" in pg.inner_text('.mt-song[data-id="6"]') and "F# → G" in pg.inner_text('.mt-song[data-id="4"]')
    pg.click("[data-mt=why]")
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
    settled(pg)                                                     # (a line that comes in between would move the rows)
    a = pg.locator('.mt-song[data-id="2"]').bounding_box()
    pg.mouse.move(a["x"] + 90, a["y"] + 15)
    pg.mouse.down()
    pg.mouse.move(a["x"] + 90, a["y"] + 40, steps=3)
    pg.wait_for_selector(".mt-aside:visible")                      # (empty, it shows while a song is held)
    b = pg.locator(".mt-aside").bounding_box()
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


def test_what_nobody_waits_for_is_made_one_at_a_time(make):
    """The next join, the other styles, the place under the pointer: never two at once, however fast things are changed, and none for the Timeline but its own."""
    stand = Stand()
    stand.hold = {"preview", "other", "stretch"}
    pg = make(songs=[1, 2, 3, 4], stand=stand, size=(1440, 900))
    settled(pg)
    ahead = lambda: [w for w, _ in stand.held if w in ("preview", "other", "stretch")]  # noqa: E731
    until(pg, lambda: len(ahead()) == 1)
    for key in ("ArrowDown", "Shift+ArrowLeft", "ArrowRight", "ArrowDown", "ArrowLeft"):
        pg.keyboard.press(key)
        pg.wait_for_timeout(350)
        assert len(ahead()) == 1, key
    n = len(stand.calls)
    pg.click("[data-mt=vline]")
    pg.wait_for_function("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.length")
    for t in (2, 5, 9):
        pg.mouse.move(*there(pg, t))
        pg.wait_for_timeout(250)
    assert len(ahead()) == 1                                         # (the one asked for before is let finish first)
    stand.hold = set()
    while stand.held:
        stand.release()
    until(pg, lambda: stand.of("stretch"))
    pg.wait_for_timeout(300)
    assert not [b for w, b, _ in stand.calls[n:] if w in ("preview", "other", "view")]


def test_one_that_is_not_ready_says_it_is_being_prepared_and_a_failure_is_told(make):
    stand = Stand()
    stand.hold = {"preview"}
    pg = make(stand=stand, songs=[1, 2, 3])
    pg.click('.mt-join[data-join="2>3"] .mt-play')
    pg.wait_for_selector('.mt-join[data-join="2>3"].mt-wait .mt-spin:visible')
    assert "Preparing the sound" in pg.inner_text(".mt-ht")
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
    assert "No room left on the disk" in pg.inner_text(".mt-ht")
    stand.fail = {}
    pg.click("[data-mt=hear]")
    playing(pg, "3>1")


def test_only_one_thing_sounds_and_it_goes_on_in_another_place(make):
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
        assert not pg.evaluate("heard.paused") and not pg.is_visible("#mixtape"), place
        pg.click("#shplays button")
        assert pg.evaluate("heard.paused") and silent(pg), place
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


PLACES = ("library", "sketches", "mashup", "mixtape", "import", "check", "settings")
START = {"Studio": "CRATE.MX.name='Night';CRATE.mxPlay(true)", "Sketch": None, "Mixtape": None, "sample": "toggle(0,null)"}


@pytest.mark.parametrize("kind", list(START))
def test_what_sounds_is_named_with_stop_in_the_same_spot_in_every_place(make, kind):
    pg = make(songs=[1, 2, 3], size=(1280, 800))
    pill, seen = pg.locator("#shplays"), set()
    assert not pill.is_visible()
    if kind == "Mixtape":
        pg.click('.mt-join[data-join="1>2"] .mt-play')
        playing(pg, "1>2")
    elif kind == "Sketch":
        pg.evaluate("toggle(0,null)")
        pg.evaluate("stopAll();CRATE.skAdd(0)")
        pg.wait_for_function("SK.lanes[0]&&SK.lanes[0].state==='ok'", timeout=60000)
        pg.evaluate("SK.name='Rain';CRATE.skPlay()")
    else:
        pg.evaluate(START[kind])
    for place in PLACES + PLACES[:1]:
        pg.click(f"#shtop [data-sh={place}]")
        pg.wait_for_timeout(250)
        b = pg.locator("#shplays button").bounding_box()
        seen.add((round(b["x"]), round(b["y"])))
        assert pg.evaluate("([x,y])=>document.elementFromPoint(x,y).closest('#shplays')!==null", [b["x"] + b["width"] / 2, b["y"] + b["height"] / 2]), place
        words = pill.locator("span").inner_text()
        assert words == {"Studio": "Studio: Night", "Sketch": "Sketch: Rain"}.get(kind, words) and (kind != "Mixtape" or words.startswith("Mixtape: ") and " into " in words) and words, place
        pg.locator("#shplays button").click()                          # stops it here, and is gone; then it is started again as it was
        pg.wait_for_function("!CRATE.MX.on&&!SK.playing&&!players.size&&!SHELL.mixtape.hearing")
        assert not pill.is_visible(), place
        if kind == "Mixtape":
            pg.click("#shtop [data-sh=mixtape]")
            pg.click('.mt-join[data-join="1>2"] .mt-play')
            playing(pg, "1>2")
        elif kind == "Sketch":
            pg.evaluate("CRATE.skPlay()")
        else:
            pg.evaluate(START[kind])
        pg.wait_for_selector("#shplays:visible")
    assert max(x for x, _ in seen) - min(x for x, _ in seen) <= 3 and len({y for _, y in seen}) == 1, seen      # (the place's name in bold is a hair wider)


def test_space_in_mixtape_stops_a_mashup_first_and_each_start_stops_the_other(make):
    pg = make(songs=[1, 2, 3])
    pg.click("#shtop [data-sh=mashup]")
    pg.evaluate("CRATE.mxPlay(true)")
    pg.click("#shtop [data-sh=mixtape]")
    assert pg.evaluate("CRATE.MX.on")
    pg.keyboard.press("Space")
    assert not pg.evaluate("CRATE.MX.on") and pg.evaluate("SHELL.mixtape.hearing") is None
    pg.click('.mt-join[data-join="1>2"] .mt-play')
    playing(pg, "1>2")
    pg.click("#shtop [data-sh=mashup]")
    pg.evaluate("CRATE.mxPlay(true)")                                   # the mashup starts: the mixtape stops
    assert pg.evaluate("SHELL.mixtape.hearing") is None
    pg.click("#shtop [data-sh=mixtape]")
    pg.click('.mt-join[data-join="1>2"] .mt-play')                      # and the other way
    playing(pg, "1>2")
    assert not pg.evaluate("CRATE.MX.on")


def test_every_transition_shows_how_it_is_changed(make):
    """Found without reading anything: Edit on its row, handles in view with words on them, and a word at the pointer."""
    pg = make(songs=[1, 2, 3], size=(1440, 900))
    drawn(pg, "1>2")
    assert pg.inner_text(".mt-no") == "Transition 1 of 2"
    assert [pg.inner_text(f".mt-h{k} em") for k in ("start", "move", "end")] == ["Drag to start earlier", "16 bars", "Drag to end later"] and all(pg.is_visible(f".mt-h{k} em") for k in ("move", "end"))
    assert float(pg.evaluate("getComputedStyle(document.querySelector('.mt-hmove')).opacity")) > .8      # (with the pointer elsewhere)
    pg.mouse.move(700, 890)
    pg.click('.mt-join[data-join="2>3"] .mt-edit')
    drawn(pg, "2>3")
    assert pg.evaluate("SHELL.mixtape.current") == "2>3" and "mt-flash" in pg.get_attribute(".mt-pic", "class") and pg.evaluate("document.activeElement.dataset.h") == "move" and silent(pg)
    still(pg)
    b, (a, z) = pg.locator(".mt-pic").bounding_box(), pg.evaluate("(p=>[(p.data.over[0]-p.left)*p.scale,(p.data.over[1]-p.left)*p.scale])(SHELL.mixtape.picture)")
    for x, y, says in (((a + z) / 2, 45, "Drag to move"), (z + 1, 160, "Drag to end later · click to play"), (z + 60, 45, "Drag to end later"), (a - 1, 160, "Drag to start earlier · click to play"), (z - 20, b["height"] - 60, "Drag to slide this song · click to play"), (40, 150, "Click to play from here")):
        pg.mouse.move(b["x"] + x, b["y"] + y)
        assert pg.inner_text(".mt-pic .mt-does") == says and pg.is_visible(".mt-pic .mt-does")
    pg.mouse.move(b["x"] + z + 60, b["y"] + 45)                       # held by its words, too
    pg.mouse.down()
    pg.mouse.move(b["x"] + z + 60 - 3.2 * (z - a), b["y"] + 45, steps=6)    # (a bar is wide in this picture)
    pg.mouse.up()
    assert shaped(pg)[0]["a"] == 2 and shaped(pg)[0]["bars"] < 16
    settled(pg)
    pg.mouse.move(5, 5)
    assert not pg.is_visible(".mt-pic .mt-does")


def test_the_one_that_plays_or_comes_next_is_one_click_away(make):
    pg = make(songs=[1, 2, 3, 5], size=(1440, 900))
    assert not pg.is_visible("[data-mt=thisone]")
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    pg.click("[data-mt=all]")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    pg.wait_for_selector("[data-mt=thisone]:visible")
    want = pg.evaluate("SHELL.mixtape.hearing.near")
    pg.click("[data-mt=thisone]")
    assert pg.evaluate("[SHELL.mixtape.current,SHELL.mixtape.hearing.k,SHELL.mixtape.hearing.stay]") == [want, "*", True]
    pg.keyboard.press("Space")
    assert silent(pg) and not pg.is_visible("[data-mt=thisone]")


def test_other_orders_are_looked_at_heard_and_used(make):
    stand = Stand()
    stand.hold = {"orders", "preview"}
    pg = make(songs=[3, 1, 7, 2, 4], stand=stand, size=(1440, 900))
    settled(pg)
    fit = pg.inner_text(".mt-fit")
    assert re.fullmatch(r"Fit \d+", fit) and "can’t hear whether two styles" in pg.get_attribute(".mt-fit", "title")
    pg.click("[data-mt=orders]")
    until(pg, lambda: held(stand, "orders") and held(stand, "preview"))
    assert not pg.is_visible(".mt-pane") and "Working out" in pg.inner_text(".mt-onote") or "Looking" in pg.inner_text(".mt-onote")
    stand.release(held(stand, "orders")[0])                           # the best one comes first, by itself
    pg.wait_for_function("document.querySelectorAll('.mt-ord').length===2")
    until(pg, lambda: held(stand, "orders"))
    stand.release(held(stand, "orders")[0])
    pg.wait_for_function("document.querySelectorAll('.mt-ord').length>3")
    rows = pg.locator(".mt-ord")
    assert [b["n"] for b in stand.of("orders")] == [1, 6]
    assert "Yours, as it is" in rows.nth(0).inner_text() and fit.split()[1] == rows.nth(0).locator(".mt-ofit b").inner_text()
    fits = [int(t) for t in pg.locator(".mt-ofit b").all_inner_texts()][1:]
    assert fits == sorted(fits, reverse=True) and "Starts slow and climbs" in rows.nth(1).inner_text() and "easy" in rows.nth(1).inner_text() and "only 4 orders" in pg.inner_text(".mt-onote").lower()
    was, calls = order(pg), len(stand.of("plan"))
    rows.nth(1).hover()                                               # pointed at: the list and the strip show it, and nothing is changed
    shown = lambda: [int(x) for x in pg.eval_on_selector_all(".mt-songs .mt-song", "l=>l.map(e=>e.dataset.id)")]  # noqa: E731
    assert shown() == [1, 7, 2, 4, 3] and pg.eval_on_selector_all(".mt-moved", "l=>l.map(e=>e.dataset.id)") == ["3"] and order(pg) == was
    assert pg.evaluate("SHELL.mixtape.tape.data.songs.map(s=>s.id)") == [1, 7, 2, 4, 3]
    stand.hold = set()                                                # the sound of a join comes just now: it draws nothing over it
    assert held(stand, "preview")
    while stand.held:
        stand.release()
    pg.wait_for_function("SHELL.mixtape.ready.length>0")
    assert pg.evaluate("SHELL.mixtape.tape.data.songs.map(s=>s.id)") == [1, 7, 2, 4, 3]
    pg.mouse.move(700, 20)
    assert shown() == was and len(stand.of("plan")) == calls
    rows.nth(1).locator(".mt-ohear").click()                          # its weakest transition, without taking the order
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    assert stand.of("preview")[-1]["state"]["songs"] == [1, 7, 2, 4, 3] and order(pg) == was
    pg.wait_for_function("document.querySelector('#shplays span').textContent.includes(' into ')")
    rows.nth(1).locator(".mt-ohear").click()
    assert silent(pg)
    rows.nth(1).locator(".mt-ouse").click()
    assert order(pg) == [1, 7, 2, 4, 3]
    pg.mouse.move(700, 20)
    settled(pg)
    assert "In use" in rows.nth(1).inner_text() and "Yours, as it was" in rows.nth(0).inner_text() and len(stand.of("orders")) == 2      # (the same songs: not asked again)
    assert pg.is_visible("#mtoffer")
    pg.click("[data-mt=undo]")
    assert order(pg) == was and "Yours, as it is" in rows.nth(0).inner_text()
    assert not pg.is_visible("#mtoffer")                             # (its Undo would take back a step too many)
    pg.keyboard.press("Escape")
    assert not pg.is_visible(".mt-ords") and pg.is_visible(".mt-pane")


# --------------------------------------------------------------------------------------------- the Timeline

def tap(pg):
    """HEARD: how loud what goes out is, block by block: [[second of the clock, level], ...]"""
    pg.evaluate("""()=>{const a=window.TAP=AC.createScriptProcessor(1024,1,1),z=AC.createGain();z.gain.value=0;window.HEARD=[];const c=AudioNode.prototype.connect;
        a.onaudioprocess=e=>{const x=e.inputBuffer.getChannelData(0);let s=0;for(const v of x)s+=v*v;HEARD.push([AC.currentTime,Math.sqrt(s/x.length)])};c.call(a,z);c.call(z,AC.destination);
        AudioNode.prototype.connect=function(d,...r){if(d===AC.destination&&this!==z)c.call(this,a);return c.call(this,d,...r)}}""")


def timeline(make, *songs, **more):
    pg = make(songs=list(songs or (1, 2, 3, 4, 5)), size=(1440, 900), **more)
    settled(pg)
    pg.click("[data-mt=vline]")
    pg.wait_for_function("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.length&&SHELL.mixtape.settled")
    pg.wait_for_timeout(120)
    return pg


def there(pg, t, y=200):
    """the point of the picture where second t is"""
    b = pg.locator(".mt-lpic").bounding_box()
    return b["x"] + pg.evaluate("t=>SHELL.mixtape.line.spot(t)", t), b["y"] + y


def sounds_from(pg, t, by=.6):
    pg.wait_for_function("([t,by])=>(h=>h&&h.k==='*'&&h.s==='play'&&h.a.currentTime>=t-.02&&h.a.currentTime<t+by)(SHELL.mixtape.hearing)", arg=[t, by])


def test_the_timeline_shows_all_of_it_and_a_click_anywhere_plays_from_there(make):
    pg = timeline(make)
    d = pg.evaluate("(({length,songs,joins,bars})=>({length,songs:songs.map(s=>[s.id,s.from,s.to]),joins:joins.map(j=>j.k),bars:bars.length}))(SHELL.mixtape.line.data)")
    assert d == dict(length=16, songs=[[1, 0, 3], [2, 1, 7], [3, 5, 11], [4, 9, 15], [5, 13, 16]], joins=["1>2", "2>3", "3>4", "4>5"], bars=32)
    assert not pg.is_visible(".mt-body") and not pg.is_visible(".mt-tape") and silent(pg)
    for t in (9.3, 2.1, 14.4, .5):                                    # playing or not, forward or back: there, at once
        pg.mouse.click(*there(pg, t))
        sounds_from(pg, t)
        assert abs(pg.evaluate("SHELL.mixtape.line.head") - t) < .7 and pg.evaluate("SHELL.mixtape.hearing.a.sources") <= 3
    pg.keyboard.press("Space")
    at = pg.evaluate("SHELL.mixtape.line.head")
    assert silent(pg) and pg.is_visible(".mt-lpic .mt-now")            # the line stays where it was, and it goes on from there
    pg.keyboard.press("Space")
    sounds_from(pg, at)
    pg.wait_for_selector("#shplays:visible")
    pg.click("#shplays button")
    assert silent(pg)


def test_a_place_that_is_not_ready_says_so_there_and_a_stretch_comes_before_the_piece(make):
    stand = Stand()
    stand.hold = {"whole", "stretch"}
    pg = make(songs=[1, 2, 3, 4, 5], stand=stand, size=(1440, 900))
    settled(pg)
    pg.click("[data-mt=vline]")
    pg.wait_for_function("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.length===16&&SHELL.mixtape.settled")
    tap(pg)
    x, y = there(pg, 9.3)
    pg.mouse.click(x, y)
    until(pg, lambda: held(stand, "whole"))
    stand.release()                                                   # where the pieces lie
    until(pg, lambda: held(stand, "stretch"))
    b = pg.locator(".mt-lwait").bounding_box()
    assert "Getting it ready" in pg.inner_text(".mt-lwait") and abs(b["x"] - x) < 30 and pg.evaluate("SHELL.mixtape.hearing.s") == "wait"
    stand.release(held(stand, "stretch")[0])                          # the piece is still being made: it plays all the same
    sounds_from(pg, 9.3)
    assert not pg.is_visible(".mt-lwait")
    until(pg, lambda: held(stand, "whole"))
    stand.hold = set()
    while stand.held:
        stand.release()
    pg.evaluate("window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing;if(h&&h.a)LOG.push([AC.currentTime,h.a.currentTime,h.s])},20)")
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>13", timeout=15000)          # and goes over into it, and on, without a gap
    log = pg.evaluate("clearInterval(T)||LOG")
    assert {x[2] for x in log} == {"play"} and max(abs((b[1] - a[1]) - (b[0] - a[0])) for a, b in zip(log, log[1:])) < .03
    loud = [v for t, v in pg.evaluate("HEARD") if log[0][0] + .2 < t < log[-1][0] - .1]
    assert len(loud) > 60 and min(loud) > .75 * float(np.median(loud)) and max(loud) < 1.35 * float(np.median(loud)), (min(loud), max(loud))


def test_the_pointer_that_rests_makes_its_place_ready(make):
    pg = timeline(make)
    x, y = there(pg, 10.6)
    pg.mouse.move(x, y)
    until(pg, lambda: [b for b in pg.stand.of("stretch") if abs(b["from"] - 9.6) < .1])
    assert all(b["ahead"] is True for b in pg.stand.of("stretch")) and silent(pg)
    pg.wait_for_timeout(300)
    pg.stand.hold = {"stretch", "whole"}
    pg.mouse.click(x, y)
    sounds_from(pg, 10.6)                                              # nothing had to be asked for first


def test_a_server_without_it_still_plays_from_anywhere(make):
    stand = Stand()
    stand.old = {"timeline", "waves", "stretch"}
    pg = make(songs=[1, 2, 3, 4], stand=stand, size=(1440, 900))
    settled(pg)
    pg.click("[data-mt=vline]")
    pg.wait_for_function("SHELL.mixtape.line.data&&SHELL.mixtape.line.data.length>100")
    n = pg.evaluate("SHELL.mixtape.line.data.length")
    pg.mouse.click(*there(pg, n * .6))
    pg.wait_for_function("(h=>h&&h.s==='play'&&h.a.currentTime>4)(SHELL.mixtape.hearing)")
    assert abs(pg.evaluate("SHELL.mixtape.line.head") - n * .6) < n * .1


def test_closer_further_sideways_and_after_the_line(make):
    pg = timeline(make)
    line = "SHELL.mixtape.line"
    x, y = there(pg, 6)
    pg.mouse.move(x, y)
    pg.keyboard.down("Meta")
    for _ in range(6):
        pg.mouse.wheel(0, -120)
    pg.keyboard.up("Meta")
    pg.wait_for_function(f"{line}.scale>250")
    assert abs(there(pg, 6)[0] - x) < 2                                # what is under the pointer stays there
    until(pg, lambda: pg.stand.of("waves") or [c for c in pg.stand.calls if c[0] == "waves"])
    pg.wait_for_function(f"{line}.waves>0")
    pg.mouse.click(x, y)
    sounds_from(pg, 6)
    pg.wait_for_function(f"{line}.left>6.5", timeout=15000)            # the line goes out at the right: a page is turned
    left = pg.evaluate(f"{line}.left")
    pg.mouse.wheel(-3000, 0)                                           # looking elsewhere: it no longer goes along
    pg.wait_for_selector(".mt-lback:visible")
    assert not pg.evaluate(f"{line}.following") and pg.evaluate(f"{line}.left") < left
    pg.click(".mt-lback")
    pg.wait_for_function(f"{line}.following&&{line}.spot({line}.head)>0&&{line}.spot({line}.head)<1400")
    pg.keyboard.press("0")
    pg.wait_for_function(f"{line}.left===0&&Math.abs({line}.spot(16)-document.querySelector('.mt-lpic').clientWidth)<2")
    pg.wait_for_timeout(100)
    n = pg.evaluate(f"{line}.paints")
    pg.wait_for_timeout(700)
    assert pg.evaluate(f"{line}.paints") - n <= 1 and pg.evaluate("SHELL.mixtape.hearing.s") == "play"          # playing alone draws nothing


def test_a_stretch_is_marked_along_the_ruler_and_repeats(make):
    pg = timeline(make)
    (x0, y), (x1, _) = there(pg, 5.1, 25), there(pg, 6.9, 25)
    pg.mouse.move(x0, y)
    pg.mouse.down()
    pg.mouse.move(x1, y, steps=6)
    pg.mouse.up()
    assert pg.evaluate("SHELL.mixtape.line.loop") == [5, 7] and "Repeats 4 bars" in pg.inner_text(".mt-lloop") and silent(pg)     # to the bars
    pg.keyboard.press("Space")
    sounds_from(pg, 5)
    pg.evaluate("window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing;if(h&&h.a)LOG.push([AC.currentTime,h.a.currentTime])},15)")
    pg.wait_for_timeout(5200)
    log = pg.evaluate("clearInterval(T)||LOG")
    assert min(t for _, t in log) > 4.9 and max(t for _, t in log) < 7.05
    turns = [a[0] for a, b in zip(log, log[1:]) if b[1] < a[1] - 1]
    assert len(turns) >= 2 and all(abs(b - a - 2) < .05 for a, b in zip(turns, turns[1:])) and pg.evaluate("SHELL.mixtape.hearing.a.sources") <= 5      # in time
    pg.click("[data-mt=vlist]")                                        # it goes on in the other view, which says so
    assert pg.evaluate("SHELL.mixtape.hearing.s") == "play" and pg.is_visible("[data-mt=unloop]")
    pg.click("[data-mt=unloop]")
    assert not pg.is_visible("[data-mt=unloop]") and pg.evaluate("SHELL.mixtape.hearing.a.loop") is None
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>8", timeout=8000)


def test_a_transition_is_selected_there_and_opened_and_what_plays_goes_on(make):
    pg = timeline(make)
    pg.mouse.click(*there(pg, 1.5))
    sounds_from(pg, 1.5)
    b = pg.locator(".mt-lpic").bounding_box()
    x, y = pg.evaluate("SHELL.mixtape.line.markSpot('3>4')")
    pg.mouse.click(b["x"] + x, b["y"] + y)
    assert pg.evaluate("SHELL.mixtape.current") == "3>4" and "3 of 4: Low Tide into Copper Wire" == pg.inner_text(".mt-lname") and pg.evaluate("SHELL.mixtape.hearing.s") == "play"
    was = pg.evaluate("window.OLD=SHELL.mixtape.hearing.a;OLD.currentTime")
    steps = pg.is_enabled("[data-mt=undo]")
    pg.click("[data-l=open]")
    drawn(pg, "3>4")
    assert pg.is_visible(".mt-body") and not pg.is_visible(".mt-line2") and pg.evaluate("SHELL.mixtape.hearing.a===OLD&&!!OLD.playing") and pg.evaluate("OLD.currentTime") >= was
    pg.keyboard.press("Shift+ArrowLeft")                               # changed there while it plays
    assert shaped(pg)[0]["a"] == 3 and pg.is_enabled("[data-mt=undo]") and not steps
    pg.click("[data-mt=vline]")
    pg.wait_for_function("SHELL.mixtape.hearing.a!==OLD&&SHELL.mixtape.hearing.s==='play'")
    pg.keyboard.press("Meta+z")                                        # the same undo in both
    assert shaped(pg) == []
    pg.keyboard.press("ArrowUp")
    assert pg.evaluate("SHELL.mixtape.current") == "2>3" and shaped(pg) == []
    pg.keyboard.press("ArrowRight")                                    # (moves the line here, not the transition)
    pg.keyboard.press("2")
    assert shaped(pg) == []
    pg.reload()
    pg.wait_for_function("window.SHELL&&SHELL.ready&&SHELL.mixtape")
    pg.click("#shtop [data-sh=mixtape]")
    assert pg.is_visible(".mt-line2")                                  # the view is kept


def handle(pg, g):
    b = pg.locator(f'.mt-lh[data-g="{g}"]').bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + (b["height"] / 2 if g != "end" else b["height"] - 6)


def test_a_transition_is_moved_and_lengthened_in_the_timeline_by_its_handles_only(make):
    pg = timeline(make)
    pg.click("[data-mt=vline]")
    bar = pg.evaluate("SHELL.mixtape.line.scale") / 8                  # px of a bar of the transitions
    assert [pg.inner_text(f".mt-lh-{h} em") for h in ("move", "start", "end", "swap")] == ["16 bars", "Drag to start earlier", "Drag to end later", "Bass changes here"]
    x, y = handle(pg, "move")
    pg.mouse.move(x, y)
    assert "Drag to move" in pg.inner_text(".mt-does")
    pg.mouse.down()
    pg.mouse.move(x + 7 * bar, y, steps=5)
    assert pg.inner_text(".mt-lgh") == "From bar 105" and shaped(pg) == []                   # 7 bars: the nearest four are 8. Nothing is changed while it is held
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=104, into=8)] and silent(pg)
    pg.wait_for_function("SHELL.mixtape.line.data.joins[0].from===1.5")
    assert not pg.is_visible(".mt-lgh")
    pg.keyboard.press("Meta+z")                                        # one step
    assert shaped(pg) == [] and pg.is_disabled("[data-mt=undo]")
    pg.wait_for_function("SHELL.mixtape.line.data.joins[0].from===1")
    x, y = handle(pg, "end")
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x - 7 * bar, y, steps=5)
    assert pg.inner_text(".mt-lgh") == "8 bars"
    pg.mouse.up()
    assert shaped(pg)[0]["bars"] == 8
    pg.keyboard.press("Meta+z")
    pg.wait_for_function("SHELL.mixtape.line.data.joins[0].to===3")
    x, y = handle(pg, "move")
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + 60 * bar, y, steps=5)
    pg.keyboard.press("Escape")                                        # given up: it springs back
    pg.mouse.up()
    pg.wait_for_selector(".mt-lgh", state="hidden")
    assert shaped(pg) == [] and silent(pg)
    x, y = there(pg, 5.6, 300)                                         # on the overlap itself a click plays, and a drag changes nothing
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + 90, y, steps=4)
    pg.mouse.up()
    assert shaped(pg) == [] and silent(pg)
    pg.mouse.click(x, y)
    sounds_from(pg, 5.6)
    b = pg.locator(".mt-lpic").bounding_box()                          # another transition's bar: a click selects it, a drag moves it
    mx, my = pg.evaluate("SHELL.mixtape.line.markSpot('2>3')")
    pg.mouse.move(b["x"] + mx, b["y"] + my)
    pg.mouse.down()
    pg.mouse.move(b["x"] + mx - 8 * bar, b["y"] + my, steps=5)
    pg.mouse.up()
    assert shaped(pg)[0]["a"] == 2 and shaped(pg)[0]["out"] == 88 and pg.evaluate("SHELL.mixtape.current") == "2>3"


def test_a_song_is_carried_by_its_name_to_another_place(make):
    pg = timeline(make)
    x, y = there(pg, 9, 0)
    y = pg.locator(".mt-lpic").bounding_box()["y"] + pg.evaluate("document.querySelector('.mt-lpic').clientHeight/2+30")
    x += 30                                                            # the name of the fourth song, in the lower row
    pg.mouse.move(x, y)
    assert "Drag to another place in the order" in pg.inner_text(".mt-does"), pg.inner_text(".mt-does")
    pg.mouse.down()
    pg.mouse.move(*there(pg, 11, 300), steps=4)
    assert "stays where it is" in pg.inner_text(".mt-ghost") and not pg.is_visible(".mt-lput")
    pg.mouse.move(*there(pg, 2.5, 300), steps=6)
    assert pg.inner_text(".mt-ghost") == "Copper Wire: between Tin Roof and Night Bus Home" and pg.is_visible(".mt-lput")
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert order(pg) == [1, 2, 3, 4, 5] and not pg.locator(".mt-ghost").count() and silent(pg)
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(*there(pg, 2.5, 300), steps=6)
    pg.mouse.up()
    assert order(pg) == [1, 4, 2, 3, 5]
    pg.wait_for_function("SHELL.mixtape.line.data.songs.map(s=>s.id).join()==='1,4,2,3,5'")
    pg.keyboard.press("Meta+z")
    assert order(pg) == [1, 2, 3, 4, 5] and pg.is_disabled("[data-mt=undo]")


def test_its_style_length_and_fix_are_in_the_bar_and_the_parts_have_rows_there(make):
    stand = Stand()
    stand.taken = True
    pg = timeline(make, 1, 2, 3, stand=stand)
    assert pg.inner_text(".mt-lsel .mt-kind") == "Slow blend" and pg.is_visible(".mt-lsel [data-mt=fix]") and "16 bars" in pg.inner_text(".mt-lh-move")
    kind(pg, "Filter sweep")
    assert shaped(pg) == [dict(a=1, b=2, blend="filter")]
    settled(pg)
    kind(pg, "Stems")
    pg.wait_for_function("SHELL.mixtape.line.data.joins[0].parts&&SHELL.mixtape.settled")
    pg.wait_for_selector(".mt-lh-drums:visible")
    pg.click("[data-mt=kind]")                                         # (over the picture here, until it is put away)
    assert pg.locator(".mt-lrow").all_inner_texts() == ["Voice", "Music", "Bass", "Drums"] and not pg.is_visible(".mt-lh-swap")
    bar = pg.evaluate("(l=>(l.spot(l.data.joins[0].to)-l.spot(l.data.joins[0].from))/16)(SHELL.mixtape.line)")
    x, y = handle(pg, "drums")
    pg.mouse.move(x, y)
    assert "the drums change here" in pg.inner_text(".mt-does")
    pg.mouse.down()
    pg.mouse.move(x + 2 * bar, y, steps=4)
    assert pg.inner_text(".mt-lgh") == "Drums at bar 6"
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="BBBA", drums=6)]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click(".mt-lsel [data-mt=taken]")                               # (whose parts are heard is stepped through there too, and nothing starts to play)
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="BABA")] and silent(pg)
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.inner_text(".mt-lsel .mt-rank") == "2nd of 14"
    fix(pg, "Start over")
    assert shaped(pg) == []
    pg.click("[data-mt=vlist]")                                        # and the same buttons are back in the other view
    assert pg.inner_text(".mt-pane .mt-kind") == "Slow blend" and "bars" in pg.inner_text(".mt-pane .mt-hmove") and pg.is_visible(".mt-pane [data-mt=fix]")
    assert pg.evaluate("[...document.querySelector('.mt-hd').children].map(e=>e.dataset.mt||e.className).join()") == "hear,mt-ways,sh-sp,bridge,fix,next"


def test_a_change_is_heard_while_a_stretch_repeats_without_a_jump(make):
    pg = timeline(make)
    (x0, y), (x1, _) = there(pg, .55, 25), there(pg, 3.4, 25)
    pg.mouse.move(x0, y)
    pg.mouse.down()
    pg.mouse.move(x1, y, steps=6)
    pg.mouse.up()
    tap(pg)
    pg.keyboard.press("Space")
    sounds_from(pg, .5)
    pg.evaluate("window.OLD=SHELL.mixtape.hearing.a;window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing;if(h&&h.a)LOG.push([AC.currentTime,h.a.currentTime,h.s])},15)")
    pg.wait_for_timeout(700)
    bar = pg.evaluate("SHELL.mixtape.line.scale") / 8
    x, y = handle(pg, "end")
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x - 8 * bar, y, steps=4)
    pg.mouse.up()
    assert shaped(pg)[0]["bars"] == 8
    pg.wait_for_function("SHELL.mixtape.hearing.a!==OLD&&SHELL.mixtape.hearing.s==='play'")
    pg.wait_for_timeout(4200)
    log, loop = pg.evaluate("clearInterval(T)||LOG"), pg.evaluate("SHELL.mixtape.hearing.a.loop")
    assert {s for *_, s in log} == {"play"} and loop and pg.evaluate("SHELL.mixtape.hearing.a.sources") <= 5 and not pg.evaluate("OLD.sources")
    back = [(a, b) for a, b in zip(log, log[1:]) if b[1] < a[1] - .1]
    assert all(abs(b[1] - loop[0]) < .2 for _, b in back), (loop, back)
    assert max(t for _, t, _ in log) < 3.6      # (it only ever goes back to the start of the stretch)
    loud = [v for t, v in pg.evaluate("HEARD") if log[0][0] + .2 < t < log[-1][0] - .1]
    assert min(loud) > .6 * float(np.median(loud))                    # and never falls silent


def test_a_song_is_put_elsewhere_while_the_mix_plays_and_the_music_goes_on(make):
    """The song that sounds goes on where it was, wherever it is now; and a second change before the first is heard is the one that is."""
    pg = timeline(make)
    tap(pg)
    pg.mouse.click(*there(pg, 3.6))                                    # in the second song, by itself
    sounds_from(pg, 3.6)
    pg.evaluate("window.OLD=SHELL.mixtape.hearing.a;window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing;LOG.push([AC.currentTime,h&&h.a?h.a.currentTime:null,h?h.s:'none'])},15)")
    where = "(t=>{const s=SHELL.mixtape.line.data.songs.find(s=>s.id===2);return [s.from,t-s.from]})(SHELL.mixtape.hearing.a.currentTime)"
    name = lambda k: pg.evaluate("k=>{const s=SHELL.mixtape.line.data.songs[k];return [SHELL.mixtape.line.spot(s.from)+40,k%2]}", k)  # noqa: E731
    b = pg.locator(".mt-lpic").bounding_box()
    x, low = name(3)                                                   # the fourth song, before the first
    y = b["y"] + (b["height"] / 2 + 30 if low else 55)
    pg.mouse.move(b["x"] + x, y)
    pg.mouse.down()
    pg.mouse.move(b["x"] + 6, y, steps=8)
    pg.mouse.up()
    assert order(pg) == [4, 1, 2, 3, 5]
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.a!==OLD&&SHELL.mixtape.hearing.s==='play'&&SHELL.mixtape.line.data.songs[0].id===4")
    was, into = pg.evaluate(where)
    assert was == 5 and 2 < into < 6                                   # still the second song, as far into it as it was
    pg.stand.hold = {"whole", "stretch"}                               # two changes, the first still being made
    pg.click("[data-mt=undo]")
    until(pg, lambda: held(pg.stand, "whole"))
    pg.click("[data-mt=redo]")
    until(pg, lambda: len(held(pg.stand, "whole")) > 1)
    pg.stand.hold = set()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'&&!SHELL.mixtape.hearing.next")
    pg.wait_for_timeout(700)
    log = pg.evaluate("clearInterval(T)||LOG")
    assert order(pg) == [4, 1, 2, 3, 5] and {s for *_, s in log} == {"play"} and pg.evaluate("SHELL.mixtape.hearing.a.sources") <= 3
    assert pg.evaluate("SHELL.mixtape.hearing.a.plan.pieces.map(p=>JSON.parse(p.key)[0].join('>')).join()") == "4>1,1>2,2>3,3>5"
    pg.stand.hold = {"stretch"}                                        # a change that is taken back while its sound is still being made
    pg.click("[data-mt=undo]")
    until(pg, lambda: held(pg.stand, "stretch"))
    pg.wait_for_function("SHELL.mixtape.hearing.next")
    pg.click("[data-mt=redo]")
    pg.wait_for_function("SHELL.mixtape.settled&&!SHELL.mixtape.hearing.next")          # nothing is being prepared any more
    pg.stand.hold = set()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_timeout(800)
    assert pg.evaluate("SHELL.mixtape.hearing.a.playing&&SHELL.mixtape.hearing.a.sources>0")
    end = pg.evaluate("AC.currentTime")
    loud = [v for t, v in pg.evaluate("HEARD") if log[0][0] + .2 < t < end - .1]
    assert min(loud) > .5 * float(np.median(loud))                    # and it never fell silent


# ------------------------------------------------------------------------------------------ swap, bridge, pins, count
def offers(pg):
    pg.wait_for_function("SHELL.mixtape.offers.on&&(SHELL.mixtape.offers.list.length||document.querySelector('.mt-offers .mt-onote').textContent!=='Looking for songs that fit here')")
    return pg.evaluate("SHELL.mixtape.offers.list.map(o=>o.track)")


def test_a_song_is_swapped_for_one_that_was_heard_there_first(make):
    stand = Stand(16)
    stand.more, stand.unread = 175, {16}
    for i in (13, 14, 15):
        stand.songs[i].update(bpm=120.0 + i - 13, title=f"Spare {i}")
    pg = make(songs=[1, 2, 5, 4], aside=[7], stand=stand, size=(1440, 900))
    settled(pg)
    was, reads = order(pg), len(stand.of("read"))
    pg.click('.mt-song[data-id="2"] [data-mt=swap]')                   # one click away, on each song
    got = offers(pg)
    assert len(got) == 5 and got[0] == 7 and 2 not in got              # (those of Not placed first)
    assert pg.locator(".mt-offer").count() == 3 and pg.inner_text(".mt-fall") == "2 more"
    said = pg.inner_text(".mt-offers")
    assert "In place of “Night Bus Home”" in said and "your ear" in said and "best" not in said.lower() and "from Not placed" in said and "Fit" in said
    assert "175 more songs might fit once they are read." in said
    row = pg.locator(".mt-offer").first
    assert row.locator("[data-fhear]").count() == 2 and ": Tin Roof into Halfway There" in row.inner_text()
    pg.wait_for_timeout(400)
    assert silent(pg) and len(stand.of("read")) == reads and order(pg) == was          # nothing plays, is read or changes by itself
    row.locator("[data-fhear]").nth(1).click()                         # heard before it is taken
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    asked = [b for w, b, _ in stand.calls if w in ("preview", "other") and b["b"] == 5 and b["a"] == 7][-1]
    assert asked["state"]["songs"] == [1, 7, 5, 4] and order(pg) == was and row.locator(".mt-fhear.mt-on").count() == 1
    row.locator("[data-fhear]").nth(1).click()
    assert silent(pg)
    pg.click(".mt-fall")
    assert pg.locator(".mt-offer").count() == 5
    row.locator("[data-ftake]").click()
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.current==='1>7'")        # its first join is the one shown
    assert order(pg) == [1, 7, 5, 4] and pg.evaluate("SHELL.mixtape.state.aside") == [2] and not pg.is_visible(".mt-offers")
    assert "You swapped it for “Halfway There”" in pg.inner_text('.mt-song[data-id="2"]') and silent(pg)
    pg.click("[data-mt=undo]")                                         # one step
    assert order(pg) == was and pg.evaluate("SHELL.mixtape.state.aside") == [7] and pg.is_disabled("[data-mt=undo]")


def test_the_offers_follow_the_mixtape_and_songs_are_read_when_added(make):
    stand = Stand(14)
    stand.more = 1
    pg = make(songs=[1, 2, 5, 4], stand=stand, size=(1440, 900))
    settled(pg)
    pg.click('.mt-song[data-id="2"] [data-mt=swap]')
    offers(pg)
    n = len(stand.of("swap"))
    pg.focus('.mt-song[data-id="4"] .mt-grip')
    pg.keyboard.press("Alt+ArrowUp")                                   # changed under it: asked again
    until(pg, lambda: len(stand.of("swap")) == n + 1)
    assert stand.of("swap")[-1]["state"]["songs"] == order(pg) == [1, 2, 4, 5]
    assert "1 more song might fit once it is read." in pg.inner_text(".mt-fmore")
    pg.click(".mt-fmore [data-mt=add]")
    assert pg.is_visible(".mt-add") and not pg.is_visible(".mt-offers") and not stand.of("read")
    pg.keyboard.press("Escape")
    pg.click('.mt-song[data-id="2"] [data-mt=swap]')
    offers(pg)
    pg.click('.mt-song[data-id="2"] [data-mt=remove]')                 # the song is gone: nothing to swap
    assert not pg.is_visible(".mt-offers") and pg.is_visible(".mt-pane")


def test_a_bridge_is_looked_for_only_where_two_songs_do_not_join_well(make):
    stand = Stand(13)
    stand.songs[13].update(bpm=122.0, title="Between")
    pg = make(songs=[1, 5, 12], stand=stand, size=(1440, 900))          # 118, 121, 125: works, works
    settled(pg)
    for k in ("1>5", "5>12"):
        pg.click(f'.mt-join[data-join="{k}"] .mt-line')
        assert not pg.is_visible("[data-mt=bridge]"), k
    pg.evaluate("SHELL.mixtape.stop()")
    pg = make(songs=[1, 12, 10], stand=stand, size=(1440, 900))         # 118 into 125 is rough, 125 into 92 off the beat
    settled(pg)
    pg.click('.mt-join[data-join="1>12"] .mt-line')
    pg.click("[data-mt=bridge]")
    got = offers(pg)
    assert got and stand.of("bridge")[-1]["a"] == 1 and "Between “Tin Roof” and “Undertow”" in pg.inner_text(".mt-offers") and "Now: Rough" in pg.inner_text(".mt-fnow")
    pg.click(".mt-offer [data-ftake]")
    pg.wait_for_function("SHELL.mixtape.settled")
    assert order(pg) == [1, got[0], 12, 10]
    pg.click(f'.mt-join[data-join="12>10"] .mt-line')
    pg.click("[data-mt=bridge]")
    assert offers(pg) == [] and "No song that is read goes well with both of these." in pg.inner_text(".mt-offers") and not pg.is_visible(".mt-osure")      # none: said plainly


def test_pins_are_in_the_song_s_own_menu_and_kept_with_the_mixtape(make):
    pg = make(songs=[1, 2, 5, 4], aside=[7], size=(1440, 900))
    settled(pg)

    def choose(i, t):
        pg.hover(f'.mt-song[data-id="{i}"]')
        pg.click(f'.mt-song[data-id="{i}"] .mt-dots')
        pg.locator(".sh-menu button", has_text=t).click()
    pins = lambda: pg.evaluate("SHELL.mixtape.state.pins||null")  # noqa: E731
    assert pins() is None
    choose(5, "Keep it first")
    assert pins() == {"5": "first"} and "Pinned first" in pg.inner_text('.mt-song[data-id="5"]')
    choose(2, "Keep it first")                                         # one at most is first
    assert pins() == {"2": "first"}
    choose(4, "Keep it here")
    choose(7, "Keep it last")                                          # (also one that isn't placed)
    pg.click("[data-mt=suggest]")
    until(pg, lambda: pg.stand.of("suggest"))
    assert pg.stand.of("suggest")[-1]["state"]["pins"] == pins() == {"2": "first", "4": "here", "7": "last"}
    pg.wait_for_function("SHELL.mixtape.settled")
    choose(4, "Keep it here")                                          # the same again: let go
    assert pins() == {"2": "first", "7": "last"}
    pg.click("[data-mt=undo]")
    assert pins() == {"2": "first", "4": "here", "7": "last"}
    pg.click('.mt-song[data-id="2"] [data-mt=swap]')
    offers(pg)
    pg.click(".mt-offer [data-ftake]")                                 # swapped out: it would come back with the next order
    assert "2" not in pins()


def test_a_song_is_swapped_while_the_whole_mix_plays_and_it_plays_on(make):
    pg = make(songs=[1, 2, 5, 4], aside=[7], size=(1440, 900))
    settled(pg)
    tap(pg)
    pg.click("[data-mt=all]")
    pg.wait_for_function("(h=>h&&h.a&&h.s==='play'&&h.a.currentTime>.3)(SHELL.mixtape.hearing)")
    pg.click('.mt-song[data-id="5"] [data-mt=swap]')
    got = offers(pg)
    assert got and (7 not in got or got[0] == 7), got                   # (Not placed first, if it fits there)
    new = got[0]
    assert pg.evaluate("SHELL.mixtape.hearing.s") == "play"             # (looking for offers stops nothing)
    pg.evaluate("window.OLD=SHELL.mixtape.hearing.a;window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing;LOG.push([AC.currentTime,h?h.s:'none',h&&h.a?h.a.currentTime:null])},15)")
    t = pg.evaluate("SHELL.mixtape.hearing.a.currentTime")
    pg.click(".mt-offer [data-ftake]")
    assert order(pg) == [1, 2, new, 4]
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.hearing&&SHELL.mixtape.hearing.a!==OLD&&SHELL.mixtape.hearing.s==='play'&&!SHELL.mixtape.hearing.next")
    pg.wait_for_timeout(600)
    log = pg.evaluate("clearInterval(T)||LOG")
    assert {s for _, s, _ in log} == {"play"} and t < log[-1][2] < t + 15        # from the same place on
    assert pg.evaluate("SHELL.mixtape.hearing.a.plan.pieces.map(p=>JSON.parse(p.key)[0].join('>')).join()") == f"1>2,2>{new},{new}>4"
    loud = [v for x, v in pg.evaluate("HEARD") if log[0][0] + .2 < x < log[-1][0] - .1]
    assert min(loud) > .5 * float(np.median(loud))                     # and it never fell silent
    pg.click('.mt-song[data-id="2"] [data-mt=swap]')
    offers(pg)
    pg.click("[data-fhear] >> nth=0")                                  # a join of an offer, asked for: that is heard instead of the mix
    pg.wait_for_function("(h=>h&&h.s==='play'&&String(h.order).startsWith('offer '))(SHELL.mixtape.hearing)")


def test_a_pin_that_costs_the_most_is_said(make):
    pg = make(songs=[1, 2, 5, 4], size=(1440, 900), pins={"5": "first"})
    settled(pg)
    said = lambda: pg.evaluate("document.getElementById('toast').innerText")  # noqa: E731
    pg.stand.costs = [dict(what="pin", track=5, cost=.8, size="big"), dict(what="key", track=None, cost=.1, size="some")]
    pg.click("[data-mt=suggest]")
    pg.wait_for_function("document.getElementById('toast').innerText.includes('Pinning')")
    assert "Pinning “Salt” costs the most: the joins would fit better without it" in said()
    pg.stand.costs = [dict(what="pin", track=5, cost=.1, size="some")]  # little: nothing to say
    n = len(pg.stand.of("suggest"))
    pg.click("[data-mt=suggest]")
    until(pg, lambda: len(pg.stand.of("suggest")) == n + 1)
    pg.wait_for_function("SHELL.mixtape.settled&&!document.getElementById('toast').innerText.includes('Pinning')")


def test_a_menu_with_no_room_opens_beside_its_button_never_over_it(make):
    """Over it, the second click of a double click would choose something."""
    pg = make(songs=[1, 2, 5, 4, 12, 10], size=(1280, 800))
    settled(pg)
    for i in (1, 5, 10):
        pg.click(f'.mt-song[data-id="{i}"] .mt-dots')
        b, m = pg.locator(f'.mt-song[data-id="{i}"] .mt-dots').bounding_box(), pg.locator(".sh-menu").bounding_box()
        assert m["x"] >= b["x"] + b["width"] or m["x"] + m["width"] <= b["x"] or m["y"] >= b["y"] + b["height"] or m["y"] + m["height"] <= b["y"], i
        assert m["x"] >= 0 and m["x"] + m["width"] <= 1280 and m["y"] >= 0 and m["y"] + m["height"] <= 800, i
        pg.keyboard.press("Escape")


def test_half_or_double_the_tempo_says_which_joins_it_undoes_first(make):
    mine = [dict(a=1, b=2, bars=8), dict(a=5, b=4, bars=8)]
    pg = make(songs=[1, 2, 5, 4], size=(1440, 900), joins=mine)
    stand, joins = pg.stand, lambda: pg.evaluate("SHELL.mixtape.state.joins")
    settled(pg)
    pg.click('.mt-join[data-join="1>2"] .mt-line')
    assert pg.locator(".mt-cb .mt-facts svg").count() == 1             # it shows that it opens something
    pg.click(".mt-cb .mt-facts")
    menu = pg.inner_text(".sh-menu")
    assert "61.5 instead of 123" in menu and "246 instead of 123" in menu
    pg.locator(".sh-menu button", has_text="Half the tempo").click()
    assert "“Night Bus Home” would have half as many bars, so the join you shaped with it no longer fits" in pg.inner_text(".mt-note") and not stand.of("count")
    pg.click(".mt-note button:has-text('Cancel')")
    assert joins() == mine and not stand.of("count")
    pg.click(".mt-cb .mt-facts")
    pg.locator(".sh-menu button", has_text="Half the tempo").click()
    pg.click(".mt-note button:has-text('Halve the tempo')")
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.state.joins.length===1")
    assert stand.of("count") == [dict(id=2, count=.5)] and joins() == mine[1:] and "61.5" in pg.inner_text('.mt-song[data-id="2"]')
    pg.click("[data-mt=undo]")                                         # one step: the tempo and the join
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.state.joins.length===2")
    assert joins() == mine and stand.of("count")[-1] == dict(id=2, count=None) and "123" in pg.inner_text('.mt-song[data-id="2"]') and pg.is_disabled("[data-mt=undo]")
    pg.click("[data-mt=redo]")
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.state.joins.length===1")
    assert stand.of("count")[-1]["count"] == .5
    pg.click(".mt-join .mt-line >> nth=0")
    pg.click(".mt-cb .mt-facts")
    assert "Double the tempo" not in pg.inner_text(".sh-menu")          # (yours already: only back to what was found)
    pg.locator(".sh-menu button", has_text="You had it counted at 61.5").click()                    # no join shaped with it now: done at once
    until(pg, lambda: stand.of("count")[-1]["count"] is None)


# --------------------------------------------------------------------------------------------- the pictures

def drawn(pg, k=None):
    """the picture of a join (the current one) is on screen"""
    pg.wait_for_function("k=>(p=>p.data&&p.data.k===(k||SHELL.mixtape.current)&&document.querySelector('.mt-layer canvas'))(SHELL.mixtape.picture)", arg=k)


# how many rows of the picture are solid at a time of the file, above and below the center line
SOLID = """t=>{const p=SHELL.mixtape.picture,c=document.querySelector('.mt-layer canvas'),s=c.width/parseFloat(c.style.width),n=6,x=Math.round((t-p.left)*p.scale*s),d=c.getContext('2d').getImageData(x,0,n,c.height).data;
 const top=88*s,mid=top+(c.height-32*s-top)/2,out=[0,0];for(let y=0;y<c.height;y++)for(let i=0;i<n;i++){const o=(y*n+i)*4;if(d[o+3]>240&&y>top&&y<c.height-34*s&&Math.abs(y-mid)>2)out[y<mid?0:1]++}return out.map(v=>v/n/s)}"""


def test_the_picture_of_a_join_is_there_before_its_sound(make):
    stand = Stand()
    stand.hold, stand.secs = {"preview"}, 60.0
    pg = make(stand=stand, songs=[1, 2, 3])
    drawn(pg, "1>2")
    said = pg.evaluate("SHELL.mixtape.picture.said")
    assert {"118", "meets at 120.5", "123", "Bass changes here", "Verse", "Intro", "97", "1"} <= set(said)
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
    assert "Bass changes here" not in said and not [w for w in said if "meets" in w] and "92" in said


def test_a_closer_look_shows_four_bars_and_goes_along_without_drawing_again(make):
    stand = Stand()
    stand.secs = 60.0
    pg = make(stand=stand, songs=[1, 2, 3])
    drawn(pg)
    whole = pg.evaluate("SHELL.mixtape.picture.scale")
    closer(pg)
    bars = pg.evaluate("(p=>document.querySelector('.mt-pic').clientWidth/p.scale/(240/120.5))(SHELL.mixtape.picture)")
    assert 4 <= bars <= 4.6 and pg.get_attribute("[data-mt=closer]", "aria-label") == "Whole join"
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
    pg.wait_for_function("document.querySelector('.mt-ht').innerText.includes('No picture of it. The songs could not be drawn')")
    pg.click("[data-mt=hear]")
    playing(pg, "3>1")


def test_the_whole_mixtape_is_one_strip_with_a_mark_for_each_join(make):
    pg = make(songs=[1, 2])
    assert not pg.is_visible(".mt-tape")                            # (two songs are one join: it is shown already)
    pg = make(songs=[1, 2, 3, 10, 5])
    drawn(pg)
    d = pg.evaluate("(({songs,joins,secs})=>({songs:songs.map(s=>[s.id,s.from,s.to,s.hue]),joins:joins.map(j=>[j.k,j.from,j.to,j.word,j.cur]),secs}))(SHELL.mixtape.tape.data)")
    assert [s[0] for s in d["songs"]] == [1, 2, 3, 10, 5] and [s[3] for s in d["songs"]] == ["a", "b", "", "", ""] and [j[4] for j in d["joins"]] == [True, False, False, False]
    assert all(a[2] == b[2] and b[1] < a[2] for a, b in zip(d["songs"], d["joins"])) and d["songs"][-1][2] == d["secs"]   # each join lies at the end of its song
    box = pg.locator(".mt-tape").bounding_box()
    k, a, b = d["joins"][2][:3]
    x, y = pg.evaluate("k=>SHELL.mixtape.tape.mark(k)", k)
    pg.mouse.move(box["x"] + x, box["y"] + y)
    assert "click to change it" in pg.get_attribute(".mt-tape", "title")
    pg.mouse.click(box["x"] + x, box["y"] + y)                      # its own mark selects it, to be changed
    assert k == "3>10" and pg.evaluate("SHELL.mixtape.current") == k and silent(pg)
    drawn(pg, k)
    pg.mouse.click(box["x"] + (a + b) / 2 / d["secs"] * box["width"], box["y"] + 40)     # anywhere else plays from there, whether anything played or not
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.k==='*'&&SHELL.mixtape.hearing.s==='play'")
    pg.keyboard.press(" ")
    assert silent(pg)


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
    assert not pg.is_visible(".mt-why")
    pic = pg.locator(".mt-pic").bounding_box()
    pg.click("[data-mt=why]")                                       # the reasons open under it
    assert pg.get_attribute("[data-mt=why]", "aria-expanded") == "true"
    why = pg.locator(".mt-why").bounding_box()
    kinds = pg.locator(".mt-kinds").bounding_box()                   # (the list of kinds is open beside it)
    assert pic["height"] >= 270 and pic["width"] + kinds["width"] > .9 * pane["width"] - 40 and why["height"] > 45 and why["y"] < 860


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
    return {"move": (b["x"] + o0 + 30, top), "end": (b["x"] + o1, top), "slide": (b["x"] + o1 + 40, low), "swap": (b["x"] + (o0 + o1) / 2, low), "start": (b["x"] + o0, top)}[z]


def pull(pg, z, bars, drop=True):
    still(pg)
    x, y = spot(pg, z)
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + bars * pg.bar, y, steps=6)
    if drop:
        pg.mouse.up()


def closer(pg):
    pg.hover(".mt-pic")
    pg.click("[data-mt=closer]")


def kind(pg, name):
    """another kind of transition, from the list its button opens: it stays open for the next one"""
    if pg.is_hidden(".mt-kinds"):
        pg.click("[data-mt=kind]")
    pg.click(f".mt-kinds button:has(b:text-matches('^{name}'))")


def fix(pg, what):
    pg.click("[data-mt=fix]")
    pg.click(f".sh-menu button:has-text('{what}')")


def beat(pg, side):
    """beat 1 of a song of the join: behind its tempo and key"""
    pg.click(f".mt-{side} .mt-facts")
    pg.click(".sh-menu button:has-text('Beat 1')")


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
    assert not pg.is_visible(".mt-gh") and "changed by you" in pg.inner_text('.mt-join[data-join="1>2"]') and "changed by you" not in pg.inner_text('.mt-join[data-join="2>3"]')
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
    settled(pg)
    assert "changed by you" not in pg.inner_text('.mt-join[data-join="1>2"]')


def test_its_length_the_new_song_and_the_bass_are_dragged_too(make):
    pg = shaping(make)
    pull(pg, "end", 8)
    assert shaped(pg) == [dict(a=1, b=2, out=96, into=16, bars=24, swap=8)]   # its start stays where it is, and the bass
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===24")
    assert pg.inner_text(".mt-hmove") == "24 bars"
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
    pull(pg, "move", 20 / pg.bar)                                   # moved less than half the way to the next place: nothing
    assert shaped(pg) == [] and not pg.evaluate("SHELL.mixtape.picture.held")
    pg.keyboard.press(" ")
    pull(pg, "move", 8, drop=False)
    pg.keyboard.press("Escape")                                     # given up: as it was
    pg.mouse.up()
    pg.wait_for_function("SHELL.mixtape.picture.data.key.includes('-96-16-')")
    assert shaped(pg) == [] and silent(pg)
    closer(pg)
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
    stand = Stand()
    stand.hold = {"other"}                                             # (none of the other ways is there before it is asked for)
    pg = shaping(make, stand=stand)
    assert pg.inner_text(".mt-kind") == "Slow blend" and pg.is_visible(".mt-kinds")      # (the list is open from the start)
    names = pg.eval_on_selector_all(".mt-kinds button", "l=>l.map(b=>[b.firstChild.textContent,b.getAttribute('aria-checked')])")
    assert names[:4] == [["Slow blend", "true"], ["Crossfade", "false"], ["Filter sweep", "false"], ["EQ blend", "false"]] and len(names) == 14 and pg.inner_text(".mt-say") == "Suggested. Both are full there, so they can stay long"
    pg.hover(".mt-kinds button >> nth=2")
    assert pg.inner_text(".mt-say") == "Filter sweep: the first ends bright"
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.evaluate("SHELL.mixtape.hearing.a.currentTime=30;window.old=SHELL.mixtape.hearing.a")
    pg.stand.hold = {"preview", "other"}
    kind(pg, "Filter sweep")
    until(pg, lambda: held(pg.stand, "preview"))
    assert pg.evaluate("!old.paused&&SHELL.mixtape.hearing.a===old") and "Preparing the change" in pg.inner_text(".mt-ht")   # the old one sounds until the new one is there
    pg.stand.hold = set()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.a!==old")
    assert pg.evaluate("old.paused&&!SHELL.mixtape.hearing.a.paused&&(d=>d>-.5&&d<10)(SHELL.mixtape.hearing.a.currentTime-old.currentTime)")   # (it has gone on since)
    assert shaped(pg) == [dict(a=1, b=2, blend="filter")]
    assert pg.is_visible(".mt-kinds")                                  # it stays open, and in the same order whatever is chosen
    assert [n for n, _ in pg.eval_on_selector_all(".mt-kinds button", "l=>l.map(b=>[b.firstChild.textContent,b.getAttribute('aria-checked')])")] == [n for n, _ in names]
    kind(pg, "Echo out")
    assert shaped(pg) == [dict(a=1, b=2, blend="echo")] and pg.inner_text(".mt-kind") == "Echo out"
    settled(pg)
    fix(pg, "Start over")
    assert shaped(pg) == [] and pg.inner_text(".mt-kind") == "Slow blend"
    pg.click("[data-mt=undo]")
    assert shaped(pg)[0]["blend"] == "echo"


def test_a_join_of_the_songs_parts_has_a_row_for_each_and_every_line_can_be_dragged(make):
    stand = Stand()
    stand.taken = True
    pg = shaping(make, stand=stand)
    pg.click("[data-mt=why]")                                       # (what the colors mean is with the reasons)
    assert not pg.is_visible(".mt-row >> nth=0") and pg.is_visible(".mt-kb")
    pg.click("[data-mt=why]")
    assert pg.is_visible(".mt-kinds") and not pg.locator(".mt-kinds [aria-disabled]").count()
    kind(pg, "Stems")
    pg.click("[data-mt=kind]")                                         # (put away: the picture has its whole width)
    pg.wait_for_function("(d=>d&&d.view.lanes)(SHELL.mixtape.picture.data)")
    still(pg)
    pg.bar = pg.evaluate("(p=>(p.data.over[1]-p.data.over[0])/16*p.scale)(SHELL.mixtape.picture)")
    assert [t for t in pg.locator(".mt-row").all_inner_texts()] == ["Voice", "Music", "Bass", "Drums"] and pg.is_visible(".mt-row >> nth=3") and pg.is_hidden(".mt-kb")

    def hold(part, bars, drop=True):
        still(pg)
        b = pg.locator(f"[data-h={part}]").bounding_box()
        x, y = b["x"] + 5, b["y"] + 12
        assert pg.evaluate("([x,y])=>SHELL.mixtape.picture.zone(x,y)", [x, y]) == part
        pg.mouse.move(x, y)
        pg.mouse.down()
        pg.mouse.move(x + bars * pg.bar, y, steps=5)
        if drop:
            pg.mouse.up()
    want = dict(a=1, b=2, blend="stems", who="BBBA")                   # (the best way there is stays the one it is, once you shaped it)
    for part, by, to in (("drums", 2, 6), ("voice", -3, 9), ("music", 1, 9), ("swap", 2, 10)):
        hold(part, by)
        want[part] = to
        assert shaped(pg) == [want]
        pg.wait_for_function(f"SHELL.mixtape.plan.joins[0].{part}==={to}")
    hold("drums", 40, drop=False)
    assert pg.inner_text(".mt-gh") == "Drums at bar 16"               # no further than the join goes
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert shaped(pg) == [want]
    pg.focus("[data-h=voice]")
    pg.keyboard.press("ArrowRight")
    assert shaped(pg)[0]["voice"] == 10 and "Voice" not in pg.text_content(".mt-why")
    kind(pg, "Slow blend")                            # another style: these lines mean nothing in it
    assert shaped(pg) == []
    pg.wait_for_function("(d=>d&&!d.view.lanes)(SHELL.mixtape.picture.data)")
    assert not pg.is_visible(".mt-row >> nth=0") and pg.locator("[data-h=voice]").get_attribute("hidden") is not None


def test_the_sound_of_an_older_shape_that_comes_late_does_not_bring_its_picture_back(make):
    stand = Stand()
    stand.taken = True
    pg = shaping(make, stand=stand)
    stand.hold.add("preview")
    kind(pg, "Stems")
    pg.wait_for_function("(d=>d&&d.view.lanes)(SHELL.mixtape.picture.data)")
    for _ in range(100):
        if stand.held:
            break
        pg.wait_for_timeout(50)
    assert stand.held                                                 # (its sound is being made)
    stand.hold.add("plan")
    kind(pg, "Slow blend")
    pg.wait_for_function("(d=>d&&!d.view.lanes)(SHELL.mixtape.picture.data)")
    stand.hold.add("view")
    stand.release()
    pg.wait_for_timeout(500)
    assert not pg.evaluate("SHELL.mixtape.picture.data.view.lanes") and not pg.is_visible(".mt-row >> nth=0")


def cells(pg):
    """Whose voice, music, bass and drums the buttons say are heard, and which of the ways that is."""
    return "".join(x.strip()[-1] for x in pg.locator(".mt-cells button").all_inner_texts()), pg.inner_text(".mt-rank")


def parted(make, *more):
    stand = Stand()
    stand.taken = True
    for at, who in more:
        stand.ways.insert(at, who)
    pg = shaping(make, stand=stand)
    kind(pg, "Stems")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.hover(".mt-rank")                                               # (off the list, which says what each kind does)
    return pg


def test_the_ways_to_share_out_the_parts_are_stepped_through_or_swapped_one_at_a_time(make):
    pg = parted(make, (3, "B-BA"))                                     # (their chords clash: there is a way without any music)
    a, b = NAMES[0][1], NAMES[1][1]
    assert cells(pg) == ("BBBA", "Best fit of 15") and pg.is_hidden(".mt-take b") and shaped(pg) == [dict(a=1, b=2, blend="stems")]
    assert pg.inner_text(".mt-say") == f"Voice, music and bass from {b}, drums from {a}"
    pg.click("[data-mt=taken]")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="BABA")]
    playing(pg, "1>2")                                                 # it starts at once, just before the middle: where the two are heard like that
    assert 0.3 < pg.evaluate("(h=>(h.a.currentTime-h.over[0])/(h.over[1]-h.over[0]))(SHELL.mixtape.hearing)") < 0.45
    pg.wait_for_function("SHELL.mixtape.settled")
    assert cells(pg) == ("BABA", "2nd of 15") and pg.locator(".mt-join .mt-rk").all_inner_texts() == ["2nd of 15"]
    pg.click("[data-mt=part] >> nth=1")                                # the music: from the other song, which is the best again: nothing is set
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=part] >> nth=1")                                # then from neither, then from the first
    assert shaped(pg)[0]["who"] == "B-BA"
    pg.wait_for_function("SHELL.mixtape.settled")
    assert cells(pg) == ("B–BA", "4th of 15")
    pg.wait_for_function("document.querySelector('.mt-say').textContent.endsWith('. No music in the middle')")   # (it plays: until the new sound is there, that is what is said)
    pg.click("[data-mt=part] >> nth=1")
    assert shaped(pg)[0]["who"] == "BABA"
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=takeb]")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")]               # (the best again: nothing is set)
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=takeb]")                                        # before the best comes the last
    assert shaped(pg)[0]["who"] == "ABAA"
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=part] >> nth=1", force=True)                    # all from one song is no way to go
    pg.wait_for_selector("#toast:has-text('from the other song')")
    assert shaped(pg)[0]["who"] == "ABAA"
    kind(pg, "Slow blend")
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.is_hidden(".mt-cells") and pg.is_hidden(".mt-rank") and pg.is_visible(".mt-take b") and shaped(pg) == []
    kind(pg, "Stems")                                                  # and it is found again as it was left
    assert shaped(pg)[0]["who"] == "ABAA" and not pg.errors


def test_one_part_at_a_time_is_the_other_choice(make):
    pg = parted(make)
    turn = lambda: [" ".join(x.split()) for x in pg.locator(".mt-cells button").all_inner_texts()]                    # noqa: E731
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")] and pg.inner_text(".mt-kinds [aria-checked=true] b") == "Stems"
    assert cells(pg) == ("BBBA", "Best fit of 14") and "One part" not in pg.inner_text(".mt-join .mt-line")           # (as it is without it)
    top = pg.locator(".mt-pic").bounding_box()["y"]
    pg.click("[data-mt=taken]")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=hear]")                                         # (stopped, or the picture goes along with it)
    assert silent(pg)
    kind(pg, "One part at a time")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="one")]
    pg.wait_for_function("SHELL.mixtape.settled")
    assert turn() == ["Drums 4", "Bass 8", "Music 11", "Voice 14"] and pg.inner_text("[data-mt=kind]").strip() == "One part at a time"
    assert pg.inner_text(".mt-kinds [aria-checked=true] b") == "One part at a time" and pg.locator(".mt-pic").bounding_box()["y"] <= top
    assert pg.is_hidden("[data-mt=taken]") and pg.is_hidden("[data-mt=takeb]") and pg.inner_text(".mt-rank") == "" and "One part at a time" in pg.inner_text(".mt-join .mt-line")
    pg.hover(".mt-pic")
    pg.wait_for_function("document.querySelector('.mt-say').textContent==='Drums first, then bass, music and voice, one part at a time'")
    # its lines are moved as ever, and the four say so; a longer one stays what it is
    for _ in range(5):
        still(pg)
        pg.wait_for_selector("[data-h=swap]")
        pg.focus("[data-h=swap]")
        pg.keyboard.press("ArrowRight")
    mine = [dict(a=1, b=2, blend="stems", who="one", swap=13)]
    assert shaped(pg) == mine
    pg.wait_for_function("SHELL.mixtape.settled")
    assert turn() == ["Drums 4", "Music 11", "Bass 13", "Voice 14"] and pg.inner_text(".mt-rank") == "Changed by you"
    # today's way is as it was left, and so is this one; each step is one to undo
    kind(pg, "Stems")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="BABA")]
    pg.wait_for_function("SHELL.mixtape.settled")
    assert cells(pg)[0] == "BABA" and pg.is_visible("[data-mt=taken]")
    kind(pg, "Chord loop")
    pg.wait_for_function("SHELL.mixtape.settled")
    chords = shaped(pg)
    kind(pg, "One part at a time")
    assert shaped(pg) == mine
    pg.wait_for_function("SHELL.mixtape.settled")
    for want in (chords, [dict(a=1, b=2, blend="stems", who="BABA")], mine):
        pg.keyboard.press("Meta+z")
        pg.wait_for_function("SHELL.mixtape.settled")
        assert shaped(pg) == want
    pull(pg, "end", 4)
    assert shaped(pg)[0]["who"] == "one" and shaped(pg)[0]["bars"] == 20 and not pg.errors


def test_one_part_at_a_time_says_why_it_cannot_be(make):
    stand = Stand()
    stand.taken, stand.no_one = True, "their chords rub for long here, so their music should not be heard at once"
    pg = shaping(make, stand=stand)
    kind(pg, "Stems")
    pg.wait_for_function("SHELL.mixtape.settled")
    row = pg.locator(".mt-kinds [data-b=one]")
    assert row.get_attribute("aria-disabled") == "true" and "chords rub for long" in row.get_attribute("data-say")
    row.click(force=True)
    pg.wait_for_timeout(300)
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")]
    # chosen where it could be, and the transition made too short for it
    stand.no_one = None
    pull(pg, "end", 4)
    pg.wait_for_function("SHELL.mixtape.settled")
    kind(pg, "One part at a time")
    pg.wait_for_function("SHELL.mixtape.settled")
    assert shaped(pg)[0]["who"] == "one"
    stand.no_one = "it takes 8 bars or more, and the two are together for 4"
    pull(pg, "end", 4)
    pg.wait_for_function("SHELL.mixtape.settled")
    assert shaped(pg)[0]["who"] == "one" and cells(pg)[0] == "BBBA" and pg.inner_text("[data-mt=kind]").strip() == "Stems"
    pg.hover(".mt-rank")
    pg.wait_for_function("document.querySelector('.mt-say').textContent.startsWith('One part at a time can’t be done here: it takes 8 bars or more')")
    kind(pg, "Stems")                                                  # chosen there: left at the best fit
    assert shaped(pg)[0].get("who") != "one" and not pg.errors


def test_a_way_that_was_shaped_is_found_again_and_a_step_away_is_as_it_was_made(make):
    pg = parted(make)
    pg.focus("[data-h=voice]")
    pg.keyboard.press("ArrowRight")
    mine = shaped(pg)
    assert mine == [dict(a=1, b=2, blend="stems", who="BBBA", voice=13)]
    pg.wait_for_function("SHELL.mixtape.settled")
    assert cells(pg) == ("BBBA", "Changed by you")
    pg.click("[data-mt=taken]")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems", who="BABA")]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=takeb]")
    assert shaped(pg) == mine
    pg.wait_for_function("SHELL.mixtape.settled")
    pull(pg, "end", 4)                                                 # another length keeps the way it is
    assert shaped(pg)[0]["who"] == "BBBA" and shaped(pg)[0]["bars"] == 20 and not pg.errors


def test_one_that_plays_is_stepped_where_it_is_in_the_middle_and_from_there_anywhere_else(make):
    pg = parted(make)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    for x, lo, hi in ((0.5, 0.49, 0.6), (0.9, 0.3, 0.42), (0.05, 0.3, 0.42)):
        pg.evaluate("x=>{const h=SHELL.mixtape.hearing;window.old=h.a;h.a.currentTime=h.over[0]+x*(h.over[1]-h.over[0])}", x)
        pg.click("[data-mt=taken]")
        pg.wait_for_function("(h=>h&&h.a!==old&&h.s==='play'&&!h.next)(SHELL.mixtape.hearing)")
        assert lo < pg.evaluate("(h=>(h.a.currentTime-h.over[0])/(h.over[1]-h.over[0]))(SHELL.mixtape.hearing)") < hi, x
        pg.wait_for_function("SHELL.mixtape.settled")


def test_the_other_ways_are_ready_before_they_are_asked_for_and_swap_at_once(make):
    pg = shaping(make)
    stand = pg.stand
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    until(pg, lambda: len(stand.of("other")) == 2)
    assert [[j["blend"] for j in p["state"]["joins"]] for p in stand.of("other")] == [["filter"], ["xfade"]] and all((p["a"], p["b"]) == (1, 2) for p in stand.of("other"))
    until(pg, lambda: len([c for c in stand.calls if c[0].startswith("audio")]) >= 4)
    pg.wait_for_timeout(150)
    n = len(stand.calls)
    pg.evaluate("()=>{window.old=SHELL.mixtape.hearing.a}")
    kind(pg, "Filter sweep")
    pg.wait_for_function("SHELL.mixtape.hearing.a!==old&&!SHELL.mixtape.hearing.a.paused&&old.paused")
    assert not [c for c in stand.calls[n:] if c[0] == "preview" and c[1]["b"] == 2 or c[0].startswith("audio/1-2")]
    pg.evaluate("()=>{window.old=SHELL.mixtape.hearing.a}")
    kind(pg, "Slow blend")               # and back
    pg.wait_for_function("SHELL.mixtape.hearing.a!==old&&!SHELL.mixtape.hearing.a.paused")
    assert not [c for c in stand.calls[n:] if c[0] == "preview" and c[1]["b"] == 2 or c[0].startswith("audio/1-2")]


def test_what_is_wrong_is_said_and_put_right_and_can_be_undone(make):
    stand = Stand()
    stand.taken = True
    stand.mends = [dict(set=dict(blend="stems"), say="Made of the songs’ parts now"), dict(set=None, say="There is no more room")]
    pg = shaping(make, stand=stand)
    pg.click("[data-mt=fix]")
    said = pg.locator(".sh-menu button").all_inner_texts()
    assert [t.split("\n")[0] for t in said] == ["The chords clash", "It comes in too early", "It comes in too late", "A voice is cut off", "Too much at once",
                                                 f"{NAMES[0][1]} is in another key", f"{NAMES[1][1]} is in another key", "These two don’t suit each other"]
    pg.click(".sh-menu button:has-text('The chords clash')")
    pg.wait_for_function("document.querySelector('.mt-say').textContent==='Made of the songs’ parts now'")   # said where the reason was
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")] and [(f["a"], f["b"], f["what"]) for f in stand.of("fix")] == [(1, 2, "chords")]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=fix]")
    pg.click(".sh-menu button:has-text('too early')")
    pg.wait_for_selector("#toast:has-text('There is no more room')")
    assert len(shaped(pg)) == 1
    pg.click("[data-mt=undo]")
    assert shaped(pg) == [] and pg.inner_text(".mt-say").startswith("Suggested. ")


def test_a_wrong_key_is_corrected_for_the_song_and_taken_back(make):
    pg = shaping(make)
    stand, key = pg.stand, pg.locator(".mt-ca .mt-facts")
    assert key.inner_text() == "118 · Am"
    key.click()
    menu = pg.locator(".sh-menu")
    assert "The same notes, major" in menu.inner_text() and menu.locator(".mt-keys button").count() == 24 and menu.locator(".mt-keys .sh-on").inner_text() == "Am"
    menu.locator("button:has-text('Same home note')").click()          # (A major)
    pg.wait_for_function("document.querySelector('.mt-ca .mt-facts').textContent.endsWith(' A')")
    assert stand.of("key") == [dict(id=1, key="A")] and shaped(pg) == []
    pg.wait_for_function("SHELL.mixtape.settled")
    key.click()
    pg.locator(".mt-keys button", has_text=re.compile("^Ebm$")).click()
    pg.wait_for_function("document.querySelector('.mt-ca .mt-facts').textContent.endsWith(' Ebm')")
    pg.click("[data-mt=undo]")
    pg.wait_for_function("document.querySelector('.mt-ca .mt-facts').textContent.endsWith(' A')")
    pg.click("[data-mt=redo]")
    pg.wait_for_function("document.querySelector('.mt-ca .mt-facts').textContent.endsWith(' Ebm')")
    key.click()
    pg.click(".sh-menu button:has-text('As it was found')")
    pg.wait_for_function("document.querySelector('.mt-ca .mt-facts').textContent.endsWith(' Am')")
    assert stand.of("key")[-1] == dict(id=1, key=None)
    pg.click("[data-mt=fix]")
    pg.click(f".sh-menu button:has-text('{NAMES[1][1]} is in another key')")
    assert f"The key of {NAMES[1][1]}" in menu.inner_text()


def test_a_style_that_cannot_be_made_is_there_with_the_reason(make):
    pg = shaping(make)
    b = pg.locator(".mt-kinds button:has-text('Stems')")
    b.hover()
    assert b.get_attribute("aria-disabled") == "true" and pg.inner_text(".mt-say") == "Stems: both songs have to be prepared for it" and pg.locator(".mt-kinds button:has-text('EQ blend')").get_attribute("aria-disabled") is None
    b.click(force=True)                                                # (it says why, and nothing changes)
    assert "both songs have to be prepared for it" in pg.inner_text("#toast") and shaped(pg) == []
    pg.keyboard.press("Escape")
    assert pg.is_hidden(".mt-kinds") and pg.get_attribute("[data-mt=kind]", "aria-expanded") == "false"


def test_the_list_of_kinds_is_open_until_it_is_closed_there(make):
    pg = make(songs=[1, 2, 3, 10], size=(1440, 900))                    # (the last join has no beat to share)
    settled(pg)
    shown = lambda: pg.is_visible(".mt-kinds")  # noqa: E731
    pg.click('.mt-join[data-join="1>2"] .mt-line')
    assert shown() and pg.get_attribute("[data-mt=kind]", "aria-expanded") == "true"
    pg.click("[data-mt=vline]")                                        # over the Timeline only when it is asked for
    assert not shown()
    pg.click("[data-mt=kind]")
    assert shown()
    pg.click("[data-mt=vlist]")
    assert shown()
    pg.keyboard.press("Escape")                                        # closed here: it stays closed, elsewhere and the next time
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    assert not shown()
    pg.reload()
    pg.wait_for_function("window.SHELL&&SHELL.ready&&SHELL.mixtape")
    pg.click("#shtop [data-sh=mixtape]")
    settled(pg)
    assert not shown()
    pg.click("[data-mt=kind]")
    assert shown() and pg.evaluate("localStorage.getItem('dcMixKinds')") == "1"


def test_who_moves_and_how_fast(make):
    pg = shaping(make)
    pg.click(".mt-meet")
    assert pg.locator(".sh-menu .sh-on").all_inner_texts()[0].startswith("Both") and "8 bars" in pg.locator(".sh-menu .sh-on").all_inner_texts()[1]
    pg.click(".sh-menu button:has-text('Night Bus Home')")
    assert shaped(pg) == [dict(a=1, b=2, moves="b")]
    pg.click(".mt-meet")
    pg.click(".sh-menu button:has-text('At once')")
    assert shaped(pg) == [dict(a=1, b=2, moves="b", glide=0)]
    assert pg.locator("[data-mt=limits]").count() == 0                 # how far a song may be moved is asked under Weave


def test_a_choice_that_is_what_was_suggested_is_no_change(make):
    pg = shaping(make)
    kind(pg, "Filter sweep")
    assert "changed by you" in pg.inner_text('.mt-join[data-join="1>2"]')
    kind(pg, "Slow blend")
    assert shaped(pg) == [] and "changed by you" not in pg.inner_text('.mt-join[data-join="1>2"]')


def test_a_join_is_shaped_by_keyboard_too(make):
    pg = shaping(make)
    pg.focus('.mt-join[data-join="1>2"] .mt-line')
    pg.keyboard.press("ArrowRight")
    pg.keyboard.press("ArrowRight")
    assert shaped(pg) == [dict(a=1, b=2, out=104, into=24)]
    pg.keyboard.press("Alt+ArrowLeft")
    assert shaped(pg)[0]["out"] == 103
    pg.keyboard.press("Shift+ArrowRight")
    assert shaped(pg)[0]["bars"] == 20
    assert pg.evaluate("document.activeElement.closest('[data-join]').dataset.join") == "1>2"
    for z, key, want in (("slide", "ArrowLeft", dict(into=24)), ("swap", "ArrowRight", dict(swap=9)), ("end", "ArrowLeft", dict(bars=16))):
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
        kind(pg, "Crossfade")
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
    assert "Chords clash" in pg.evaluate("SHELL.mixtape.picture.said") and "clash from bar 7 to 11 of the join" in pg.text_content(".mt-why")
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    drawn(pg, "2>3")
    assert "Chords clash" not in pg.evaluate("SHELL.mixtape.picture.said") and "Clash" not in pg.text_content(".mt-why")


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
    fix(pg, "These two don’t suit each other")
    assert pg.evaluate("SHELL.mixtape.state.apart") == [[1, 5]] and order(pg) == [1, 5, 9, 2]   # nothing is moved by it
    assert "Suggest an order will keep them apart" in pg.inner_text("#toast")
    still(pg)
    assert "you keep these apart" in pg.inner_text('.mt-join[data-join="1>5"]') and "Easy" in pg.inner_text('.mt-join[data-join="1>5"]')
    pg.click('.mt-join[data-join="1>5"] .mt-play')                  # it still plays, and can still be shaped
    playing(pg, "1>5")
    kind(pg, "Filter sweep")
    assert len(shaped(pg)) == 1
    pg.click("[data-mt=undo]")
    pg.click("[data-mt=undo]")
    assert pg.evaluate("SHELL.mixtape.state.apart") == []           # one step
    pg.click("[data-mt=redo]")
    still(pg)
    fix(pg, "Let them meet")
    assert pg.evaluate("SHELL.mixtape.state.apart") == []
    fix(pg, "These two don’t suit each other")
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
    beat(pg, 'cb')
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
    beat(pg, 'cb')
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
    pg.evaluate("""()=>{const q=s=>document.querySelector(s),x=SHELL.mixtape;q('.mt-scroll').scrollTop=60;q('.mt-ca .mt-facts').focus();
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
    kind(pg, "Filter sweep")                          # (any change has the plan asked for, and the looks go on)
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
    assert pg.locator('.mt-song[data-id="11"] [data-setbeat="11"]').inner_text() == "Set the beat…"  # (test_songbeat_ui.py)
    pg.click("[data-mt=hear]")
    playing(pg, "1>2")
    pg.evaluate("window.join=SHELL.mixtape.hearing.a")
    beat(pg, 'ca')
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
    beat(pg, 'ca')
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
    pg = make(songs=[1, 2, 6], name="Late Drive", size=(1440, 900))      # (narrower, it is in the menu beside the name)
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
    assert pg.evaluate("[...document.querySelectorAll('#mixtape button')].map(b=>b.textContent.trim()).filter(t=>t&&!/^([A-Z]|\\d+ (bars|songs)|[\\d.]+ · )/.test(t))") == []


# ------------------------------------------------------------------------------------------------- woven, and all of it

def woven(make, *songs):
    stand = Stand()
    stand.taken = True
    pg = make(stand=stand, name="Late drive", songs=list(songs or (1, 2, 3, 4)))
    pg.set_default_timeout(15000)
    pg.click("[data-mt=weave]")
    pg.click("[data-mt=wgo]:has-text('Weave')")
    pg.wait_for_function("SHELL.mixtape.state.joins.length&&SHELL.mixtape.settled")
    return pg


def test_weave_is_one_step_and_says_what_it_could_not_do(make):
    pg = woven(make)
    assert [j["blend"] for j in shaped(pg)] == ["stems"] * 3 and pg.inner_text("#toast") == "Woven from start to end"
    assert pg.locator(".mt-rk").all_inner_texts() == ["Best fit"] * 3 and "changed by you" not in pg.inner_text(".mt-list")
    assert pg.eval_on_selector_all(".mt-join .mt-mini", "l=>l.map(e=>[...e.children].map(i=>i.className.slice(-1)).join(''))") == ["BBBA"] * 3
    assert pg.inner_text(".mt-kind") == "Stems"                        # (the same kind as by hand, and no other)
    pg.click("[data-mt=kind]")
    assert not pg.locator(".mt-kinds button:text-matches('Weave|Vocal swap|Acapella')").count() and pg.inner_text(".mt-kinds .sh-on b") == "Stems"
    pg.click("[data-mt=kind]")
    pg.click("[data-mt=undo]")
    assert shaped(pg) == []
    pg = woven(make, 1, 2, 10)                                         # (92 bpm: the beats don't meet)
    t = pg.inner_text(".mt-note span")
    assert t == "1 of 2 joins woven. Not “Night Bus Home” into “Static Bloom”: their beats would have to meet for it."
    pg.click(".mt-note button:has-text('OK')")
    assert not pg.is_visible(".mt-note")
    assert pg.errors == []


def slid(pg, what, v):
    pg.fill(dict(bpm="#mtbpm", far="#mtfar")[what], str(v))


def listed(pg, n):
    pg.wait_for_function("n=>document.querySelectorAll('.mt-dlg .mt-pick').length===n", arg=n)


def tempo(pg):
    """What the two sliders say."""
    return pg.locator(".mt-dlg .mt-bpm output").all_inner_texts()


def test_weave_asks_for_a_tempo_and_how_far_from_it_the_songs_may_be(make):
    stand = Stand()
    stand.taken, stand.unread = True, {2, 5}
    pg = make(stand=stand)                                             # nothing in the list yet
    pg.click("[data-mt=weave]")
    listed(pg, 8)
    count = lambda: pg.inner_text(".mt-dlg .mt-an")  # noqa: E731
    assert pg.is_visible(".mt-dlg") and tempo(pg) == ["120", "7%"] and pg.is_disabled("[data-mt=wgo]")
    assert count() == "8 songs · 112–128 bpm · 2 more have no tempo yet"
    slid(pg, "far", 2)
    listed(pg, 3)
    assert sorted(float(x) for x in pg.locator(".mt-dlg .mt-pick .mt-c:last-child").all_inner_texts()) == [118, 120, 122]
    pg.focus("#mtfar")                                                 # a slider like any other: the arrows move it half a percent
    pg.keyboard.press("ArrowRight")
    assert tempo(pg) == ["120", "2.5%"]
    slid(pg, "bpm", 125)
    slid(pg, "far", 3)
    listed(pg, 6)
    assert tempo(pg) == ["125", "3%"]
    pg.fill("#mtwq", "paper harbor")                                   # the words and the range together
    listed(pg, 1)
    slid(pg, "bpm", 170)
    pg.wait_for_selector(".mt-dlg .mt-none")
    assert pg.inner_text(".mt-dlg .mt-none") == "No song that matches has a tempo in that range."
    slid(pg, "bpm", 125)
    pg.fill("#mtwq", "")
    listed(pg, 6)
    pg.click("[data-mt=wall]")                                         # Tick all 6
    assert count() == "6 songs ticked" and pg.inner_text("[data-mt=wgo]") == "Weave 6 songs" and not pg.is_visible("[data-mt=wall]")
    slid(pg, "bpm", 122)
    slid(pg, "far", 2.5)
    listed(pg, 4)
    assert count() == "3 songs ticked · 3 outside 119–125 bpm" and pg.inner_text("[data-mt=wgo]") == "Weave 3 songs"
    pg.click("[data-mt=anybpm]")                                       # any tempo: every song, the ones not read yet too
    listed(pg, 12)
    assert tempo(pg) == ["Any", "2.5%"] and not pg.is_visible("[data-mt=anybpm]") and count() == "6 songs ticked"
    slid(pg, "bpm", 123)
    slid(pg, "bpm", 122)
    listed(pg, 4)
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("SHELL.mixtape.state.joins.length===2&&SHELL.mixtape.settled")
    assert not pg.is_visible(".mt-dlg") and sorted(order(pg)) == [6, 9, 12]
    got = order(pg)
    assert pg.inner_text("#toast") == "Woven from start to end"
    pg.click("[data-mt=undo]")                                         # picked, put in order and woven: one step
    assert order(pg) == [] and pg.is_disabled("[data-mt=undo]")
    pg.click("[data-mt=redo]")
    assert order(pg) == got and len(shaped(pg)) == 2 and pg.errors == []


def test_how_far_a_song_may_be_moved_is_what_the_weave_uses(make):
    stand = Stand()
    stand.taken = True
    pg = make(stand=stand, songs=[1, 2, 3])                            # 118, 123 and 128 bpm
    lim = lambda: pg.evaluate("[SHELL.mixtape.state.limits.tempo,SHELL.mixtape.state.limits.key]")  # noqa: E731
    go = lambda: (pg.click("[data-mt=wgo]"), pg.wait_for_function("!document.querySelector('.mt-dlg').open&&SHELL.mixtape.state.joins.length===2&&SHELL.mixtape.settled"))  # noqa: E731
    pg.click("[data-mt=weave]")
    listed(pg, 10)
    assert tempo(pg) == ["123", "7%"] and lim() == [4, 1]              # around the songs in the list, and more than a join by itself may move one
    go()
    assert lim() == [7, 1] and stand.of("weave")[0]["state"]["limits"]["tempo"] == 7
    pg.click("[data-mt=undo]")
    assert lim() == [4, 1] and shaped(pg) == []                        # one step, with the joins
    pg.click("[data-mt=weave]")
    assert pg.get_attribute("#mtfar", "max") == "15"
    slid(pg, "far", 15)
    assert tempo(pg) == ["123", "15%"]
    slid(pg, "far", 5)
    pg.click(".mt-dlg .sh-num")                                        # the key, in semitones
    pg.wait_for_selector(".mt-dlg .sh-type")
    pg.keyboard.type("2")
    pg.keyboard.press("Enter")
    assert lim() == [4, 1]                                             # nothing is moved until it is woven
    go()
    assert lim() == [5, 2]
    pg.click("[data-mt=weave]")
    assert tempo(pg) == ["123", "5%"] and "2" in pg.inner_text(".mt-dlg .sh-num")   # woven: as they were chosen for it
    pg.keyboard.press("Escape")
    assert lim() == [5, 2] and pg.errors == []


def test_songs_too_far_apart_for_one_range_all_stay_ticked(make):
    pg = make(songs=[1, 2, 10])                                        # (92 bpm: no tempo has all three within 7%)
    pg.click("[data-mt=weave]")
    listed(pg, 12)
    assert tempo(pg) == ["Any", "7%"] and pg.inner_text(".mt-dlg .mt-an") == "3 songs ticked"
    pg.keyboard.press("Escape")


def test_what_is_ticked_is_what_the_list_becomes(make):
    stand = Stand()
    stand.taken = True
    pg = make(stand=stand, songs=[4, 3, 2, 10], aside=[11])
    pg.click("[data-mt=weave]")
    listed(pg, 12)
    assert pg.inner_text(".mt-dlg .mt-an") == "4 songs ticked" and pg.locator(".mt-dlg .mt-sel").count() == 4
    slid(pg, "bpm", 123)
    listed(pg, 10)
    assert pg.inner_text(".mt-dlg .mt-an") == "3 songs ticked · 1 outside 115–132 bpm"
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("SHELL.mixtape.state.joins.length===2&&SHELL.mixtape.settled")
    assert order(pg) == [4, 3, 2] and aside(pg) == [11] and not stand.of("suggest")   # the order was his: it stays
    pg.click("[data-mt=weave]")                                        # the range is as he left it; one more song
    listed(pg, 10)
    pg.click('.mt-dlg .mt-pick:has-text("Undertow")')
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("SHELL.mixtape.state.joins.length===3&&SHELL.mixtape.settled")
    assert order(pg) == [2, 12, 4, 3] and aside(pg) == [11] and stand.of("suggest")[0]["state"]["aside"] == []   # (one left out stays out)
    pg.click("[data-mt=weave]")
    pg.click("[data-mt=wnone]")
    assert pg.is_disabled("[data-mt=wgo]")
    pg.keyboard.press("Escape")
    assert not pg.is_visible(".mt-dlg") and order(pg) == [2, 12, 4, 3]     # closed: nothing happens


def test_songs_picked_to_weave_are_read_first(make):
    stand = Stand()
    stand.taken, stand.unread = True, {2, 5}
    pg = make(stand=stand)
    pg.click("[data-mt=weave]")
    pg.click("[data-mt=anybpm]")
    listed(pg, 12)
    for t in ("Night Bus Home", "Salt", "Tin Roof"):
        pg.click(f'.mt-dlg .mt-pick:has-text("{t}")')
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("document.querySelector('.mt-stat').textContent==='Reading 2 songs, then weaving'")
    assert sorted(order(pg)) == [1, 2, 5] and not stand.of("weave")
    stand.read(2)
    pg.wait_for_function("document.querySelector('.mt-stat').textContent==='Reading 1 song, then weaving'")
    assert not stand.of("weave")
    stand.read(5)
    pg.wait_for_function("SHELL.mixtape.state.joins.length===2&&SHELL.mixtape.settled")
    assert order(pg) == [1, 5, 2]
    pg.click("[data-mt=undo]")
    assert order(pg) == []
    stand.unread = {3, 4}                                              # taken out while they are read: nothing is woven after all
    n = len(stand.of("weave"))
    pg.click("[data-mt=weave]")
    for t in ("Low Tide", "Copper Wire"):
        pg.click(f'.mt-dlg .mt-pick:has-text("{t}")')
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("document.querySelector('.mt-stat').textContent.includes('then weaving')")
    pg.click("[data-mt=wipe]")
    stand.read(3)
    stand.read(4)
    pg.wait_for_timeout(1500)
    assert order(pg) == [] and len(stand.of("weave")) == n


def test_the_first_songs_are_woven_and_heard_while_the_rest_is_read(make):
    stand = Stand()
    stand.taken, stand.unread, stand.PIECE = True, {5, 7}, 20.0
    pg = make(stand=stand)
    pg.click("[data-mt=weave]")
    pg.click("[data-mt=anybpm]")
    listed(pg, 12)
    for t in ("Tin Roof", "Night Bus Home", "Undertow", "Salt", "Halfway There"):
        pg.click(f'.mt-dlg .mt-pick:has-text("{t}")')
    pg.click("[data-mt=wgo]")
    pg.wait_for_function("SHELL.mixtape.state.joins.length===2&&SHELL.mixtape.settled")
    assert order(pg)[:3] == [1, 2, 12] and sorted(order(pg)[3:]) == [5, 7] and "first 3 songs are woven" in pg.inner_text("#toast")
    assert pg.inner_text(".mt-stat") == "Reading 2 more"
    heard = "SHELL.mixtape.hearing?.k==='*'&&SHELL.mixtape.hearing.s==='play'"
    pg.click("[data-mt=all]")                                          # what is there is played
    pg.wait_for_function(heard)
    assert stand.of("whole")[-1].get("songs", 3) == 3
    stand.read(5)                                                      # the next goes after them, and the sound goes on
    pg.wait_for_function("SHELL.mixtape.state.joins.length===3&&SHELL.mixtape.settled")
    assert order(pg) == [1, 2, 12, 5, 7] and stand.of("suggest")[-1]["keep"] == 3 == stand.of("weave")[-1]["keep"]
    pg.wait_for_function(heard + "&&SHELL.mixtape.hearing.a.plan.songs===4")
    stand.read(7)
    pg.wait_for_function("SHELL.mixtape.state.joins.length===4&&SHELL.mixtape.settled")
    assert order(pg) == [1, 2, 12, 5, 7] and stand.of("weave")[-1]["keep"] == 4 and pg.inner_text(".mt-stat") == ""
    pg.click("[data-mt=undo]")                                         # all of it was one step
    assert order(pg) == []


def test_the_keys_of_the_page_rest_while_it_is_asked(make):
    pg = make(songs=[1, 2, 3])
    pg.click("[data-mt=weave]")
    listed(pg, 10)
    at = pg.evaluate("SHELL.mixtape.current")
    pg.click("#mtwt")
    for k in (" ", "ArrowDown", "ArrowRight"):
        pg.keyboard.press(k)
    assert pg.evaluate("[SHELL.mixtape.current,SHELL.mixtape.hearing,SHELL.mixtape.state.joins.length]") == [at, None, 0]
    pg.click(".mt-bpm .sh-num >> nth=0")
    pg.wait_for_selector(".mt-bpm .sh-type")
    pg.keyboard.press("Escape")                                        # out of the number, not of the dialog
    assert pg.is_visible(".mt-dlg")
    pg.keyboard.press("Escape")
    assert not pg.is_visible(".mt-dlg") and pg.is_visible("#mixtape")
    pg.click("[data-mt=weave]")
    pg.mouse.click(5, 400)                                             # beside it
    assert not pg.is_visible(".mt-dlg") and order(pg) == [1, 2, 3]


def test_a_woven_one_has_the_same_strip_as_any_other(make):
    pg = make(songs=[1, 2, 3, 4])
    look = "[...new Set(document.querySelector('.mt-tape canvas').getContext('2d').getImageData(0,0,4000,400).data.reduce((l,v,i,d)=>(i%4||!d[i+3]||l.push([d[i]>>5,d[i+1]>>5,d[i+2]>>5].join()),l),[]))]"
    settled(pg)
    high, colors = pg.locator(".mt-tape").bounding_box()["height"], set(pg.evaluate(look))
    pg = woven(make)
    settled(pg)
    assert pg.locator(".mt-tape").bounding_box()["height"] == high
    assert len(set(pg.evaluate(look)) - colors) <= 3, set(pg.evaluate(look)) - colors          # (the edges of other words and lines)
    pg = woven(make, 1, 2)                                             # (two songs are all there in the picture below)
    assert not pg.is_visible(".mt-tape")
    assert pg.errors == []


def test_all_of_it_plays_through_with_no_seam_and_follows_a_change(make):
    pg = woven(make)
    tap(pg)
    pg.click("[data-mt=all]")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    assert pg.inner_text("[data-mt=all] b") == "Stop" and pg.is_visible(".mt-tape .mt-now")
    # (the clock steps a block at a time, and may between the two readings: those are not a pair)
    pg.evaluate("window.LOG=[];window.T=setInterval(()=>{const h=SHELL.mixtape.hearing,t=AC.currentTime;if(!h||!h.a)return;const at=h.a.currentTime;if(AC.currentTime===t)LOG.push([t,at,h.s])},15)")
    pg.wait_for_function("SHELL.mixtape.hearing.a.currentTime>8.6", timeout=30000)
    assert pg.evaluate("SHELL.mixtape.current") == "3>4"                # the join that sounds is the one shown
    log, heard = pg.evaluate("LOG"), pg.evaluate("HEARD")
    assert {x[2] for x in log} == {"play"} and max(abs((b[1] - a[1]) - (b[0] - a[0])) for a, b in zip(log, log[1:])) < .02
    loud = [v for t, v in heard if log[0][0] + .2 < t < log[-1][0] - .1]
    assert len(loud) > 100 and min(loud) > .75 * float(np.median(loud)) and max(loud) < 1.35 * float(np.median(loud)), (min(loud), max(loud))
    # a change of a join that is still to come: the sound goes on where it is, in the new one
    pg.evaluate("SHELL.mixtape.hearing.a.currentTime=1")
    pg.wait_for_function("SHELL.mixtape.hearing.s==='play'")
    pg.evaluate("window.OLD=SHELL.mixtape.hearing.a")
    pg.click('[data-join="3>4"] .mt-line')
    assert pg.evaluate("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.k") == "*"          # (looking at a join leaves it playing)
    pg.keyboard.press("Shift+ArrowLeft")
    pg.wait_for_function("SHELL.mixtape.hearing.a!==OLD&&SHELL.mixtape.hearing.s==='play'")
    assert 1 < pg.evaluate("SHELL.mixtape.hearing.a.currentTime") < 5
    b = pg.locator(".mt-tape").bounding_box()                            # a click in the strip goes there
    pg.mouse.click(b["x"] + .7 * b["width"], b["y"] + 40)
    pg.wait_for_function("SHELL.mixtape.hearing.s==='play'&&SHELL.mixtape.hearing.a.currentTime>6")
    pg.keyboard.press(" ")
    assert pg.evaluate("SHELL.mixtape.hearing") is None and pg.inner_text("[data-mt=all] b") == "Play all" and not pg.is_visible(".mt-tape .mt-now")
    pg.mouse.click(b["x"] + .95 * b["width"], b["y"] + 40)          # and starts it there when nothing plays; it ends by itself
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.a&&SHELL.mixtape.hearing.a.currentTime>10")
    pg.wait_for_function("!SHELL.mixtape.hearing", timeout=15000)
    assert pg.errors == []


def test_sound_that_is_late_is_waited_for_and_one_that_fails_says_so(make):
    pg = woven(make)
    pg.evaluate("window.SEEN=[]")
    pg.click("[data-mt=all]")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    pg.stand.hold |= {"whole", "stretch"}
    pg.evaluate("SHELL.mixtape.hearing.a.currentTime=9")
    pg.wait_for_function("SHELL.mixtape.hearing.s==='wait'")
    assert pg.inner_text("[data-mt=all] b") == "Preparing"
    pg.stand.hold.clear()
    while pg.stand.held:
        pg.stand.release()
    pg.wait_for_function("SHELL.mixtape.hearing.s==='play'&&SHELL.mixtape.hearing.a.currentTime>9.1")
    pg.click("[data-mt=all]")
    pg.stand.fail["whole"] = pg.stand.fail["stretch"] = "“Salt” can't be played: its file can't be found"
    pg.click('.mt-join[data-join="1>2"] .mt-line')
    pg.keyboard.press("Shift+ArrowLeft")                               # (another Mixtape: nothing of the one before is kept)
    pg.click("[data-mt=all]")
    pg.wait_for_selector(".mt-note.mt-bad")
    assert "its file can't be found" in pg.inner_text(".mt-note") and pg.evaluate("SHELL.mixtape.hearing") is None
    assert pg.errors == []


def test_saving_as_audio_shows_how_far_it_is(make):
    pg = woven(make)
    pg.click("[data-mt=send]")
    pg.wait_for_selector("[data-mt=send]:has-text('Exporting 1 of 3')")
    pg.stand.out["done"] = 2
    pg.wait_for_selector("[data-mt=send]:has-text('Exporting 3 of 3')")
    pg.stand.out.update(done=3, path="/x/Late drive.wav", name="Late drive.wav")
    pg.wait_for_selector("[data-mt=send]:has-text('Export audio')")
    assert pg.inner_text("#toast") == "Saved as audio: Late drive.wav"
    pg.click("[data-mt=send]")
    pg.wait_for_selector("[data-mt=send]:has-text('Exporting')")
    pg.click("[data-mt=send]")
    pg.wait_for_selector("[data-mt=send]:has-text('Export audio')")
    assert "Stopped" in pg.inner_text("#toast")
    pg.click("[data-mt=send]")
    pg.wait_for_selector("[data-mt=send]:has-text('Exporting')")
    pg.stand.out["fault"] = "the disk is full"
    pg.wait_for_selector(".mt-note.mt-bad")
    assert "Not saved as audio: the disk is full." in pg.inner_text(".mt-note")
    assert "Export audio" in pg.inner_text("[data-mt=send]")
    assert pg.errors == []


PLAIN = [dict(a=1, b=2, blend="stems", why="it is stretched by 5%, and Live's stretch sounds different"), dict(a=2, b=3, blend="loop", why="it is stretched by 6%, and Live's stretch sounds different")]


def test_a_live_set_says_what_comes_before_it_is_written(make):
    pg = make(songs=[1, 2, 3, 4], name="Late drive", size=(1440, 900))
    settled(pg)
    stand, said = pg.stand, lambda: pg.inner_text(".mt-lvsay")
    assert pg.inner_text("[data-mt=als]") == "Ableton…" and pg.is_visible("[data-mt=send]")
    stand.plain = PLAIN
    pg.click("[data-mt=all]")
    playing(pg, "*")
    pg.click("[data-mt=als]")
    pg.wait_for_selector("[data-lv=go]:enabled")
    assert "2 joins sound a little different in Live" in said() and "Tin Roof into Night Bus Home (Stems): it is stretched by 5%" in said()
    assert "muted track As heard" in said() and "About 850 MB, in /Music/Samples/Mixtapes" in said()
    assert [b.get("look") for b in stand.of("set") if b] == [True]     # nothing is written yet
    pg.keyboard.press("Space")                                         # (the button that is on)
    pg.wait_for_selector("[data-mt=als]:has-text('Writing 1 of 9: stop')")
    assert not pg.is_visible(".mt-ldlg") and stand.of("set")[2]["state"]["songs"] == [1, 2, 3, 4]
    playing(pg, "*")                                                   # what plays goes on, and the page can be used
    pg.click('.mt-join[data-join="2>3"] .mt-line')
    stand.als["done"] = 6
    pg.wait_for_selector("[data-mt=als]:has-text('Writing 7 of 9: stop')")
    stand.als.update(done=9, made=dict(dest="/Music/Samples/Mixtapes/Late drive 2", als="Late drive.als", songs=4, mb=1240.0, turned_down=-1.84, plain=PLAIN))
    pg.wait_for_selector("[data-mt=als]:has-text('Ableton…')")
    note = pg.inner_text(".mt-note")
    assert "“Late drive 2” is written, 1.2 GB, and Finder shows it." in note and "turned down by 1.8 dB" in note and "the tempo stays where it is" in note
    n = len(stand.of("set"))
    pg.wait_for_timeout(1300)
    assert len(stand.of("set")) == n                                  # nothing more is asked
    pg.click(".mt-note button")
    assert not pg.is_visible(".mt-note")


def test_a_live_set_that_is_stopped_refused_or_fails_is_told_in_plain_words(make):
    pg = make(songs=[1, 2, 3, 4], size=(1440, 900))
    settled(pg)
    stand, said = pg.stand, lambda: pg.inner_text(".mt-lvsay")
    pg.click("[data-mt=als]")
    pg.wait_for_selector("[data-lv=go]:enabled")
    assert "different in Live" not in said() and "As heard" not in said()    # none: nothing said of them
    pg.keyboard.press("Escape")
    assert not pg.is_visible(".mt-ldlg") and len(stand.of("set")) == 2 and pg.is_visible(".mt-pane")
    stand.plain = [dict(PLAIN[0], a=1 + k % 3, b=2 + k % 3) for k in range(9)]
    pg.click("[data-mt=als]")
    pg.wait_for_selector("[data-lv=go]:enabled")
    assert pg.locator(".mt-lvsay li").count() == 5 and "and 4 more" in said()
    pg.click("[data-lv=go]")
    pg.wait_for_selector("[data-mt=als]:has-text('Writing')")
    pg.click("[data-mt=als]")                                         # the same button stops it
    pg.wait_for_selector("[data-mt=als]:has-text('Ableton…')")
    assert pg.inner_text("#toast") == "Stopped. No Live set was made" and not pg.is_visible(".mt-note")
    pg.click("[data-mt=als]")
    pg.click("[data-lv=go]")
    pg.wait_for_selector("[data-mt=als]:has-text('Writing')")
    stand.als["fault"] = "the disk is full"
    pg.wait_for_selector(".mt-note.mt-bad")
    assert "The Live set could not be written: the disk is full." in pg.inner_text(".mt-note")
    stand.fail["set"] = "Ableton Live isn't installed: a set starts from its empty one"
    pg.click(".mt-note button:has-text('Try again')")
    pg.wait_for_function("document.querySelector('.mt-lvsay').textContent.includes('installed')")
    assert "Ableton Live isn't installed" in said() and not pg.is_visible("[data-lv=go]")
    pg.click(".mt-ldlg button:has-text('Cancel')")
    assert not pg.is_visible(".mt-ldlg")


def test_a_live_set_is_written_by_the_server_itself(taken, server, make, monkeypatch):  # noqa: F811
    """No stand-in: two made-up songs, prepared and read, and the set the page asked for is on the disk. (Finder isn't opened.)"""
    from digitalcrate import als, config as C
    from digitalcrate.mixtape import web as W
    try:
        als.devices_ok()
    except (FileNotFoundError, OSError):
        pytest.skip("Ableton Live isn't installed: a set starts from its empty one")
    shown, popen = [], W.subprocess.Popen
    monkeypatch.setattr(W.subprocess, "Popen", lambda a, *r, **k: shown.append(a) if a[0] == "open" else popen(a, *r, **k))

    def real(route):
        u, body = urlparse(route.request.url), route.request.post_data
        code, headers, data = server(route.request.method, u.path + (f"?{u.query}" if u.query else ""), json.loads(body) if body else None)
        route.fulfill(status=code, body=data, content_type=dict(headers).get("Content-Type") or dict(headers).get("Content-type") or "application/json")
    pg = make(songs=[1, 2], stand=real, size=(1440, 900), name="Late drive")
    settled(pg)
    pg.click("[data-mt=als]")
    pg.wait_for_selector("[data-lv=go]:enabled")
    assert str(C.MIXTAPES_DIR) in pg.inner_text(".mt-lvsay") and " MB, in " in pg.inner_text(".mt-lvsay") and not C.MIXTAPES_DIR.exists()
    for name in ("Late drive", "Late drive 2"):                        # the second goes beside the first, never over it
        if not pg.is_visible("[data-lv=go]"):
            pg.click("[data-mt=als]")
            pg.wait_for_selector("[data-lv=go]:enabled")
        pg.click("[data-lv=go]")
        pg.wait_for_function("n=>!document.querySelector('.mt-note').hidden&&document.querySelector('.mt-note').textContent.includes(`“${n}” is written`)", arg=name, timeout=60000)
        pg.click(".mt-note button")
        f, = (C.MIXTAPES_DIR / name).glob("*.als")
        assert f.stat().st_size > 1000 and shown[-1] == ["open", "-R", str(f)]


@pytest.mark.parametrize("width", [1280, 1440, 1700])
def test_the_head_keeps_its_one_line_with_all_its_buttons(make, width):
    pg = make(songs=[1, 2, 3, 4], name="Late drive", size=(width, 900))
    settled(pg)
    one = lambda: pg.evaluate("(h=>{const y=[...h.children].filter(e=>e.offsetWidth&&e.offsetHeight).map(e=>{const r=e.getBoundingClientRect();return r.top+r.height/2});return Math.max(...y)-Math.min(...y)})(document.querySelector('.mt-head'))")  # noqa: E731
    assert one() < 8
    pg.click("[data-mt=als]")
    pg.wait_for_selector("[data-lv=go]:enabled")
    pg.click("[data-lv=go]")
    pg.wait_for_selector("[data-mt=als]:has-text('Writing')")
    pg.click("[data-mt=all]")
    playing(pg, "*")
    pg.wait_for_timeout(200)
    assert one() < 8 and pg.is_visible("[data-mt=save]") and pg.is_visible("[data-mt=send]")
    pg.click("[data-mt=menu]")
    pg.locator(".sh-menu button", has_text="Copy as text").click()
    pg.wait_for_function("document.getElementById('toast').innerText==='Running order copied'")


def test_a_live_set_still_being_written_is_found_again_when_the_page_opens(make):
    stand = Stand()
    stand.als = dict(id="7", done=3, of=9, made=None, fault=None)
    pg = make(songs=[1, 2, 3], stand=stand, size=(1440, 900))
    pg.wait_for_selector("[data-mt=als]:has-text('Writing 4 of 9: stop')")
    stand.als["fault"] = "stopped"
    pg.wait_for_selector("[data-mt=als]:has-text('Ableton…')")
    pg = make(songs=[1, 2, 3], stand=stand, size=(1440, 900))           # ended before the page opened: no news
    settled(pg)
    pg.wait_for_timeout(300)
    assert "Stopped" not in pg.evaluate("(document.getElementById('toast')||{}).textContent||''") and not pg.is_visible(".mt-note")


def test_another_style_goes_on_from_the_same_place_even_where_its_join_is_elsewhere(make):
    """The same bar where the other view has it; else the same place of the join, on the same part of a bar, never past either end."""
    pg = make()
    got = pg.evaluate("""() => {
      const bars = (from, to, n) => { const l = []; for (let t = from; t <= to; t += 2) l.push([t, n++]); return l };
      // two seconds a bar: the old song from its bar A, the new one from 1, together from `on` to `off`
      const view = (A, on, off, end) => ({ a: { from: 0, to: off, bars: bars(0, off, A) }, b: { from: on, to: end, bars: bars(on, end, 1) } });
      const near = view(100, 20, 60, 80), later = view(104, 16, 56, 76), far = view(10, 10, 90, 110), cut = view(120, 14, 14.05, 24), go = SHELL.mixPics.across;
      return { same: go(near, later, 25), far: [5, 25, 41, 70].map(t => go(near, far, t)), cut: go(near, cut, 33), back: go(far, near, 3), none: go(near, near, 7) } }""")
    assert got["same"] == pytest.approx(17)                            # (bar 112 and a half, eight seconds sooner)
    before, early, late, after = got["far"]
    assert before == pytest.approx(1) and early == pytest.approx(21, abs=1.1) and 10 < early < late < 90
    assert all(x % 2 == pytest.approx(t % 2, abs=.01) for x, t in ((before, 5), (early, 25), (late, 41)))   # (the beat goes on)
    assert 0 <= after <= 109 and got["cut"] == pytest.approx(12, abs=1.1) and 0 <= got["back"] < 20 and got["none"] == 7


def test_the_ways_are_flipped_by_number_and_each_is_found_again_as_it_was_left(make):
    stand = Stand()
    stand.taken = True
    pg = shaping(make, stand=stand)
    kind(pg, "Stems")
    pg.wait_for_function("(d=>d&&d.view.lanes)(SHELL.mixtape.picture.data)")
    pg.click("[data-mt=part] >> nth=1")
    mine = shaped(pg)
    assert mine == [dict(a=1, b=2, blend="stems", who="BABA")]
    pg.keyboard.press("1")                                             # the suggested one: nothing is set
    assert shaped(pg) == []
    pg.keyboard.press("3")                                             # (the third of the list, whichever suit the two best)
    assert shaped(pg) == [dict(a=1, b=2, blend="filter")]
    kind(pg, "Stems")
    assert shaped(pg) == mine
    fix(pg, "Start over")
    kind(pg, "Stems")
    assert shaped(pg) == [dict(a=1, b=2, blend="stems")]               # what was given up does not come back


def test_either_end_makes_it_longer_and_the_other_stays_where_it_is(make):
    pg = shaping(make)
    pull(pg, "start", -9, drop=False)                                  # 9 bars: the nearest four are 8
    assert pg.inner_text(".mt-gh") == "24 bars" and shaped(pg) == []
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, out=88, into=16, bars=24, swap=16)]      # the new song's first bar stays, the end, and the bass where it was
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===24")
    assert pg.inner_text(".mt-hmove") == "24 bars"
    pg.keyboard.press("Meta+z")                                        # one step, and nothing is left of it
    assert shaped(pg) == []
    drawn(pg)
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===16&&SHELL.mixtape.picture.data.key.includes('-16-slow')")
    pull(pg, "start", -40, drop=False)                                 # it says what is in the way
    assert pg.inner_text(".mt-gh") == "32 bars: the transition before it is in the way"
    pg.keyboard.press("Escape")
    pg.mouse.up()
    pull(pg, "end", 40, drop=False)
    title = pg.evaluate("SHELL.mixtape.picture&&document.querySelector('.mt-ca b, .mt-ca').textContent")
    assert pg.inner_text(".mt-gh").startswith("24 bars: ") and pg.inner_text(".mt-gh").endswith(" ends here") and pg.inner_text(".mt-gh")[9:-10] in title
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert shaped(pg) == []


def test_both_ends_go_by_the_arrow_keys(make):
    pg = shaping(make)
    pg.focus("[data-h=start]")
    pg.keyboard.press("ArrowLeft")
    assert shaped(pg) == [dict(a=1, b=2, out=92, into=16, bars=20, swap=12)]
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===20")
    pg.focus("[data-h=start]")
    pg.keyboard.press("Alt+ArrowLeft")                                 # with Option by single bars
    assert shaped(pg)[0]["bars"] == 21 and shaped(pg)[0]["out"] == 91
    pg.wait_for_function("SHELL.mixtape.plan.joins[0].bars===21")
    pg.focus("[data-h=start]")
    pg.keyboard.press("ArrowRight")                                    # and back in step
    assert shaped(pg) == [] or (shaped(pg)[0]["bars"], shaped(pg)[0]["out"]) == (16, 96)
    for _ in range(3):
        pg.wait_for_function("SHELL.mixtape.settled")
        pg.focus("[data-h=end]")
        pg.keyboard.press("ArrowRight")
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.inner_text("#toast").endswith(" ends here") and pg.evaluate("SHELL.mixtape.plan.joins[0].bars") == 24


def test_an_end_drawn_out_of_the_picture_has_all_of_it_in_view(make):
    pg = shaping(make)
    left = "(p=>[(p.data.over[0]-p.left)*p.scale,p.left])(SHELL.mixtape.picture)"
    pg.evaluate("SHELL.mixtape.plan.joins[0].room.start=[4,96]")
    x = pg.evaluate(left)[0]
    n = int(x / pg.bar) + 6                                            # further than the picture goes
    pull(pg, "start", -n, drop=False)
    pg.wait_for_function(f"{left}[1]===0&&{left}[0]>0")
    b, g = pg.locator(".mt-pic").bounding_box(), pg.locator(".mt-gh").bounding_box()
    assert g["x"] >= b["x"] and int(pg.inner_text(".mt-gh").split()[0]) > 16 + n - 3 and shaped(pg) == []
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert shaped(pg) == [] and not pg.evaluate("SHELL.mixtape.picture.held") and not pg.is_visible(".mt-gh")


# ------------------------------------------------------------------------------------------------- its takes and its controls

def knob(pg, c, dx=0, dy=0, drop=True):
    b = pg.locator(f"[data-dk={c}]").bounding_box()
    x, y = b["x"] + b["width"] / 2, b["y"] + 16
    pg.mouse.move(x, y)
    pg.mouse.down()
    pg.mouse.move(x + dx, y + dy, steps=5)
    if drop:
        pg.mouse.up()


def shown(pg, c):
    return int(pg.get_attribute(f"[data-dk={c}]", "aria-valuenow"))


def test_every_kind_has_its_own_controls_and_they_are_always_there(make):
    stand = Stand()
    stand.taken = True
    pg = shaping(make, stand=stand)
    have = lambda: pg.eval_on_selector_all(".mt-deck [data-dk]", "l=>l.map(e=>e.dataset.dk+' '+e.innerText.trim())")  # noqa: E731
    assert pg.is_visible(".mt-deck") and have() == ["al Low", "x Crossfader", "bl Low"]
    for name, want in (("EQ blend", ["al Low", "am Mid", "ah High", "x Crossfader", "bl Low", "bm Mid", "bh High"]),
                       ("Filter sweep", ["al Low", "ahp High-pass", "alp Low-pass", "x Crossfader", "bl Low", "bhp High-pass", "blp Low-pass"]),
                       ("Stems", ["voice Voice", "music Music", "bass Bass", "drums Drums"]), ("Cut", [])):
        kind(pg, name)
        settled(pg)
        pg.wait_for_function("SHELL.mixtape.settled")
        assert have() == want
    assert pg.is_hidden(".mt-deck") and pg.is_hidden(".mt-take")          # (nothing in a cut to turn)
    kind(pg, "Slow blend")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=vline]")                                        # the same ones under the Timeline
    assert pg.is_visible(".mt-line2 .mt-deck") and have() == ["al Low", "x Crossfader", "bl Low"]
    pg.click("[data-mt=vlist]")
    assert pg.is_visible(".mt-pane .mt-deck")


def test_the_controls_move_along_as_the_join_plays(make):
    pg = shaping(make)
    assert [shown(pg, c) for c in ("al", "x", "bl")] == [50, 50, 50]       # at rest: halfway through it
    pg.keyboard.press("Space")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    o = pg.evaluate("SHELL.mixtape.hearing.over")
    for u in (.2, .8):
        pg.evaluate("t=>{const a=SHELL.mixtape.hearing.a;a.pause();a.currentTime=t}", o[0] + u * (o[1] - o[0]))
        pg.wait_for_function("u=>Math.abs(+document.querySelector('[data-dk=x]').getAttribute('aria-valuenow')-100*u)<3&&Math.abs(+document.querySelector('[data-dk=al]').getAttribute('aria-valuenow')-100*(1-u))<3", arg=u)


def dots(pg):
    """{control: lit (its automation is on), grey (it was moved by hand)}; the others have none."""
    return pg.eval_on_selector_all("[data-dk]", "l=>Object.fromEntries(l.map(e=>[e.dataset.dk,e.classList.contains('mt-auto')?'lit':e.classList.contains('mt-over')?'grey':'']).filter(x=>x[1]))")


def test_a_control_moved_by_hand_stays_until_its_automation_is_let_again(make):
    pg = shaping(make)
    n, again = len(pg.stand.of("view")), "[data-mt=reauto]"
    assert dots(pg) == dict(al="lit", x="lit", bl="lit") and pg.is_disabled(again)      # the transition moves all three
    knob(pg, "bl", dy=-26, drop=False)                                  # a fifth of the way up
    assert shown(pg, "bl") == 70 and shaped(pg) == [] and dots(pg)["bl"] == "grey" and pg.inner_text(".mt-say") == f"Low, {NAMES[1][1]}: held at 70%"
    until(pg, lambda: len(pg.stand.of("view")) > n)                     # (its picture follows the hand)
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, blend="slow", deck=dict(bl=dict(at=.7)))] and pg.is_enabled(again)
    pg.wait_for_function("SHELL.mixtape.settled")
    assert shown(pg, "bl") == 70 and dots(pg) == dict(al="lit", x="lit", bl="grey")
    knob(pg, "bl", dy=13)                                               # from where it stands
    assert shaped(pg)[0]["deck"] == dict(bl=dict(at=.6))
    pg.wait_for_function("SHELL.mixtape.settled")
    knob(pg, "x", dx=-40)
    assert shaped(pg)[0]["deck"]["bl"] == dict(at=.6) and .25 < shaped(pg)[0]["deck"]["x"]["at"] < .35
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.dblclick("[data-dk=x] span")
    assert shaped(pg)[0]["deck"] == dict(bl=dict(at=.6)) and dots(pg)["x"] == "lit"
    pg.wait_for_function("SHELL.mixtape.settled")
    knob(pg, "al", dy=13)
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click(again)                                                    # all of them at once, in one step
    assert shaped(pg) == [] and pg.is_disabled(again)
    pg.wait_for_function("SHELL.mixtape.settled")
    assert set(dots(pg).values()) == {"lit"}
    pg.keyboard.press("Meta+z")
    assert set(shaped(pg)[0]["deck"]) == {"al", "bl"}
    pg.keyboard.press("Meta+Shift+z")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.focus("[data-dk=bl]")
    pg.keyboard.press("ArrowUp")
    pg.keyboard.press("ArrowUp")
    assert shaped(pg)[0]["deck"]["bl"] == dict(at=.6) and CURRENT(pg) == "1>2"     # (the keys are the knob's, not the list's)
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.keyboard.press("Backspace")
    assert shaped(pg) == []
    pg.wait_for_function("SHELL.mixtape.settled")
    knob(pg, "bl", dy=-26, drop=False)
    pg.keyboard.press("Escape")
    pg.mouse.up()
    assert shaped(pg) == [] and pg.evaluate("SHELL.mixtape.settled!==undefined")


def CURRENT(pg):
    return pg.evaluate("SHELL.mixtape.current")


def test_what_was_recorded_waits_while_it_is_held_and_can_be_deleted(make):
    played = [[0, .1], [.5, .4], [1, .9]]
    pg = shaping(make, joins=[dict(a=1, b=2, blend="slow", deck=dict(x=played))])
    assert shown(pg, "x") == 40 and dots(pg)["x"] == "lit" and "mt-mine" in pg.get_attribute("[data-dk=x]", "class")
    w = pg.locator("[data-dk=x] i").bounding_box()["width"] - 22
    knob(pg, "x", dx=.2 * w)
    assert shaped(pg)[0]["deck"]["x"] == dict(at=pytest.approx(.6, abs=.01), auto=played) and dots(pg)["x"] == "grey"
    pg.wait_for_function("SHELL.mixtape.settled")
    item = lambda t: f".sh-menu button:has-text('{t}')"  # noqa: E731
    pg.click("[data-dk=x]", button="right")
    pg.click(item("Re-enable automation"))
    assert shaped(pg)[0]["deck"] == dict(x=played)
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-dk=x]", button="right")
    assert pg.is_disabled(item("Re-enable automation"))
    pg.click(item("Delete automation"))
    assert shaped(pg) == []                                            # the transition moves it again
    pg.wait_for_function("SHELL.mixtape.settled")
    assert dots(pg)["x"] == "lit" and "mt-mine" not in pg.get_attribute("[data-dk=x]", "class")
    pg.click("[data-dk=x]", button="right")
    assert pg.is_disabled(item("Delete automation"))


def test_there_is_always_another_take_and_each_is_found_as_it_was_left(make):
    stand = Stand()
    stand.taken = True
    pg = shaping(make, stand=stand)
    assert pg.inner_text(".mt-take b") == "Take 1" and pg.is_disabled("[data-mt=takeb]")
    pg.click("[data-mt=taken]")
    assert shaped(pg) == [dict(a=1, b=2, blend="slow", take=1)]
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.inner_text(".mt-take b") == "Take 2" and pg.inner_text(".mt-say") == "take 1 of it"
    knob(pg, "bl", dy=-26)
    mine = shaped(pg)
    assert mine == [dict(a=1, b=2, blend="slow", take=1, deck=dict(bl=dict(at=.7)))]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=taken]")                                        # a new one is as it was made
    assert shaped(pg) == [dict(a=1, b=2, blend="slow", take=2)]
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=takeb]")
    assert shaped(pg) == mine
    pg.wait_for_function("SHELL.mixtape.settled")
    pull(pg, "end", 4)                                                 # another length keeps the take
    assert shaped(pg)[0]["take"] == 1 and shaped(pg)[0]["bars"] == 20
    pg.wait_for_function("SHELL.mixtape.settled")
    kind(pg, "Stems")                                        # another kind starts with its first
    assert shaped(pg)[0]["blend"] == "stems" and not {"take", "deck"} & set(shaped(pg)[0])
    pg.wait_for_function("SHELL.mixtape.settled")
    kind(pg, "Slow blend")
    assert shaped(pg)[0]["deck"] == dict(bl=dict(at=.7)) and shaped(pg)[0]["take"] == 1


def test_the_next_take_is_made_ready_while_this_one_plays(make):
    stand = Stand()
    pg = shaping(make, stand=stand)
    pg.keyboard.press("Space")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")
    until(pg, lambda: any((r["state"]["joins"] or [{}])[0].get("take") == 1 for r in stand.of("other")))


def sounding(pg):
    pg.keyboard.press("Space")
    pg.wait_for_function("SHELL.mixtape.hearing&&SHELL.mixtape.hearing.s==='play'")


HEARD = "SHELL.mixtape.live.on===SHELL.mixtape.hearing.a&&SHELL.mixtape.hearing.a.volume===0"     # (the page mixes it; the file goes on without a sound)


def test_what_is_moved_while_it_plays_is_heard_at_once(make):
    stand = Stand()
    stand.secs = 30.0
    pg = shaping(make, stand=stand)
    sounding(pg)
    pg.evaluate("window.first=SHELL.mixtape.hearing.a")
    knob(pg, "bl", dy=-26, drop=False)
    pg.wait_for_function(HEARD)
    pg.mouse.up()
    assert shaped(pg) == [dict(a=1, b=2, blend="slow", deck=dict(bl=dict(at=pytest.approx(.2, abs=.02))))]      # (before the join it stands at nothing)
    pg.wait_for_function("SHELL.mixtape.settled")
    asked = lambda: sum(x is not None for x in stand.of("live"))  # noqa: E731
    n = asked()
    knob(pg, "x", dx=30)                                                # the next one: nothing starts again
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.evaluate("SHELL.mixtape.hearing.a===first&&!first.paused&&" + HEARD) and asked() == n
    t = pg.evaluate("[first.currentTime,SHELL.mixtape.live.at]")
    assert abs(t[0] - t[1]) < .25
    pg.evaluate("first.currentTime=20")                                # (somewhere else in it)
    pg.wait_for_function("SHELL.mixtape.live.at>19.9&&" + HEARD)
    assert shown(pg, "bl") == pytest.approx(20, abs=2) and dots(pg) == dict(al="lit", x="grey", bl="grey")      # held where they are, while the other one moves by itself
    pg.wait_for_function("+document.querySelector('[data-dk=al]').getAttribute('aria-valuenow')<30")
    pg.click("[data-mt=reauto]")
    pg.wait_for_function("+document.querySelector('[data-dk=bl]').getAttribute('aria-valuenow')>70")
    assert pg.evaluate("SHELL.mixtape.hearing.a===first&&" + HEARD) and set(dots(pg).values()) == {"lit"}
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.keyboard.press("Meta+z")                                        # undone, it is held again; and once more, let
    pg.wait_for_function("Math.abs(SHELL.mixtape.live.where('bl')-.2)<.03")
    pg.keyboard.press("Meta+Shift+z")
    pg.wait_for_function("SHELL.mixtape.live.where('bl')>.7")
    kind(pg, "EQ blend")                                                # another transition is its own file again
    pg.wait_for_function("SHELL.mixtape.hearing.a!==first&&SHELL.mixtape.hearing.a.volume===1&&!SHELL.mixtape.live.on")
    knob(pg, "am", dy=20, drop=False)
    pg.wait_for_function(HEARD)
    pg.mouse.up()
    pg.keyboard.press("Space")
    pg.wait_for_function("!SHELL.mixtape.hearing&&!SHELL.mixtape.live.on")


def test_a_change_elsewhere_never_makes_the_join_that_plays_silent(make):
    """The page mixes it, and another song is taken out: pointed at or moved again, it is heard all along."""
    stand = Stand()
    stand.secs = 30.0
    pg = make(songs=[1, 2, 3, 4], stand=stand, size=(1440, 900))
    settled(pg)
    pg.click('.mt-join[data-join="1>2"] .mt-line')
    sounding(pg)
    pg.evaluate("""()=>{window.first=SHELL.mixtape.hearing.a;window.MUTE=0;setInterval(()=>{const m=SHELL.mixtape,h=m.hearing;if(h&&h.s==='play'&&!h.a.paused&&h.a.volume===0&&m.live.at==null)MUTE++},10)}""")
    knob(pg, "bl", dy=-26, drop=False)
    pg.wait_for_function(HEARD)
    pg.mouse.up()
    pg.hover('.mt-song[data-id="4"]')
    pg.click('.mt-song[data-id="4"] [data-mt=remove]')
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.hover(".mt-deck")
    pg.wait_for_timeout(600)
    assert pg.evaluate("SHELL.mixtape.hearing.a===first&&!first.paused&&" + HEARD) and pg.evaluate("MUTE") == 0
    knob(pg, "x", dx=30, drop=False)                                    # and moved again
    pg.wait_for_timeout(300)
    assert pg.evaluate(HEARD) and pg.evaluate("Math.abs(SHELL.mixtape.live.where('x')-.5)>.02")
    pg.mouse.up()
    pg.wait_for_function("SHELL.mixtape.settled&&!SHELL.mixtape.hearing.next")
    pg.wait_for_timeout(300)
    assert pg.evaluate("MUTE") <= 3 and pg.evaluate("(h=>h.s==='play'&&!h.a.paused)(SHELL.mixtape.hearing)")
    pg.evaluate("SHELL.mixtape.live.shut()")                            # whatever ends the page's mix, the file is heard again
    assert pg.evaluate("SHELL.mixtape.hearing.a.volume") == 1


def test_the_page_s_mix_has_the_app_s_audio_buffer_and_closes_when_it_is_not_used(make):
    stand = Stand()
    stand.secs = 30.0
    pg = shaping(make, stand=stand)
    pg.evaluate("(()=>{const A=window.AudioContext;window.MADE=[];window.AudioContext=class extends A{constructor(o){super(o);MADE.push([o.latencyHint,this])}}})()")
    sounding(pg)
    knob(pg, "bl", dy=-26)
    pg.wait_for_function(HEARD)
    assert pg.evaluate("MADE.map(x=>x[0])") == ["playback"] and pg.evaluate("MADE[0][1].baseLatency>=AC.baseLatency") and not pg.evaluate("AUDIO_LOW")
    pg.keyboard.press("Space")
    pg.wait_for_function("MADE[0][1].state==='suspended'", timeout=9000)
    sounding(pg)                                                        # and again
    knob(pg, "bl", dy=-10)
    pg.wait_for_function(HEARD + "&&MADE[0][1].state==='running'&&SHELL.mixtape.live.at>.2")
    assert pg.evaluate("MADE.length") == 1


def test_a_server_that_cannot_mix_it_live_says_so_and_the_move_is_kept(make):
    stand = Stand()
    stand.secs = 30.0
    stand.fail["live"] = "a file can't be read"
    pg = shaping(make, stand=stand)
    sounding(pg)
    knob(pg, "bl", dy=-26)
    assert set(shaped(pg)[0]["deck"]) == {"bl"}
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.hearing.a.volume===1&&!SHELL.mixtape.live.on")


def recording(pg):
    pg.wait_for_function("SHELL.mixtape.recording")


def at(pg, u):
    """Goes to a share of the join while it records. (Forwards only: backwards ends it)"""
    pg.evaluate("u=>{const m=SHELL.mixtape,[s,e]=m.live.how.span;m.hearing.a.currentTime=s+u*(e-s)}", u)
    pg.wait_for_function("u=>{const m=SHELL.mixtape,[s,e]=m.live.how.span;return m.hearing.a.currentTime>=s+u*(e-s)&&m.live.at>=s+u*(e-s)}", arg=u)


def test_record_writes_what_is_done_along_it_in_one_step(make):
    stand = Stand()
    stand.secs = 60.0
    pg = shaping(make, stand=stand)
    assert pg.get_attribute("[data-mt=rec]", "aria-pressed") == "false"
    pg.click("[data-mt=rec]")
    recording(pg)
    s, e = pg.evaluate("SHELL.mixtape.live.how.span")
    assert s - 4.1 < pg.evaluate("SHELL.mixtape.hearing.a.currentTime") < s - 2       # it starts a little before it
    assert pg.get_attribute("[data-mt=rec]", "aria-pressed") == "true" and pg.is_disabled("[data-mt=reauto]") and pg.inner_text(".mt-say") == "Recording: move the controls"
    at(pg, .3)
    knob(pg, "bl", dy=-26, drop=False)
    pg.wait_for_function(HEARD)
    assert shaped(pg) == []                                            # (nothing is changed until it is over)
    pg.mouse.up()
    pg.wait_for_function("+document.querySelector('[data-dk=bl]').getAttribute('aria-valuenow')<45")        # let go: it goes on by itself
    at(pg, .6)
    assert 55 < shown(pg, "bl") < 70
    knob(pg, "al", dy=13)
    pg.keyboard.press("Escape")
    pg.wait_for_function("!SHELL.mixtape.recording")
    d = shaped(pg)[0]["deck"]
    assert set(d) == {"al", "bl"} and dots(pg) == dict(al="lit", x="lit", bl="lit")
    assert d["bl"][0][0] == pytest.approx(.3, abs=.05) and d["bl"][-1][0] < .5 and d["bl"][-1][1] == pytest.approx(.5, abs=.03)      # (from .3, where it stood, up by .2; the first point may already be a move further)
    assert d["al"][0][0] == pytest.approx(.6, abs=.05)
    assert all(0 <= u <= 1 and 0 <= v <= 1 for m in d.values() for u, v in m) and all(m == sorted(m, key=lambda p: p[0]) for m in d.values())
    pg.wait_for_function("SHELL.mixtape.settled&&SHELL.mixtape.hearing.s==='play'&&" + HEARD)         # it goes on, as it was played
    assert "mt-mine" in pg.get_attribute("[data-dk=bl]", "class") and "Recorded: Low of" in pg.inner_text("#toast")
    pg.keyboard.press("Meta+z")
    assert shaped(pg) == []


def test_a_second_time_over_it_changes_only_what_is_touched(make):
    stand = Stand()
    stand.secs = 60.0
    first = dict(bl=[[0, 0], [.5, .8], [1, 1]], x=[[0, 0], [1, 1]])
    pg = shaping(make, stand=stand, joins=[dict(a=1, b=2, blend="slow", deck=first)])
    pg.keyboard.press("r")
    recording(pg)
    at(pg, .4)
    knob(pg, "bl", dy=40)
    at(pg, .7)
    pg.keyboard.press("r")
    pg.wait_for_function("!SHELL.mixtape.recording")
    d = shaped(pg)[0]["deck"]
    assert d["x"] == first["x"] and d["bl"][0] == [0, 0] and d["bl"][-1] == [1, 1]
    low = min(v for u, v in d["bl"] if .4 <= u <= .55)
    assert low == pytest.approx(.64 - 40 / 130, abs=.07)               # down where it was played, and back to what it was


def test_recording_ends_with_the_join_and_nothing_moved_is_nothing_recorded(make):
    stand = Stand()
    stand.secs = 60.0
    pg = shaping(make, stand=stand)
    pg.click("[data-mt=rec]")
    recording(pg)
    at(pg, .5)
    knob(pg, "x", dx=30)
    at(pg, .99)
    pg.wait_for_function("!SHELL.mixtape.recording")
    assert .5 <= shaped(pg)[0]["deck"]["x"][-1][0] < .8 and pg.evaluate("SHELL.mixtape.hearing.s") == "play"
    pg.keyboard.press("Meta+z")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=rec]")
    recording(pg)
    pg.click("[data-mt=rec]")
    pg.wait_for_function("!SHELL.mixtape.recording")
    assert shaped(pg) == [] and "nothing is recorded" in pg.inner_text("#toast")
    pg.click("[data-mt=rec]")
    recording(pg)
    at(pg, .3)
    knob(pg, "x", dx=30)
    pg.keyboard.press("Space")                                         # stopped: what was played is kept
    pg.wait_for_function("!SHELL.mixtape.hearing")
    assert not pg.evaluate("SHELL.mixtape.recording") and "x" in shaped(pg)[0]["deck"]
    kind(pg, "Cut")
    pg.wait_for_function("SHELL.mixtape.settled")
    assert pg.is_hidden("[data-mt=rec]")


def test_a_controller_has_several_in_hand_at_once(make):
    stand = Stand()
    stand.secs = 60.0
    pg = shaping(make, stand=stand)
    pg.evaluate("SHELL.mixtape.midi('bl',.9)")
    assert shown(pg, "bl") == 90
    until(pg, lambda: shaped(pg) and shaped(pg)[0]["deck"] == dict(bl=dict(at=.9)))      # it says nothing more: let go
    pg.keyboard.press("Meta+z")
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.click("[data-mt=rec]")
    recording(pg)
    at(pg, .4)
    pg.evaluate("SHELL.mixtape.midi('bl',.9);SHELL.mixtape.midi('al',.1)")
    assert shown(pg, "bl") == 90 and shown(pg, "al") == 10
    at(pg, .6)
    pg.keyboard.press("Escape")
    d = shaped(pg)[0]["deck"]
    assert set(d) == {"al", "bl"} and d["bl"][-1][1] == .9 and d["al"][-1][1] == .1 and d["bl"][-1][0] >= .6      # a knob keeps it until the recording ends
    assert pg.evaluate("SHELL.mixtape.midi('echo',.5)") is False       # (this kind has none)


def test_the_knobs_of_a_controller_are_learnt_in_its_settings(make):
    pg = shaping(make)
    pg.evaluate("midiPanel()")
    assert not pg.is_visible("[data-midilearn='dk:bl']")               # (folded away, for who has one)
    pg.click("#midipanel summary")
    pg.click("[data-midilearn='dk:bl']")
    pg.evaluate("midiMsg({data:[0x90,40,100]})")                       # a key is no knob: it waits on
    assert "press it now" in pg.inner_text("[data-midilearn='dk:bl']").lower()
    pg.evaluate("midiMsg({data:[0xB0,21,3]})")                         # any value will do
    assert pg.is_visible("[data-midilearn='dk:bl']") and pg.inner_text("[data-midilearn='dk:bl']").lower() == "learn"
    for k, cc in (("voice", 21), ("x", 1)):                            # one knob for two that no kind has both of; and the wheel's own
        pg.click(f"[data-midilearn='dk:{k}']")
        pg.evaluate("c=>midiMsg({data:[0xB0,c,3]})", cc)
    pg.click("[data-midilearn=rec]")
    pg.evaluate("midiMsg({data:[0x90,50,100]})")
    m = pg.evaluate("JSON.parse(localStorage.midiMap)")
    assert (m["dk:bl"], m["dk:voice"], m["dk:x"], m["rec"], m.get("pknob"), m["play"]) == ("cc:21", "cc:21", "cc:1", "n:50", None, "n:36")
    pg.evaluate("document.getElementById('modal').hidden=true")
    pg.evaluate("midiMsg({data:[0xB0,21,127]})")
    assert shown(pg, "bl") == 100
    until(pg, lambda: shaped(pg) and shaped(pg)[0]["deck"] == dict(bl=dict(at=1)))
    pg.wait_for_function("SHELL.mixtape.settled")
    pg.evaluate("midiMsg({data:[0x90,50,100]})")
    recording(pg)
    pg.keyboard.press("Escape")
    pg.click("#shtop .sh-well button >> text=Library")                            # in another place they are not for the Mixtape
    pg.wait_for_function("document.querySelector('.mt-deck').offsetParent===null")
    pg.evaluate("midiMsg({data:[0xB0,21,0]});midiMsg({data:[0x90,50,100]})")
    pg.wait_for_timeout(600)
    assert shaped(pg)[0]["deck"] == dict(bl=dict(at=1)) and not pg.evaluate("SHELL.mixtape.recording")
