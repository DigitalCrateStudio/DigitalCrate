"""Phase 4 of docs/plans/component-library.md on the server: a one-shot's Generate feel (its accents) renders as the
mixer plays it (loops.shot_feel, shot_vel: a chopper's levels), is in the render's cache name and the strip's signature
only when set, and a one-shot without it renders and is named as before."""
import numpy as np
import soundfile as sf

from test_kind_pins import BPM, lib  # noqa: F401  (its fixture: a scratch library with a sung note)


def _shot(**kw):
    return dict(dict(stem="oneshot", sample="Vox/note.wav", steps=[0, 8], n=1, every=1, trim=[0.05, 0.9]), **kw)


def _read(f):
    y, _ = sf.read(str(f), dtype="float32", always_2d=True)
    return y


def test_a_one_shots_accents_play_louder_and_the_rest_softer(lib, tmp_path):
    stems, _ = lib
    plain = tmp_path / "a.wav"
    stems.oneshot_loop(_shot(), BPM, None, plain)
    y0 = _read(plain)
    for acc, amt, k in (([1] * 16, None, 1.135), ([0] * 16, None, 0.7), ([1] * 16, 100, 1.27), ([0] * 16, 0, 1.0)):
        f = tmp_path / f"{k}.wav"
        stems.oneshot_loop(_shot(acc=acc, **({} if amt is None else dict(accAmt=amt))), BPM, None, f)
        assert np.allclose(_read(f), y0 * k, atol=2e-6), k   # (every hit at its accent's level: the same as a chopper's)
    # one hit accented, the other not: each at its own level (a lone hit: the loop is that hit, scaled)
    acc = [0] * 16
    acc[8] = 1
    for steps, k in (([0], 0.7), ([8], 1.135)):
        a, b = tmp_path / f"p{k}.wav", tmp_path / f"q{k}.wav"
        stems.oneshot_loop(_shot(steps=steps), BPM, None, a)
        stems.oneshot_loop(_shot(steps=steps, acc=acc), BPM, None, b)
        assert np.allclose(_read(b), _read(a) * k, atol=2e-6), steps


def test_a_feel_of_another_length_plays_flat(lib, tmp_path):
    """A cycle whose length changed since its Generate plays its hits flat, as the page's osVel does."""
    stems, _ = lib
    assert stems.shot_feel(_shot(acc=[1] * 16)) == {"acc": [1] * 16}
    assert stems.shot_feel(_shot(acc=[1] * 16, accAmt=80)) == {"acc": [1] * 16, "accAmt": 80.0}
    assert stems.shot_feel(_shot(acc=[1] * 16, n=2)) == {}
    assert stems.shot_feel(_shot()) == {} and stems.shot_feel(_shot(accAmt=80)) == {}
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    stems.oneshot_loop(_shot(n=2), BPM, None, a)
    stems.oneshot_loop(_shot(n=2, acc=[1] * 16), BPM, None, b)
    assert np.array_equal(_read(a), _read(b))


def test_the_feel_names_the_render_and_the_strip_only_when_set(lib):
    stems, _ = lib
    from digitalcrate.mix import strip
    plain = stems.shot_render(_shot(), BPM, None)
    assert stems.shot_render(_shot(accAmt=80), BPM, None) == plain          # (an Accent without accents: the same audio)
    acc = stems.shot_render(_shot(acc=[1, 0] * 8), BPM, None)
    assert acc != plain and stems.shot_render(_shot(acc=[1, 0] * 8, accAmt=80), BPM, None) not in (plain, acc)
    assert strip.part_sig(_shot()) != strip.part_sig(_shot(acc=[1, 0] * 8))
    assert strip.part_sig(_shot(acc=[1, 0] * 8)) != strip.part_sig(_shot(acc=[1, 0] * 8, accAmt=80))
    assert strip.part_sig(_shot(acc=[1, 0] * 8)) == strip.part_sig(_shot(acc=[1, 0] * 8, accAmt=50))
