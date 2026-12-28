"""The page's own mixer (static/mixtape-live.js) against the server's (mixtape/desk.py): what is heard while a control is moved is what the file will be."""
import json
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import numpy as np
import pytest

from digitalcrate import config as C
from digitalcrate.mix.ssmap import _load
from digitalcrate.mixtape import desk as D, parts as X, preview as P, web as W
from tests.test_mixtape_desk import whole
from tests.test_mixtape_parts import join
from tests.test_mixtape_web import lib, sounds, state  # noqa: F401  (fixtures)

SR = C.SR
engine = pytest.mark.skipif(_load() is None, reason="no C++ compiler: the pitch-held engine can't be built")
RNG = np.random.default_rng(5)
HZ = np.fft.rfftfreq(40 * SR, 1 / SR)
SONGS = [np.fft.irfft(np.fft.rfft(RNG.normal(size=(2, 40 * SR))) * (HZ > 30) / np.sqrt(np.maximum(HZ, 30)), 40 * SR) for _ in "ab"]      # (as much in every octave, about as music)
SONGS = [(y * 0.05 / y.std()).astype(np.float32) for y in SONGS]


PAGE = """async ({how,names,curves,sound,first,deck,from,secs})=>{const b=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0)).buffer,sr=how.sr,ctx=new OfflineAudioContext(2,secs*sr,sr),d=SHELL.mixDesk(ctx,{how,names,curves:new Float32Array(b(curves)),gain:0});
 d.deck(deck);d.run(0,from,from+secs);const all=new Int16Array(b(sound)),n=all.length/how.ch;for(let i=0;i*65536<n;i++){const m=Math.min(65536,n-i*65536),x=new Int16Array(m*how.ch);for(let c=0;c<how.ch;c++)x.set(all.subarray(c*n+i*65536,c*n+i*65536+m),c*m);d.sound(first+i,x)}
 const y=await ctx.startRendering(),out=new Float32Array(2*y.length);out.set(y.getChannelData(0));out.set(y.getChannelData(1),y.length);let s='';const u=new Uint8Array(out.buffer);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));return btoa(s)}"""


@pytest.fixture(scope="module")
def browser():
    sync, static = pytest.importorskip("playwright.sync_api"), Path(D.__file__).parents[1] / "static"

    class Here(SimpleHTTPRequestHandler):
        def __init__(self, *a):
            super().__init__(*a, directory=str(static))

        def log_message(self, *a):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Here)
    Thread(target=server.serve_forever, daemon=True).start()
    with sync.sync_playwright() as p:
        b = p.chromium.launch(args=["--mute-audio"])
        yield b, f"http://localhost:{server.server_port}/"
        b.close()
    server.shutdown()


@pytest.fixture
def page(browser):
    """A page of its own for each: what a mix takes of its memory is given back with it."""
    pg = browser[0].new_page()
    pg.goto(browser[1])
    pg.add_script_tag(url="/mixtape-live.js")
    yield pg
    pg.close()


def on_the_page(pg, p, at=0.0, secs=None):
    """p mixed by the page from second `at` on -> (2, n)"""
    from base64 import b64decode, b64encode
    how, base, y = D.live(p)
    b = lambda x: b64encode(x.tobytes()).decode()
    secs = secs or how["n"] / SR - at
    a, z = int(at * SR // 65536), int(-(-(at + secs) * SR // 65536))            # (what is needed of it: a message to the page holds 100 MB)
    got = pg.evaluate(PAGE, dict(how=json.loads(json.dumps(how)), names=list(base), curves=b(np.stack(list(base.values())).astype("<f4")), sound=b(np.round(y[:, a * 65536:z * 65536] * 16384).astype("<i2")), first=a,
                                 deck=p["join"].get("deck") or {}, secs=secs, **{"from": at}))
    return np.frombuffer(b64decode(got), "<f4").reshape(2, -1)


def off(x, y):
    return 20 * np.log10(np.sqrt(((x - y) ** 2).mean()) / np.sqrt((y ** 2).mean()) + 1e-9)


PLAYED = [[0.1, 0.2], [0.3, 0.9], [0.45, 0.5], [0.6, 0.55]]
AT = lambda v, **k: dict(at=v, **k)  # noqa: E731
MOVES = dict(slow=[{}, dict(x=AT(0.7), al=AT(0.2)), dict(x=PLAYED, bl=AT(0.5, auto=PLAYED))], xfade=[dict(x=PLAYED)], eq=[{}, dict(ah=AT(0.3), bm=PLAYED, x=AT(0.3)), dict(am=PLAYED, bh=AT(0.9), al=AT(0.5))],
             filter=[{}, dict(ahp=AT(0.3), blp=AT(0.1)), dict(alp=PLAYED, bhp=PLAYED)], bassline=[dict(al=PLAYED)], fade=[dict(x=PLAYED)], echo=[{}, dict(echo=AT(0.8), al=AT(0.4)), dict(echo=PLAYED)])


@pytest.mark.ui
@pytest.mark.parametrize("blend", list(MOVES))
def test_the_page_mixes_as_the_server_does(page, blend):
    for deck in MOVES[blend]:
        for take in ((0, 2) if blend == "filter" else (3,) if deck else (1,)):
            p = whole(blend, a=SONGS[0], b=SONGS[1], take=take, deck=deck)
            y = P.mix(p)
            x = on_the_page(page, p)
            assert off(x[:, 2 * SR:], y[:, 2 * SR:]) < (-28 if blend == "echo" else -36), (deck, take)                  # (a low cut that starts takes a moment to settle)


@pytest.mark.ui
@pytest.mark.parametrize("take", [1, 7, 8])
def test_every_echo_rings_on_the_same(page, take):
    """The long ones too (80%): until the end of what is made, and quieter all the way."""
    p = whole("echo", a=SONGS[0], b=np.zeros_like(SONGS[1]), take=take)
    x, y = on_the_page(page, p), P.mix(p)
    assert off(x[:, 2 * SR:], y[:, 2 * SR:]) < -28
    late = x[:, 21 * SR:], y[:, 21 * SR:]
    assert off(*late) < -20 and [np.abs(v[:, -SR:]).max() < 0.2 * np.abs(v[:, :SR]).max() for v in late] == [True, True]


@pytest.mark.ui
def test_it_can_start_anywhere(page):
    p = whole("eq", a=SONGS[0], b=SONGS[1], deck=dict(x=PLAYED, bh=AT(0.4)))
    x, y = on_the_page(page, p, 14.0, 8), P.mix(p)
    assert off(x[:, 2 * SR:], y[:, 14 * SR:][:, 2 * SR:x.shape[1]]) < -36


@pytest.mark.ui
@engine
@pytest.mark.parametrize("blend, own", [("stems", dict(who="ABAB")), ("stems", dict(deck=dict(voice=PLAYED, drums=AT(0.3)))), ("chords", dict(deck=dict(bass=PLAYED)))])
def test_songs_taken_apart_too(page, blend, own):
    F, st = join(blend, bars=8, **own)
    noise = lambda t, a, b: np.repeat(np.random.default_rng(t).normal(size=(4, int(round(b * SR)) - int(round(a * SR)))), 2, 0).astype(np.float32) * 0.03
    p = P.sides(st, F, 1, 2, noise, around=1)
    s = int(max(0, p["over"][0] - 2))
    x, y = on_the_page(page, p, s, min(p["a"].shape[1] / SR, p["over"][1] + 1) - s), P.mix(p)[:, s * SR:]
    assert off(x[:, SR:], y[:, SR:x.shape[1]]) < -26, (blend, own)                          # (a part is cut in a hundredth of a second, and the page has three values in it)


def test_the_server_hands_out_both_songs(lib):  # noqa: F811
    lib.read(1, 2)
    ask = lambda **k: dict(state=state(1, 2, joins=[dict(a=1, b=2, blend="slow", **k)]), a=1, b=2)
    file, r = W.preview(ask()), W.live(ask(deck=dict(x=AT(0.2))))
    how, n = r["how"], r["how"]["n"]
    assert W.live(ask())["id"] == r["id"] and json.dumps(r) and how["controls"] == ["al", "x", "bl"]        # (what is moved is the page's affair)
    curves = np.frombuffer(W.sound(dict(id=r["id"], curves="1")), "<f4").reshape(len(r["names"]), -1)
    assert curves.shape[1] == -(-n // P.STEP) and set(r["names"]) == {"al", "bl", "x", "a", "b"}
    part = np.frombuffer(W.sound({"id": r["id"], "from": "44100", "n": "1000"}), "<i2")
    assert part.shape == (4000,) and len(W.sound({"id": r["id"], "from": str(n - 10), "n": "1000"})) == 4 * 10 * 2
    import soundfile as sf
    y = sf.read(C.LIB_ROOT / file["url"])[0].T
    a = np.frombuffer(W.sound({"id": r["id"], "from": str(SR), "n": str(4 * SR)}), "<i2").reshape(4, -1)[:2] / 16384 * 10 ** (r["gain"] / 20)
    assert abs(20 * np.log10(a.std() / y[:, SR:5 * SR].std())) < 0.3                                                                                    # as loud as the file
    for bad in (dict(id="x"), dict(id=r["id"]), {"id": r["id"], "from": "-1", "n": "5"}, {"id": r["id"], "from": "0", "n": "9999999"}):
        with pytest.raises(ValueError):
            W.sound(bad)
    assert X.PARTS == D.PARTS
