"""Several orders for a Mixtape and the number that says how well one fits (digitalcrate/mixtape/orders.py), on made-up songs."""
import itertools
import random
import time

import numpy as np
import pytest

from digitalcrate.mixtape import evaluate, numbers as N, orders as O, suggest
from test_mixtape import crate
from test_mixtape_web import lib, sounds, state  # noqa: F401 (a library of six songs)


def join(cost, on=True):
    return dict(cost=cost, on=on)


def some(n, seed=1, low=100, high=126):
    """n songs whose tempos and keys lie close enough for many good orders."""
    r = random.Random(seed)
    return crate(*[dict(bpm=round(r.uniform(low, high), 1), key=r.choice([0, 7, 2, 5]), energy=r.random()) for _ in range(n)])


def test_the_fit_means_what_was_heard():
    easy, works, rough = 0.4, 0.8, 1.4
    assert O.fit([]) is None
    f = lambda *c: O.fit([join(x) for x in c])              # noqa: E731
    assert f(easy, easy) > 85 > f(works, works) > 60 > f(rough, rough)
    assert f(easy, easy, easy, easy, rough) < f(easy, works, works, works, works)          # one Rough costs more than several that Work
    assert O.fit([join(easy), join(0.1, on=False)]) < O.fit([join(easy), join(1.2)])        # off the beat is worst, however little is wrong otherwise
    assert abs(f(*[easy, works] * 2) - f(*[easy, works] * 30)) <= 1                         # a long one isn't marked down for it
    x = np.linspace(0, 6, 200)
    assert (np.diff(O.lost(x)) >= 0).all() and O.lost(0) == 0 and O.lost(9) == 100


def test_the_words_and_the_number_agree():
    """The marks of FIT are those of the words: what is Easy takes little, what is Rough takes most."""
    easy, works = (w[0] for w in N.WORDS[:2])
    assert O.lost(easy) <= 15 and O.lost(works) <= 60 < O.lost(works + 0.1) and N.FIT_OFF > 60


def test_how_far_two_orders_lie_apart():
    a = [1, 2, 3, 4, 5, 6]
    assert O.apart_by(a, a) == 0 and O.apart_by(a[::-1], a) == 0.5                          # the same neighbors, the other way round
    assert O.apart_by([1, 2, 3, 4, 6, 5], a) == pytest.approx(0.3) and O.apart_by([1, 3, 5, 2, 4, 6], a) == 1
    assert O.moved([1, 2, 4, 3, 5, 6], a) in ([3], [4]) and O.moved(a, a) == [] and O.moved([6, 1, 2, 3, 4, 5], a) == [6] and O.moved([1, 9, 2], [1, 2]) == [9]


def test_several_orders_best_first_each_another_mix():
    feats = some(14)
    now = sorted(feats)
    g = O.orders(feats, dict(tempo=6), now=now, n=6)
    X = g["orders"]
    assert len(X) == 6 and sum(x["suggested"] for x in X) == 1
    assert next(x for x in X if x["suggested"])["order"] == suggest(feats, dict(tempo=6))["order"]
    for x in X:
        p = evaluate(feats, x["order"], dict(tempo=6))                                      # (what the page will be told once it is chosen)
        assert sorted(x["order"]) == now and x["fit"] == O.fit(p["joins"]) and sum(x["words"].values()) == 13
        assert x["say"] and x["say"][0] != " " and len(x["say"]) < 130 and [t for t, _ in x["tempos"]] == x["order"]
        worst = max(p["joins"], key=lambda j: (float(O.lost(j["cost"], not j["on"])), j["cost"]))
        assert (x["weakest"]["a"], x["weakest"]["b"]) == (worst["a"], worst["b"])
    F = [x["fit"] for x in X]
    assert all(b <= a for a, b in zip(F[1:], F[2:])) and F[0] >= max(F) - N.ORDERS["alike"] and min(x["fit"] for x in X if not x["suggested"]) >= max(F) - N.ORDERS["worse"]
    for a, b in itertools.combinations(X, 2):
        assert O.apart_by(a["order"], b["order"]) >= N.ORDERS["other"] - 1e-9 or O.apart_by(b["order"], a["order"]) >= N.ORDERS["other"] - 1e-9
    assert len({x["say"] for x in X}) > 1 and O.orders(feats, dict(tempo=6), now=now, n=6) == g      # the same songs, the same answer


def test_what_you_decided_holds_in_every_one():
    feats = some(12, seed=3)
    apart = [[1, 2], [3, 4], [5, 6]]
    g = O.orders(feats, dict(tempo=6), now=sorted(feats), n=6, places={7: 0, 9: 1}, apart=apart)
    assert len(g["orders"]) > 1
    for x in g["orders"]:
        assert x["order"][:2] == [7, 9]
        near = {frozenset(p) for p in zip(x["order"][:-1], x["order"][1:])}
        assert not near & {frozenset(p) for p in apart}


def test_songs_that_go_one_way_only_have_no_other_order():
    """Each reaches only the next by its tempo: there is that row of them, either way round, and nothing else is offered as if it were as good."""
    feats = crate(*[(100 * 1.07 ** k, 0) for k in range(6)])
    g = O.orders(feats, dict(tempo=4), now=[1, 2, 3, 4, 5, 6], n=6)
    assert {tuple(x["order"]) for x in g["orders"]} <= {(1, 2, 3, 4, 5, 6), (6, 5, 4, 3, 2, 1)} and g["notes"] and "fit" in g["notes"][-1]
    assert any(x["say"] == "the order you have" for x in g["orders"] if x["order"] == [1, 2, 3, 4, 5, 6])


@pytest.mark.parametrize("n", [1, 2, 3, 4])
def test_short_lists(n):
    feats = some(n)
    g = O.orders(feats, dict(tempo=8), now=sorted(feats), n=6)
    assert 1 <= len(g["orders"]) <= 6 and len({tuple(x["order"]) for x in g["orders"]}) == len(g["orders"])
    if n == 1:
        assert g["orders"][0]["fit"] is None and g["orders"][0]["weakest"] is None


def test_it_is_quick():
    for n, most in ((14, 2.5), (60, 20)):
        feats, t = some(n), time.process_time()
        assert len(O.orders(feats, dict(tempo=6), now=sorted(feats))["orders"]) > 1
        assert time.process_time() - t < most


# ------------------------------------------------------------------ what the page asks

def test_the_page_gets_orders_and_its_own_ones_fit(lib):  # noqa: F811
    from digitalcrate.mixtape import web as W
    lib.read(1, 2, 3, 4)
    s = state(4, 1, 3, 2, 6, limits=dict(tempo=8, key=1, mode="meet", bpm=None))
    r = W.orders(dict(state=s))
    p = W.plan(dict(state=s))["plan"]
    assert r["now"]["fit"] == p["fit"] and set(r["now"]) == {"fit", "words", "weakest", "tempos"} and set(r["now"]["words"]) == {"easy", "works", "rough", "off"}
    assert r["orders"][0]["songs"][-1] == 6                                                 # (not read yet: after the others, as suggest has it)
    for x in r["orders"]:
        assert sorted(x["songs"] + x["aside"]) == [1, 2, 3, 4, 6]
        assert W.plan(dict(state=dict(s, songs=x["songs"], aside=x["aside"])))["plan"]["fit"] == x["fit"]        # chosen, it says the same
    one = W.orders(dict(state=s, n=1))["orders"]
    assert len(one) == 1 and one[0]["songs"] == W.suggest(dict(state=s))["state"]["songs"]
    assert W.orders(dict(state=dict(s, songs=[6]))) == dict(orders=[], now=dict(fit=None, words=dict(easy=0, works=0, rough=0, off=0), weakest=None, tempos=[]),
                                                             notes=["there have to be two songs, read, to put in an order"])
    for bad in (0, 13, True, "6", 2.5):
        with pytest.raises(ValueError):
            W.orders(dict(state=s, n=bad))
    assert W.CALLS["POST", "orders"] is W.orders
