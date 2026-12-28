"""The delay's echoes always die away (mixfx.echo_q): the low-pass in their loop lifts some pitches a little, and at a long feedback they grew."""
import numpy as np
import pytest
from scipy.signal import lfilter

from digitalcrate import mixfx

SR = 44100
F = np.linspace(20, 20000, 40000)


def lift(feedback, sr=SR, q=None):
    """The most of an echo the next one has, at any pitch."""
    b, a = mixfx.biquad("lowpass", sr, 4500, q=mixfx.echo_q(feedback) if q is None else q)
    z = np.exp(-2j * np.pi * F / sr)
    return feedback * float(np.abs((b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)).max())


def rung(feedback, bpm, note, secs, q=None):
    """The loudest of each echo of one short noise, for so many seconds."""
    step = int(round(mixfx.delay_seconds(note, bpm) * SR))
    b, a = mixfx.biquad("lowpass", SR, 4500, q=mixfx.echo_q(feedback) if q is None else q)
    x, zi, out = np.zeros(step), np.zeros(2), []
    x[:2000] = np.random.default_rng(1).standard_normal(2000)[:step]
    for _ in range(int(secs * SR / step)):
        x, zi = lfilter(b / a[0], a / a[0], x, zi=zi)
        out.append(np.sqrt((x ** 2).mean()))
        x = feedback * x
    return np.array(out)


def test_nothing_changes_up_to_77_percent(monkeypatch):
    """The filter's default Q, and a render the same to the bit; past that another one."""
    feedbacks = (0.0, 0.35, 0.7, 0.77, 0.85)
    assert all(mixfx.echo_q(v) == mixfx.DEFAULT_Q_DB for v in np.arange(0, 0.7701, 0.01))
    x = np.random.default_rng(2).standard_normal((2, 2 * SR)).astype(np.float32) * 0.1
    made = lambda: [mixfx.channel(x, SR, 120, dict(delay=dict(note="1/8", feedback=v, amount=0.4))) for v in feedbacks]  # noqa: E731
    now = made()
    monkeypatch.setattr(mixfx, "echo_q", lambda v: mixfx.DEFAULT_Q_DB)
    assert [np.array_equal(a, b) for a, b in zip(now, made())] == [True, True, True, True, False]


def test_no_pitch_comes_back_as_loud():
    assert lift(0.9, q=mixfx.DEFAULT_Q_DB) > 1.12            # (as it was)
    for sr in (44100, 48000, 96000):
        assert max(lift(v, sr) for v in np.arange(0.3, 0.901, 0.01)) < mixfx.ECHO_MOST + 1e-4
    q = [mixfx.echo_q(v) for v in np.arange(0.76, 0.9001, 0.002)]
    assert max(np.abs(np.diff(q))) < 0.1 and all(a >= b for a, b in zip(q[:-1], q[1:]))                  # (it gives way gradually)


@pytest.mark.parametrize("bpm, note", [(70, "1/4"), (120, "1/8"), (128, "3/16"), (174, "1/16")])
@pytest.mark.parametrize("feedback", [0.8, 0.85, 0.9])
def test_a_long_echo_always_fades(feedback, bpm, note):
    e = rung(feedback, bpm, note, 120)
    a = 20 * np.log10(e + 1e-30)
    k = len(a) // 6
    assert all(x > y for x, y in zip(a[::k][:-1], a[::k][1:])) and a[-1] < a[0] - 0.2 * len(a)           # (at least 0.2 dB from each to the next)


def test_as_it_was_it_grew():
    e = rung(0.9, 120, "1/8", 60, q=mixfx.DEFAULT_Q_DB)
    assert e[-1] > 1000 * e[0]


def test_it_never_grows_on_the_way_from_one_feedback_to_another():
    """The page eases feedback and filter at one pace: at every step of the way no pitch comes back at more than either end lets it."""
    p, most = np.linspace(0, 1, 100), mixfx.ECHO_MOST + 1e-4
    for a, b in ((0.35, 0.9), (0.9, 0.35), (0.76, 0.9), (0.9, 0.78), (0.0, 0.9)):
        qa, qb = mixfx.echo_q(a), mixfx.echo_q(b)
        assert max(lift(a + (b - a) * x, q=qa + (qb - qa) * x) for x in p[::11]) < most


def test_no_echo_grows_on_the_way_from_one_feedback_to_another():
    """The page eases the feedback and the filter at the same pace, so on the way they are a mix of two settings: none of those grows either."""
    def most(fb, q):
        s = 10 ** (q / 10)
        return fb * (s / np.sqrt(s - 0.25) if s > 0.5 else 1.0)
    at = [(f, mixfx.echo_q(f)) for f in np.linspace(0, 0.95, 96)]
    assert max(most(f * w + g * (1 - w), q * w + r * (1 - w)) for f, q in at for g, r in at for w in np.linspace(0, 1, 11)) < 0.9701
