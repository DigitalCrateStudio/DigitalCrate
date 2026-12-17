"""Local feel shifts the gate over a Step Slicer's continuously playing layer."""
import numpy as np
import pytest
import soundfile as sf

from digitalcrate import config as C
from digitalcrate.mix import kinds, loops


@pytest.fixture
def layer(monkeypatch, stems_scratch):
    n = 2 * C.SR
    ramp = np.linspace(.1, .4, n, dtype=np.float32)
    y = np.stack([ramp, -ramp])
    monkeypatch.setattr(loops, "skip_layer", lambda *args: (y, 1.))
    p = dict(stem="skip", n=1, res=16, loops=[dict(track=1, bar0=0)], seq=[-1, 0, 0] + [-1] * 13)
    return p, y


@pytest.mark.parametrize("res", [8, 16, 32])
def test_gate_moves_over_layer_and_scales_each_run(layer, res):
    p, y = layer
    p.update(res=res, seq=p["seq"][:res], acc=[0, 1] + [0] * (res - 2), accAmt=100,
             shotSwing=.25, shotDynamics=1, feelSeed=42)
    z = sf.read(loops.skip_render(p, 120))[0].T
    a = round(1.25 * 2 * C.SR / res)
    b = round(3.25 * 2 * C.SR / res)
    assert not z[:, :a].any() and not z[:, b:].any()
    assert z[0, a] > 0 and z[0, b - 1] > 0
    gain = 1.27 * (1 + (2 * 2954947138 / 2**32 - 1) * .15)
    np.testing.assert_allclose(z[:, a + 200:b - 200], y[:, a + 200:b - 200] * gain, atol=1e-6)


def test_early_downbeat_wraps_gate_and_gain_into_silent_pass(layer, tmp_path):
    p, y = layer
    p.update(seq=[0] + [-1] * 15, shotTime=1, shotDynamics=1, feelSeed=1)
    out = tmp_path / "first.wav"
    loops.skip_loop(p, 120, out)
    z = sf.read(out)[0].T
    edge = round((2 * 254826929 / 2**32 - 1) * .012 * C.SR)
    assert z[0, edge - 1] == 0 and z[0, edge] > 0
    gain = 1 + (2 * 533154381 / 2**32 - 1) * .15
    np.testing.assert_allclose(z[:, -100:], y[:, -100:] * gain, atol=1e-6)
    np.testing.assert_allclose(z[:, :100], y[:, :100] * gain, atol=1e-6)


def test_slicer_cache_only_uses_active_feel(layer):
    p, _ = layer
    old = loops.skip_render(p, 120)
    assert loops.skip_render(dict(p, shotTime=0, shotSwing=0, shotDynamics=0, feelSeed=42), 120) == old
    variants = [p, dict(p, shotSwing=.1), dict(p, shotDynamics=.2),
                dict(p, shotTime=.4), dict(p, shotTime=.4, feelSeed=42)]
    assert len({loops.skip_render(q, 120) for q in variants}) == len(variants)


def test_local_offset_clamp_and_velocity_only():
    assert kinds.feel_offset_gain(dict(shotSwing=.4), 1, .1, .03) == pytest.approx((.045, 1))
    assert kinds.feel_offset_gain(dict(shotTime=1), 0, .1, -.05) == pytest.approx((-.045, 1))
    assert kinds.feel_offset_gain(dict(shotDynamics=1), 1, .1, .05)[0] == .05


def test_chopper_cache_includes_local_feel_without_rebuilding_material(layer, tmp_path, monkeypatch):
    from digitalcrate.mix import vchop
    from test_part_parity import CHOP
    src = tmp_path / "vocal.wav"
    sf.write(src, layer[1].T, C.SR, subtype="FLOAT")
    monkeypatch.setattr(vchop, "material", lambda *args: dict(file=src, bits=[], hop=.01, f0=[], sig="sample"))
    old = loops.skip_render(CHOP, 120)
    assert loops.skip_render(dict(CHOP, shotSwing=0, shotTime=0, feelSeed=10), 120) == old
    edited = loops.skip_render(dict(CHOP, shotTime=1, feelSeed=42), 120)
    assert edited != old
