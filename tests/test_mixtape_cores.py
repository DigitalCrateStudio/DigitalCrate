"""The Mixtape's heavy work goes through one gate (work.CORES): while something plays, no more than two pieces of it at a time, whatever asks for them;
what is waited for first. Counted where the work is done: no sound is made here."""
import threading
import time

import numpy as np
import pytest

from digitalcrate import quiet as Q
from digitalcrate.mixtape import parts, pictures, preview as P, web as W, whole as H, work
from test_mixtape_web import lib, sounds, state, taken  # noqa: F401 (a library of six songs; two with their parts)


@pytest.fixture(autouse=True)
def silent(monkeypatch):
    monkeypatch.setattr(Q, "_ON", {})
    monkeypatch.setattr(work, "CORES", work.CORES)


@pytest.fixture
def count(monkeypatch):
    """count.most: how many threads were at the work side by side: reading a file, the stretcher, a filter, taming, measuring a waveform. (Measuring one
    reads the file too: that is one thread, not two.) count.at: what they were at when it was most."""
    class Count:
        most, on, at, lock = 0, {}, (), threading.Lock()

        def around(self, f, name):
            def g(*a, **k):
                me = threading.get_ident()
                with self.lock:
                    outer = me not in self.on
                    self.on.setdefault(me, name)
                    if len(self.on) > self.most:
                        self.most, self.at = len(self.on), tuple(self.on.values())
                try:
                    if outer:
                        time.sleep(0.03)
                    return f(*a, **k)
                finally:
                    if outer:
                        with self.lock:
                            del self.on[me]
            return g
    c = Count()
    c.on = {}
    for mod, name in ((P.subprocess, "run"), (P, "_stretch"), (P, "_read_at"), (P, "_filter"), (H, "tame"), (pictures, "_measured")):
        monkeypatch.setattr(mod, name, c.around(getattr(mod, name), name))
    return c


def together(*asks):
    out = []

    def go(f):
        try:
            out.append(f())
        except Exception as e:
            out.append(e)
    th = [threading.Thread(target=go, args=(f,)) for f in asks]
    [t.start() for t in th]
    [t.join(120) for t in th]
    assert not any(t.is_alive() for t in th) and not [x for x in out if isinstance(x, Exception)], out
    return out


def everything(st):
    """All the page can ask for at once: pieces, stretches, previews with their pictures, waveforms of both kinds, plans."""
    n = len(W.whole(dict(state=st))["pieces"])
    return ([lambda k=k: W.whole(dict(state=st, piece=k)) for k in range(n)] + [lambda t=t: W.whole(dict(state=st, secs=4, ahead=t > 40, **{"from": float(t)})) for t in (5, 30, 60, 90)]
            + [lambda: W.preview(dict(state=st, a=1, b=2)), lambda: W.preview(dict(state=st, a=1, b=2, view=True))]
            + [lambda i=i: W.waves(dict(ids=str(i), rate="1000", to="5")) for i in (1, 2)] + [lambda i=i: W.waves(dict(ids=str(i))) for i in (1, 2)]
            + [lambda b=b: W.plan(dict(state=dict(st, limits=dict(st["limits"], tempo=b)))) for b in (3, 5, 6)])


@pytest.mark.parametrize("blend", ["slow", "stems"], ids=["whole songs", "parts"])          # (an id "slow" would leave it out: conftest)
def test_no_more_than_two_at_a_time_while_something_plays(taken, count, blend):  # noqa: F811
    st = state(1, 2, joins=[dict(a=1, b=2, blend=blend)])
    asks = everything(st)
    monkey = threading.Event()

    def playing():
        while not monkey.is_set():
            Q.playing("p", True, "mixtape")
            time.sleep(0.2)
    Q.playing("p", True, "mixtape")
    th = threading.Thread(target=playing)
    th.start()
    try:
        together(*asks)
    finally:
        monkey.set()
        th.join()
    assert 1 <= count.most <= work.Cores.PLAYING == 2, count.at


def test_more_when_nothing_plays_but_not_without_end(taken, count):  # noqa: F811
    together(*everything(state(1, 2)))
    assert 2 < count.most <= work.Cores.QUIET, count.at


def test_what_is_waited_for_goes_first(monkeypatch):
    C, order, go = work.Cores(), [], threading.Event()
    monkeypatch.setattr(C, "QUIET", 1)

    def one(name, job):
        def f():
            work.JOB.set(job)
            with C.one():
                go.wait(5)
                order.append(name)
        return f
    ahead = dict(now=False)
    th = [threading.Thread(target=one(*x)) for x in (("first", None), ("picture", work.PICTURE), ("ahead", ahead), ("rests", dict(now=False)), ("wanted", dict(now=True)), ("plan", None))]
    for t in th:
        t.start()
        time.sleep(0.03)
    ahead["now"] = True                             # (clicked meanwhile)
    go.set()
    [t.join(5) for t in th]
    assert order == ["first", "ahead", "wanted", "plan", "rests", "picture"]


def test_a_core_is_given_back_and_held_once(monkeypatch):
    C = work.Cores()
    monkeypatch.setattr(C, "QUIET", 1)
    with C.one(), C.one():
        assert C._on == 1
    with pytest.raises(KeyError):
        with C.one():
            raise KeyError
    assert C._on == 0 and not C._line


def test_the_threads_of_a_piece_work_for_it():
    got, job = [], dict(now=False)
    work.JOB.set(job)
    try:
        with work.Pool(2) as pool:
            got = list(pool.map(lambda _: work.JOB.get(), range(4)))
    finally:
        work.JOB.set(None)
    assert all(g is job for g in got)


def test_fewer_pieces_are_begun_while_something_plays():
    R, runs, most, lock = work.Renders(), [0], [0], threading.Lock()

    def make():
        with lock:
            runs[0] += 1
            most[0] = max(most[0], runs[0])
        time.sleep(0.05)
        with lock:
            runs[0] -= 1
    Q.playing("p", True)
    together(*[lambda k=k: R.get(k, make, now=False) for k in range(5)])
    assert most[0] == 1
    together(*[lambda k=k: R.get(k, make, now=k % 2 == 0) for k in range(8)])
    assert most[0] == 2


def test_the_sound_is_the_same_as_ever(taken):  # noqa: F811
    """Read, stretched and blended one after the other or side by side: the same samples."""
    st = state(1, 2, joins=[dict(a=1, b=2, blend="stems")])
    J, run, got, _ = W._pieces(W._state(dict(state=st)))
    p = next(q for q in got if q["join"] == 0)
    get = lambda t, a, b: parts.read(t, W.keycheck.song_file(J.rows[t]["path"]), a, b)             # noqa: E731
    a = H.sound(run[0], run[1], J.feats, p, get)
    Q.playing("p", True)
    assert np.array_equal(a, H.sound(run[0], run[1], J.feats, p, get))
