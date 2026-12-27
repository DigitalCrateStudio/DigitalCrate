"""Large tables read from a file of their own instead of from memory (shelf.py): the same numbers, the same sums, the same rankings."""
import numpy as np
import pytest

from digitalcrate import shelf


@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.float16])
def test_a_shelved_array_is_the_same_number_for_number(dtype, monkeypatch):
    monkeypatch.setattr(shelf, "LEAST", 0)
    x = np.random.default_rng(1).normal(size=(3000, 64)).astype(dtype)
    y = shelf.shelve(x)
    assert y is not x and y.dtype == x.dtype and np.array_equal(x, y) and not y.flags.writeable and not y.flags.owndata
    t = shelf.shelve(x.T)                                            # (one that lies the other way round goes on lying so)
    assert np.array_equal(t, x.T) and t.flags.f_contiguous
    if dtype != np.float16:
        assert np.array_equal(x @ x[:5].T, y @ y[:5].T) and np.array_equal(x.mean(0), y.mean(0))


def test_small_ones_and_a_full_disk_stay_in_memory(monkeypatch):
    x = np.zeros((10, 10))
    assert shelf.shelve(x) is x and shelf.shelve(None) is None
    big = np.zeros(shelf.LEAST // 8 + 1)
    assert shelf.shelve(big) is not big

    def full(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(shelf.tempfile, "TemporaryFile", full)
    assert shelf.shelve(big) is big


def test_nothing_is_left_on_the_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(shelf.tempfile, "tempdir", str(tmp_path))
    y = shelf.shelve(np.ones(shelf.LEAST // 8 + 1))
    assert not list(tmp_path.iterdir()) and y.sum() == len(y)         # (the file has no name, and is still read)
    shelf.sweep()


def test_the_arrangement_model_is_asked_only_by_what_reads_it(monkeypatch):
    from digitalcrate import build, pairing
    rng, asked = np.random.default_rng(2), []
    n = 12

    def vectors(emb, cat, state=None):
        asked.append(len(emb))
        v = rng.normal(size=(len(emb), 128)).astype(np.float32)
        return v, v
    monkeypatch.setattr(pairing, "vectors", vectors)
    d = dict(n=n, emb=rng.normal(size=(n, 512)).astype(np.float32), chroma=rng.random((n, 12)), cat=np.zeros(n, int), num=np.ones(n, int), minor=np.zeros(n, bool), keyed=np.ones(n, bool),
             bpm=np.zeros(n), loop=np.zeros(n, bool), Fa=None, Gb=None)
    assert build.compat_block(d, np.arange(3))["mode"] == "clap" and not asked
    assert build.compat_block(d, np.arange(3), mode="learned")["mode"] == "learned" and asked == [n]
    build.compat_block(d, np.arange(3), mode="blend")
    assert asked == [n] and build.compat_block(d, np.arange(3))["mode"] == build.PAIRING
