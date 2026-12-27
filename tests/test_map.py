"""The map of every sample by sound (search.galaxy): there at once, new samples among their likes; laid out for good only when nothing plays."""
import json
import subprocess
import time

import numpy as np
import pytest

from digitalcrate import config as C, memguard, quiet as Q, search


@pytest.fixture
def lib(tmp_path, monkeypatch):
    """lib.put(ids): the library's samples from now on, three families of sounds, ten to a family's hundred directions."""
    monkeypatch.setattr(C, "DATA_DIR", tmp_path)
    monkeypatch.setattr(search, "_G", {})
    monkeypatch.setattr(Q, "_ON", {})

    class Lib:
        def put(self, ids):
            E = []
            for i in ids:
                rng = np.random.default_rng(i)
                v = np.zeros(512)
                v[i % 3] = 1
                E.append(v + rng.normal(0, 0.01, 512))
            E = np.array(E, np.float32)
            E /= np.linalg.norm(E, axis=1, keepdims=True)
            m = dict(paths=[f"{i}.wav" for i in ids], ids=[str(i) for i in ids], E=E)
            monkeypatch.setattr(search, "matrix", lambda: m)
    here = Lib()
    here.dir = tmp_path
    return here


def laid(lib, ids):
    """As if lay_out had run: each family in a corner of its own."""
    lib.put(ids)
    search.galaxy()
    g = json.loads((lib.dir / "galaxy.json").read_text())
    corner = [(0.1, 0.1), (0.9, 0.1), (0.5, 0.9)]
    search._write_map(dict(hash=g["hash"], xy={f"{i}.wav": list(corner[i % 3]) for i in ids}))
    search.map_due(False)
    return corner


def test_without_a_map_there_is_a_rough_one_at_once_and_the_real_one_is_due(lib):
    lib.put(range(90))
    g = search.galaxy()
    P = np.array([g["xy"][f"{i}.wav"] for i in range(90)])
    assert P.min() >= 0 and P.max() <= 1 and g["approx"] == 90 and search.map_due()
    mid = [P[k::3].mean(0) for k in range(3)]
    assert all(np.linalg.norm(P[k::3] - mid[k], axis=1).max() < 0.2 for k in range(3)) and np.linalg.norm(mid[0] - mid[1]) > 0.4     # (its families are apart)
    assert search.galaxy() is g


def test_a_handful_of_samples_is_never_laid_out(lib):
    lib.put(range(12))
    assert len(search.galaxy()["xy"]) == 12 and not search.map_due()


@pytest.mark.parametrize("more, due", [(9, False), (90, True)])
def test_new_samples_are_placed_near_their_likes_however_many(lib, more, due):
    corner = laid(lib, range(90))
    lib.put(range(3, 90 + more))                        # (and three are deleted)
    g = search.galaxy()
    assert set(g["xy"]) == {f"{i}.wav" for i in range(3, 90 + more)} and g["approx"] == more and search.map_due() is due
    for i in range(3, 90 + more):
        assert np.abs(np.array(g["xy"][f"{i}.wav"]) - corner[i % 3]).max() < 0.03
    assert g["xy"]["5.wav"] == [0.5, 0.9]                # the others stay where they were


def test_a_new_layout_is_shown_as_soon_as_it_is_written(lib):
    laid(lib, range(90))
    a = search.galaxy()
    g = json.loads((lib.dir / "galaxy.json").read_text())
    time.sleep(0.01)
    search._write_map(dict(g, xy={k: [0.5, 0.5] for k in g["xy"]}))
    assert search.galaxy()["xy"]["1.wav"] == [0.5, 0.5] != a["xy"]["1.wav"]


def test_it_is_laid_out_in_the_quiet_on_few_cores_and_gives_way(lib, monkeypatch):
    class End(BaseException):
        pass
    t, log, runs = [1000.0], [], []
    monkeypatch.setattr(Q, "clock", lambda: t[0])
    monkeypatch.setattr(Q, "QUIET", 90.0)
    monkeypatch.setattr(Q, "_LAST", [1000.0])
    room = [True]
    monkeypatch.setattr(memguard, "fits", lambda gb: room[0])

    def run(cmd, env=None):
        runs.append((cmd[1:], env["OMP_NUM_THREADS"], env["VECLIB_MAXIMUM_THREADS"], env["DC_PRIORITY"]))
        if len(runs) == 1:
            t[0] += 200
            Q.playing("p", True)
            raise Q.Stopped
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(Q, "run", run)

    def full():
        room[0] = False
    turns = iter([lambda: None,                         # not due
                  lambda: search.map_due(True),         # due, and not quiet yet
                  lambda: t.__setitem__(0, 1095.0),     # quiet: begun, and ended by a mix
                  lambda: None,                         # it plays
                  lambda: (Q.playing("p", False), t.__setitem__(0, 1690.0)),      # quiet again, not yet for twice as long as it had got to
                  lambda: (t.__setitem__(0, 1700.0), full()),       # it is, and no room
                  lambda: room.__setitem__(0, True),    # (it looks at the memory again in a minute)
                  lambda: t.__setitem__(0, 1761.0),     # begun again, and done
                  lambda: None])

    def sleep(s):
        log.append(len(runs))
        try:
            next(turns)()
        except StopIteration:
            raise End from None
    monkeypatch.setattr(search.time, "sleep", sleep)
    with pytest.raises(End):
        search.keep_map()
    assert log == [0, 0, 0, 1, 1, 1, 1, 1, 2, 2] and not search.map_due()
    assert runs == [(["-m", "digitalcrate.search"], "2", "2", "19,throttle,background")] * 2


def test_the_layout_itself(lib):
    """t-SNE on a few samples: a family stays together."""
    lib.put(range(120))
    search.lay_out()
    g = search.galaxy()
    P = np.array([g["xy"][f"{i}.wav"] for i in range(120)])
    assert "approx" not in g and not search.map_due()
    mid = np.array([P[k::3].mean(0) for k in range(3)])
    near = np.linalg.norm(P[:, None] - mid[None], axis=2).argmin(1)
    assert (near == np.arange(120) % 3).mean() > 0.95
