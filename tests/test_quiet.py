"""Sound comes first (quiet.py): nothing heavy the app starts by itself begins while something plays or work is paused, what runs is ended when
something starts to, and a voice passed by is never cleaned. No models: a clock that is set by hand, and stand-ins."""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from digitalcrate import memguard, quiet as Q
from test_fix_srv import server  # noqa: F401 (a running server)


@pytest.fixture
def clock(monkeypatch, tmp_path):
    """Seconds that pass when told to (clock.t)."""
    from digitalcrate import config as C

    class Clock:
        t = 1000.0
    c = Clock()
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    monkeypatch.setattr(Q, "clock", lambda: c.t)
    monkeypatch.setattr(Q, "QUIET", 90.0)
    monkeypatch.setattr(Q, "_ON", {})
    monkeypatch.setattr(Q, "_LAST", [c.t])
    return c


def test_it_is_quiet_a_while_after_the_last_sound(clock):
    assert not Q.may()                              # the app was just opened
    clock.t += 91
    assert Q.may() and not Q.now()
    Q.playing("a", True, "mashup")
    Q.playing("b", True, "mixtape")
    assert Q.now() and not Q.may() and Q.now(but=("mixtape",))
    Q.playing("a", False)
    assert Q.now() and not Q.now(but=("mixtape",))  # the other window plays on
    Q.playing("b", False)
    clock.t += 89
    assert not Q.now() and not Q.may()
    Q.playing("b", False)                           # said again: it had stopped before
    clock.t += 2
    assert Q.may()


def test_a_page_that_is_closed_or_asleep_holds_nothing_for_ever(clock):
    clock.t += 500
    Q.playing("a", True, "sketch")
    clock.t += 20
    Q.playing("a", True, "sketch")                  # (told again while it lasts)
    clock.t += 20
    assert Q.now()
    clock.t += 11
    assert not Q.now() and not Q.may()              # not heard of since: silent from when it stopped counting
    clock.t += 90
    assert Q.may()


def test_nothing_begins_while_work_is_paused(clock):
    clock.t += 500
    memguard.pause()
    assert not Q.may()
    memguard.resume()
    assert Q.may()


def test_what_runs_is_ended_when_something_plays(clock, tmp_path):
    ok = Q.run([sys.executable, "-c", "print('made')"], look=0.05)
    assert ok.returncode == 0 and ok.stdout == "made\n"
    f = tmp_path / "at"
    stubborn = f"import signal,time,pathlib;signal.signal(signal.SIGTERM,signal.SIG_IGN);pathlib.Path({str(f)!r}).write_text('x');time.sleep(60)"
    for how in (lambda: Q.playing("a", True), memguard.pause):
        got = []

        def go():
            try:
                Q.run([sys.executable, "-c", stubborn], look=0.05)
            except Q.Stopped:
                got.append(1)
        th = threading.Thread(target=go)
        th.start()
        while not f.exists():
            time.sleep(0.02)
        how()
        th.join(10)
        assert got == [1]
        assert str(f) not in subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout
        f.unlink()
        Q.playing("a", False)
        memguard.resume()


def test_what_runs_is_ended_when_memory_runs_low(clock, monkeypatch):
    left = iter([10, 40, 10, 10, 10, 10])
    monkeypatch.setattr(memguard, "free_pct", lambda: next(left))
    t = time.monotonic()
    with pytest.raises(Q.Crowded):                  # (once is nothing: three looks in a row)
        Q.run([sys.executable, "-c", "import time;time.sleep(60)"], look=0.02)
    assert time.monotonic() - t < 10 and len(list(left)) == 1


def test_what_fits(monkeypatch):
    monkeypatch.setattr(memguard, "ram", lambda: 16 * 2 ** 30)
    for pct, ok in ((60, True), (47, True), (45, False), (20, False)):
        monkeypatch.setattr(memguard, "free_pct", lambda: pct)
        assert memguard.fits(5) is ok
    monkeypatch.setattr(memguard, "ram", lambda: 64 * 2 ** 30)
    monkeypatch.setattr(memguard, "free_pct", lambda: 25)
    assert memguard.fits(5)


def test_the_least_urgent_work_asks_for_the_background_band(monkeypatch):
    import os
    got = []
    monkeypatch.setattr(os, "nice", lambda n: got.append(("nice", n)))
    monkeypatch.setattr(os, "setpriority", lambda *a: got.append(a))
    import ctypes
    monkeypatch.setattr(ctypes, "CDLL", lambda _: type("L", (), {"setiopolicy_np": staticmethod(lambda *a: got.append(("io", a[2])))})())
    memguard.priority("10,utility")
    assert ("io", 4) in got and (4, 0, 0x1000) not in got
    memguard.priority("19,throttle,background")
    assert ("io", 3) in got and (4, 0, 0x1000) in got


# ------------------------------------------------------------------------------------------------ a chopper's clean vocals

LOOPS = lambda *ts: [dict(track=t, bar0=0, n=2) for t in ts]      # noqa: E731


@pytest.fixture
def vc(clock, stems_scratch, monkeypatch, tmp_path):
    """Songs 1 to 4 with a vocals stem each. vc.made: those cleaned; vc.during: called while one is; vc.pass_(s): so much time, the page asking
    for vc.mix every 10 s."""
    from digitalcrate.mix import core, vclean as V
    for t in (1, 2, 3, 4):
        (core.DIR / f"t{t}").mkdir(parents=True)
        (core.DIR / f"t{t}" / "vocals.flac").write_bytes(b"x")
    monkeypatch.setattr(V, "_VC_BUSY", {})
    monkeypatch.setattr(V, "_VC_FAILED", set())
    monkeypatch.setattr(V, "_VC_REST", [0.0])
    monkeypatch.setattr(V, "_VC_RUN", [threading.current_thread()])          # (its thread is this one: step())
    monkeypatch.setattr(V, "_off", lambda: None)

    class Vc:
        made, mix, during = [], (), None

        def step(self):
            t = V._vclean_next()
            if t:
                if self.during:
                    self.during()
                self.made.append(t)
                V.vclean_file(t).write_bytes(b"y")
                V._VC_BUSY.pop(t)

        def pass_(self, s):
            for _ in range(int(s // 10)):
                clock.t += 10
                if self.mix:
                    V.vclean_ask(LOOPS(*self.mix))
                self.step()
    v = Vc()
    v.made, v.V = [], V
    return v


def test_a_voice_is_cleaned_once_the_mix_is_silent(vc, clock):
    Q.playing("p", True)
    vc.V.vclean_start(1)
    vc.mix = (1,)
    for _ in range(30):                             # five minutes of playing
        Q.playing("p", True)
        vc.pass_(10)
    assert vc.made == [] and vc.V.vclean_pending(LOOPS(1))
    Q.playing("p", False)
    vc.pass_(80)
    assert vc.made == []
    vc.pass_(20)
    assert vc.made == [1] and not vc.V.vclean_pending(LOOPS(1)) and vc.V.vclean_start(1) is False


def test_voices_passed_by_are_never_cleaned(vc, clock):
    clock.t += 500                                  # silent all the while: only looking through voices
    for t in (1, 2, 3):
        vc.V.vclean_start(t)
        clock.t += 6
        vc.step()
    vc.mix = (3,)
    vc.pass_(300)
    assert vc.made == [3] and not vc.V._VC_BUSY
    Q.playing("p", True)                            # and one that was in the mix a while, then replaced
    vc.V.vclean_start(1)
    vc.mix = (1,)
    vc.pass_(20)
    vc.mix = ()
    Q.playing("p", False)
    vc.pass_(300)
    assert vc.made == [3]


def test_a_page_out_of_view_asks_seldom_and_is_still_heard(vc, clock):
    clock.t += 500
    vc.V.vclean_ask(LOOPS(4), away=True)
    clock.t += 60
    assert vc.V._vclean_next() is None
    vc.V.vclean_ask(LOOPS(4), away=True)
    assert vc.V._vclean_next() == 4
    clock.t += 76
    assert vc.V._vclean_next() is False             # the page is closed: nobody wants it any more


def test_one_made_by_a_job_meanwhile_is_known_at_once(vc, clock):
    Q.playing("p", True)
    assert vc.V.vclean_ask(LOOPS(1, 2)) is True
    vc.V.vclean_file(1).write_bytes(b"y")
    assert vc.V.vclean_ask(LOOPS(1, 2)) is True and vc.V.vclean_ask(LOOPS(1)) is False and set(vc.V._VC_BUSY) == {2}


def test_a_cleaning_waits_for_room(vc, clock, monkeypatch):
    clock.t += 500
    room, looks = [False], []
    monkeypatch.setattr(memguard, "fits", lambda gb: looks.append(gb) or room[0])
    monkeypatch.setattr(vc.V, "_VC_REST", [0.0])
    vc.mix = (1,)
    vc.V.vclean_start(1)
    vc.pass_(300)
    assert vc.made == [] and 4 <= len(looks) <= 6 and vc.V.vclean_pending(LOOPS(1))       # (asked of the Mac once a minute)
    room[0] = True
    vc.pass_(70)
    assert vc.made == [1]


def test_one_ended_by_sound_is_done_later_and_nothing_is_left_of_it(vc, clock, monkeypatch, tmp_path):
    V, calls = vc.V, []
    tmp = tmp_path / "tmp_sep"
    tmp.mkdir()
    monkeypatch.setattr(V, "_VC_RUN", [None])
    monkeypatch.setattr(V, "VC_LOOK", 0.01)

    def run(cmd, env=None, stop=None):
        calls.append((cmd[-1], env["DC_PRIORITY"], env["OMP_NUM_THREADS"]))
        if len(calls) == 1:
            (tmp / "vclean-t1-0.wav").write_bytes(b"half")
            (V.vclean_file(1).parent / "tmpab12.flac").write_bytes(b"half")
            Q.playing("p", True)
            raise Q.Stopped
        V.vclean_file(1).write_bytes(b"y")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(Q, "run", run)
    clock.t += 500
    V.vclean_ask(LOOPS(1))
    clock.t += 20
    V.vclean_ask(LOOPS(1))

    def until(what):
        for _ in range(500):
            if what():
                return True
            time.sleep(0.01)
    assert until(lambda: len(calls) == 1 and Q.now())
    time.sleep(0.05)
    assert len(calls) == 1 and not list(tmp.iterdir()) and sorted(f.name for f in V.vclean_file(1).parent.iterdir()) == ["vocals.flac"] and V.vclean_pending(LOOPS(1)) and 1 not in V._VC_FAILED
    Q.playing("p", False)
    for _ in range(10):
        clock.t += 10
        V.vclean_ask(LOOPS(1))
    assert until(lambda: V.vclean_ready(1)) and until(lambda: V._VC_RUN[0] is None)
    assert calls == [("1", "19,throttle,background", "2")] * 2


@pytest.fixture
def now(vc, monkeypatch, tmp_path):
    """Songs 1 to 4, 100 s of singing each, to be cleaned when asked for. now.runs: (song, its priority, half done before); now.does: what a run does."""
    V = vc.V

    class Now:
        runs, does = [], None
    n = Now()
    n.runs, n.V, n.step = [], V, lambda: None
    monkeypatch.setattr(V, "_VC_NOW", {})
    monkeypatch.setattr(V, "_VC_AT", dict(track=None, since=0.0, crowded=False))
    monkeypatch.setattr(V, "_VC_RUN", [None])
    monkeypatch.setattr(V, "VC_LOOK", 0.01)
    monkeypatch.setattr(V, "_secs", lambda t: 100.0)
    monkeypatch.setattr(memguard, "fits", lambda gb: True)
    (tmp_path / "tmp_sep").mkdir()

    def run(cmd, env=None, stop=None):
        t = int(cmd[-1])
        n.runs.append((t, env["DC_PRIORITY"], V._halved(t)))
        if n.does:
            n.does(t, stop)
        V.vclean_file(t).write_bytes(b"y")
        V._half(t).unlink(missing_ok=True)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(Q, "run", run)

    def until(what):
        for _ in range(500):
            if what():
                return True
            time.sleep(0.01)
    n.until = until
    yield n
    V._VC_NOW.clear()
    until(lambda: V._VC_RUN[0] is None)


def test_the_voices_you_ask_for_are_cleaned_at_once_and_as_quick_as_can_be(now, clock):
    V = now.V
    clock.t += 4                                    # no 90 s of silence: the press is enough
    s = V.vclean_state([1, 2, 3])
    assert s["todo"] == [1, 2, 3] and s["takes"] == round(300 * V.VC_TAKES) and s["left"] == [] and s["at"] is None

    def slow(t, stop):
        clock.t += 200
        assert not stop() and V.vclean_state()["at"] == t and V.vclean_pending(LOOPS(t))
    now.does = slow
    V.vclean_now([1, 2, 1])
    assert now.until(lambda: V.vclean_ready(1) and V.vclean_ready(2) and not V._VC_NOW)
    assert now.runs == [(1, "", False), (2, "", False)]
    assert V.vclean_state([1, 2, 3])["takes"] == 200                       # (as long as these two took: 2 s a second)
    with pytest.raises(ValueError, match="clean already"):
        V.vclean_now([1, 2])


def test_a_mix_comes_first_and_it_goes_on_after(now, clock):
    V = now.V
    clock.t += 4

    def ended(t, stop):
        if len(now.runs) == 1:
            V._half(t).write_bytes(b"half")         # the first model was through
            Q.playing("p", True)
            raise Q.Stopped
    now.does = ended
    V.vclean_now([1])
    assert now.until(lambda: V.vclean_state()["waits"] == "playing")
    time.sleep(0.05)
    s = V.vclean_state()
    assert len(now.runs) == 1 and s["left"] == [1] and s["at"] is None and s["secs"] == round(100 * V.VC_TAKES * (1 - V.VC_FIRST))     # (less is left)
    Q.playing("p", False)
    clock.t += 4
    assert now.until(lambda: V.vclean_ready(1)) and now.runs == [(1, "", False), (1, "", True)]
    assert V._times() == V.VC_TAKES                                        # (half a run says nothing of a whole one)


def test_it_can_be_stopped_and_says_why_it_refuses(now, clock, monkeypatch):
    V, seen = now.V, []
    clock.t += 4

    def held(t, stop):
        assert now.until(stop)
        seen.append(t)
        raise Q.Stopped
    now.does = held
    V.vclean_now([1, 2])
    assert now.until(lambda: V.vclean_state()["at"] == 1)
    s = V.vclean_stop([1, 2])
    assert s["left"] == [] and s["todo"] == [1, 2] and s["takes"] > 0              # (on offer again at once)
    assert now.until(lambda: seen == [1]) and now.until(lambda: V._VC_RUN[0] is None)
    assert not V.vclean_ready(1) and not V._VC_FAILED
    monkeypatch.setattr(memguard, "fits", lambda gb: False)
    with pytest.raises(ValueError, match="5 GB of free memory"):
        V.vclean_now([1])
    assert not V._VC_NOW and len(now.runs) == 1


def test_one_that_runs_out_of_memory_says_so_and_waits(now, clock):
    V = now.V
    clock.t += 4

    def crowded(t, stop):
        if len(now.runs) == 1:
            raise Q.Crowded
    now.does = crowded
    V.vclean_now([1])
    assert now.until(lambda: V.vclean_state()["waits"] == "memory")
    time.sleep(0.05)
    assert len(now.runs) == 1
    clock.t += V.VC_FULL + 1
    assert now.until(lambda: V.vclean_ready(1))


def test_one_the_app_began_by_itself_makes_way_for_the_one_you_ask_for(now, clock):
    V, stops = now.V, []
    clock.t += 500

    def held(t, stop):
        if len(now.runs) == 1:
            V.vclean_now([2])
            stops.append(stop())
            raise Q.Stopped
    now.does = held
    V.vclean_ask(LOOPS(1))
    clock.t += 21
    V.vclean_ask(LOOPS(1))
    assert now.until(lambda: V.vclean_ready(2))
    assert stops == [True] and now.runs[:2] == [(1, "19,throttle,background", False), (2, "", False)]


def test_the_first_models_result_is_kept_until_the_second_is_through(vc, monkeypatch, tmp_path):
    """vclean_song itself, the models stood in for: ended between the two, the next run begins with the second."""
    import numpy as np
    import soundfile as sf
    from digitalcrate import config as C, models
    from digitalcrate.mix import core
    V, asked = vc.V, []
    y = 0.1 * np.sin(np.arange(44100) / 20)
    sf.write(core.DIR / "t1" / "vocals.flac", np.stack([y, y], 1), 44100)

    def stem(path, n, model, name):
        asked.append((model, Path(path).name))
        if len(asked) == 2:
            raise KeyboardInterrupt                 # (ended in the second)
        return sf.read(str(path), dtype="float32", always_2d=True)[0].T
    monkeypatch.setattr(models, "separator_stem", stem)
    monkeypatch.setattr(models, "let_go", lambda: None)
    with pytest.raises(KeyboardInterrupt):
        V.vclean_song(1)
    one, two = (m[0] for m in C.VCLEAN_MODELS)
    assert V._halved(1) and [f.name for f in (tmp_path / "tmp_sep").iterdir()] == [V._half(1).name]
    V.vclean_song(1)
    assert asked == [(one, "vocals.flac"), (two, V._half(1).name), (two, V._half(1).name)]
    assert V.vclean_ready(1) and not list((tmp_path / "tmp_sep").iterdir())
    V.vclean_file(1).unlink()                       # of a vocal made again since: not used
    V._half(1).write_bytes(b"old")
    import os
    os.utime(V._half(1), (1, 1))
    assert not V._halved(1)


def test_a_job_you_started_is_not_held(monkeypatch, vc):
    seen = []
    monkeypatch.setattr(vc.V.subprocess, "run", lambda cmd, **k: seen.append(k["env"]["DC_PRIORITY"]) or vc.V.vclean_file(2).write_bytes(b"y") and subprocess.CompletedProcess(cmd, 0, "", ""))
    Q.playing("p", True)
    vc.V.vclean_make(2, asked=True)
    assert seen == ["10,utility"]


# ------------------------------------------------------------------------------------------------ the others

def test_the_mixtapes_second_opinion_waits_and_its_reading_goes_on_with_it(clock, monkeypatch):
    from digitalcrate.mixtape import work
    monkeypatch.setattr(work, "AWAY", 0.01)
    monkeypatch.setattr(work.memguard, "paused", lambda: False)
    read, more = [], []
    r = work.Reader(lambda t: read.append(t), more=more.append)

    def until(what):
        for _ in range(300):
            if what():
                return True
            time.sleep(0.01)
    Q.playing("p", True, "mixtape")
    r.ask([1])
    r.later([1])
    assert until(lambda: read == [1])               # a song you added, while the Mixtape plays as far as it is read
    Q.playing("p", True, "mashup")
    r.ask([2])
    time.sleep(0.1)
    assert read == [1] and more == []
    Q.playing("p", False)
    assert until(lambda: read == [1, 2])
    time.sleep(0.1)
    assert more == []
    clock.t += 91
    assert until(lambda: more == [1])


def test_the_daily_finds_wait_and_are_made_up_for(clock, monkeypatch):
    from digitalcrate import serve, ytscout
    state, jobs, log = dict(enabled=True, last=5.0), {}, []

    class Enough(Exception):
        pass
    monkeypatch.setattr(ytscout, "auto_state", lambda: dict(state))
    monkeypatch.setattr(ytscout, "set_auto", lambda **k: state.update(k))
    monkeypatch.setattr(ytscout, "auto_due", lambda: state["last"] < 100)
    monkeypatch.setattr(serve, "_saved_jobs", lambda: jobs)
    monkeypatch.setattr(serve, "_alive", lambda j: j["on"])
    monkeypatch.setattr(serve, "start_job", lambda *a: jobs.update(j=dict(on=True)) or log.append("start") or "j")
    monkeypatch.setattr(serve, "stop_job", lambda i: jobs[i].update(on=False) or log.append("stop"))
    turns = iter([lambda: None,                                             # just opened: not yet
                  lambda: setattr(clock, "t", clock.t + 91),                # quiet: it starts
                  lambda: Q.playing("p", True),                             # something plays: stopped, still due
                  lambda: Q.playing("p", False), lambda: None,              # not at once again
                  lambda: setattr(clock, "t", clock.t + 91), lambda: jobs["j"].update(on=False)])

    def sleep(s):
        log.append((s, round(state["last"]) if state["last"] < 100 else "today"))
        try:
            next(turns)()
        except StopIteration:
            raise Enough from None
    monkeypatch.setattr(serve.time, "sleep", sleep)
    with pytest.raises(Enough):
        serve._scout_daily()
    assert log == [(60, 5), (60, 5), "start", (2, "today"), "stop", (20, 5), (20, 5), (60, 5), "start", (2, "today"), (20, "today")]


def test_the_taste_is_not_fitted_again_under_a_mix(clock, monkeypatch):
    from digitalcrate.reco import live
    begun = []
    monkeypatch.setattr(live, "_go", lambda: begun.append(1))
    monkeypatch.setattr(live, "evidence_key", lambda con: (1, 2))
    monkeypatch.setattr(live, "CHECK_EVERY", 0)
    monkeypatch.setattr(live, "_S", dict(live._S, fit="the last one", key=(1, 1), busy=False, last=0, checked=0))
    Q.playing("p", True)
    assert live.fitted(con=1) == "the last one" and not begun and not live.busy()
    Q.playing("p", False)
    assert live.fitted(con=1) == "the last one" and live.busy()
    for _ in range(100):
        if begun:
            break
        time.sleep(0.01)
    assert begun == [1]


JSC = Path("/System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc")


@pytest.mark.skipif(not JSC.exists(), reason="needs JavaScriptCore's jsc")
def test_the_page_tells_when_something_starts_while_it_lasts_and_when_it_stops(tmp_path):
    from digitalcrate import serve
    js = (Path(serve.__file__).parent / "static" / "studio.js").read_text()
    code = js[js.index("{const page=Math.random()"):js.index("// what an import makes, and the dialog")]
    f = tmp_path / "t.js"
    f.write_text("""var T=0,look,hide,sent=[];var performance={now:()=>T},SERVED=true,SK={playing:false},players=new Map(),ED=null,BLEND={stripPlays:()=>strip},strip=false;
var window={CRATE:{MX:{on:false}},addEventListener:(k,f)=>{hide=f}};var SHELL=window.SHELL={mixPlays:()=>mt},mt=false;
var setInterval=(f,ms)=>{look=f};var fetch=(u,o)=>{sent.push([T,JSON.parse(o.body)]);return{catch(){}}};var navigator={sendBeacon:(u,b)=>sent.push([T,JSON.parse(b)])};
""" + code + """
const go=s=>{for(let k=0;k<s*2;k++){T+=500;look()}},said=()=>{const r=sent.map(([t,b])=>[t/1000,b.on,b.what]);sent=[];return JSON.stringify(r)};
go(5);print(said());window.CRATE.MX.on=true;go(21);print(said());window.CRATE.MX.on=false;SK.playing=true;go(1);SK.playing=false;go(1);print(said());
mt=true;go(1);mt=false;strip=true;go(1);strip=false;players.set(1,1);go(1);print(said());hide();hide();print(said());
players.clear();go(1);said();window.CRATE.heard(2);go(4);print(said());print(JSON.stringify(window.CRATE.playing()));
""")
    r = subprocess.run([str(JSC), str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    T, F = True, False
    assert [json.loads(x) for x in r.stdout.split()] == [
        [], [[5.5, T, "mashup"], [15.5, T, "mashup"], [25.5, T, "mashup"]], [[26.5, T, "sketch"], [27.5, F, "sketch"]],
        [[28.5, T, "mixtape"], [29.5, T, "mashup"], [30.5, T, "sample"]], [[31, F, "sample"]],
        [[32, T, "sample"], [34, F, "sample"]], ""]


def test_the_server_hears_it(clock, server):  # noqa: F811
    say = lambda on: server("POST", "/api/playing", dict(page="p", on=on, what="mashup"))[0]      # noqa: E731
    clock.t += 500
    assert say(True) == 200 and Q.now()
    assert say(False) == 200 and not Q.now() and not Q.may()
