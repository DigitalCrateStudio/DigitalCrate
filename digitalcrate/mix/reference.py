"""Optional stereo listening references, one independent WAV per exported snapshot."""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from .. import config as C
from .. import mixfx
from . import align, loops
from .common import load_audio
from .core import DRUM_ROLES, rvb_res
from .kinds import RACK, SCHOP, SLICERS, role_kind
from .schop import lane_passes, schop_loop


def _channel(y, part, bpm, reverb, export_fx, make_ir):
    fx = export_fx(part)
    if fx.get("eq_on") is False:
        fx.pop("eq", None)
        fx.pop("eq8", None)
    amount = max(0., min(1., float(part.get("harm") or 0)))
    if amount:
        # Use the mixer's insert order and level compensation for the legacy chain too.
        fx.setdefault("fxOrder", list(mixfx.FX_ORDER))
        fx["harm"] = dict(amount=amount, kind="oct" if part.get("hk") == "oct" else "drive",
                          up=bool(part.get("hup")))
    if not amount and not any(mixfx.in_use(fx).values()):
        return y
    ir = None
    if fx.get("send"):
        kind, decay, pre, _ = rvb_res(fx.get("rvb"), reverb.get("type"), reverb.get("decay"))
        ir = make_ir(kind, decay, C.SR, extra=pre)
    return mixfx.channel(y, C.SR, bpm, fx, ir)


def write_references(parts, sections, sources, bpm, key, profiles, bars, mode, reverb, glue, master,
                     audio_passes, audio_start, *, export_fx, make_ir):
    """Mix the export's chosen media, rendering editable instruments only to scratch space.

    Keys in sources identify surviving clips. A None path means the set has MIDI for that clip.
    Preserve float headroom and cut at the snapshot boundary without normalizing.
    """
    frames = round(bars * 4 * 60 / bpm * C.SR)
    files = []
    with TemporaryDirectory(dir=parts) as scratch:
        tmp = Path(scratch)
        for si, sec in enumerate(sections):
            slots = sec.get("slots") or {}
            solo = any(p and p.get("solo") for p in slots.values())
            mix = np.zeros((2, frames), np.float32)
            drums = np.zeros_like(mix)
            drum_key = np.zeros(frames, np.float32)
            roles = sec.get("roles") or {}

            def role(sid):
                return roles.get(sid) or slots[sid].get("stem") or sid

            audible = [sid for sid, p in slots.items() if p and (si, sid) in sources
                       and not p.get("mute") and (not solo or p.get("solo"))]
            # Resolve drum keys before any bass, regardless of mixer track order.
            for sid in sorted(audible, key=lambda i: role(i) != "drums"):
                part = slots[sid]
                stem = role(sid)
                path = sources[si, sid]
                if path is None:
                    path = tmp / "instrument.wav"
                    kind = role_kind(stem, part)
                    opts = dict(groove=profiles[si], passes=audio_passes, pass_offset=audio_start - 1)
                    if kind == RACK:
                        loops.rack_loop(part, bpm, path, **opts)
                    elif kind in SLICERS:
                        loops.skip_loop(part, bpm, path, key=key, **opts)
                    elif kind == SCHOP:
                        schop_loop(part, bpm, path, **({} if lane_passes(part) == 1 else dict(passes=audio_passes, pass_offset=audio_start - 1)))
                    else:
                        raise ValueError(f"Missing reference audio for {sid}")
                y, _ = load_audio(path, C.SR)
                if not y.shape[1]:
                    raise ValueError(f"Empty reference audio for {sid}")
                if mode == "live":
                    if stem == "bass" and isinstance(part.get("align"), dict):
                        y = align.apply(y, C.SR, part["align"])
                    y = _channel(y, part, bpm, reverb or {}, export_fx, make_ir)
                if y.shape[1] < frames:
                    y = np.tile(y, (1, (frames + y.shape[1] - 1) // y.shape[1]))
                y = y[:, :frames] * (10 ** (float(part.get("db") or 0) / 20))
                if stem == "drums":
                    drum_key += y.mean(axis=0)
                if stem == "bass" and mode != "dry":
                    d = (sec.get("duck") or {}).get(sid) or {}
                    if d.get("on") is not False and np.any(drum_key):
                        y = mixfx.duck(y, drum_key, C.SR, d.get("db"))
                if stem in DRUM_ROLES or stem == "rack":
                    drums += y
                else:
                    mix += y
            if mode != "dry" and glue and np.any(drums):
                drums = mixfx.compressor(drums, C.SR, **mixfx.GLUE)[0]
            mix += drums
            if mode != "dry" and master:
                mix = mixfx.master(mix, C.SR)
            name = f"Reference {si + 1:02d}.wav"
            sf.write(tmp / name, mix.T, C.SR, subtype="FLOAT")
            files.append(name)
        for name in files:
            (tmp / name).replace(parts / name)
    return dict(files=files, bars=bars, mode=mode,
                note="Independent snapshots without transitions, Spatial FX, Warble or Live clip envelopes. "
                     "Only drums-to-bass ducking is modeled. Dry bypasses bus processing. "
                     "Float WAVs retain headroom and end at the section boundary.")
