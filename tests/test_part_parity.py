"""Dry one-shot and Vocal Chopper decisions across playback, bounce and Live."""
import gzip
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pytest
import soundfile as sf

from digitalcrate.mix import live_export, loops, vchop

STATIC = Path(__file__).resolve().parents[1] / "digitalcrate/static"
SR = 44100
PROFILE = [.2, 0, .1, 0, -.2, .2, 0, 0, .25] + [0] * 7
# End time and left-channel level. At 20 ms into chop 2 the three reads
# (forward, reversed note, reversed whole chop) all have different levels.
SIGNAL = [(.25, .125), (.5, .25), (.6, .3125), (.75, .375), (1, .5)]
SHOT = dict(stem="oneshot", n=1, sample="signal.wav", steps=[0, 8], trim=[.25, .75],
            back=True, off=12, gate={"8": .5}, vel={"8": .5})
CHOP = dict(stem="skip", n=1, res=16, loops=[dict(track=1, bar0=0, n=1)],
            seq=[0, 0, -1, -1, 1, -1, -1, -1, 0] + [-1] * 7,
            cond=[None] * 4 + [dict(fx="reverse")] + [None] * 3 + [dict(ab=[2, 2])] + [None] * 7,
            autotune=False, handChops=True, chops=[[0, .5], [.5, 1]], **{"from": "vocals"})


# Absolute step, length in steps, chop index, reverse. On the first pass
# the A:B condition at step 8 misses and the other chop takes its place.
RUNS = [(0, 2, 0, False), (4, 1, 1, True), (8, 1, 1, False),
        (16, 2, 0, False), (20, 1, 1, True), (24, 1, 0, False)]


def check_runs(runs, bpm, rate, vocal, browser, enabled=False):
    step = 15 / bpm

    def time(k):
        return (k + (PROFILE[k % 16] if enabled else 0)) * step

    if vocal:
        # Both players reverse the note window. Reading the full tail gives .5.
        expected = [(time(k), time(k + length),
                     .375 if reverse else (.3125 if j else .125))
                    for k, length, j, reverse in RUNS]
    else:
        expected = [(time(k), time(k) + duration, level)
                    for k, duration, level in [(0, .25, .375), (8, .125, .1875)]]
        if browser:
            expected += [(a + 16 * step, b + 16 * step, v) for a, b, v in expected]
    for run, (start, end, value) in zip(runs, expected, strict=True):
        a, left, right, b = run
        assert abs(a - round(start * rate)) <= 1, run
        if not vocal and not browser:
            # LINE reaches zero on the last frame. The half gate truncates
            # 5512.5 frames to 5512 before the fade, independently of onset.
            length = 11025 if start == time(0) else 5512
            assert b == round(start * rate) + length - 1, run
        else:
            assert abs(b - round(end * rate)) <= 1, run
        assert (left, right) == pytest.approx((value, -value), abs=1e-5)


@pytest.fixture
def signal(tmp_path, monkeypatch, stems_scratch):
    path = tmp_path / SHOT["sample"]
    y = np.empty(SR, dtype=np.float32)
    start = 0
    for end, level in SIGNAL:
        stop = round(end * SR)
        y[start:stop] = level
        start = stop
    sf.write(path, np.column_stack((y, -y)), SR, subtype="FLOAT")
    monkeypatch.setattr(loops, "shot_source", lambda sample, key, bpm: path)
    meta = dict(file=str(path), bits=[], hop=.01, f0=[], sig="synthetic")
    monkeypatch.setattr(vchop, "material", lambda *args: meta)
    return path


def render(root, bpm, enabled=False):
    timing = {"hitGroove": PROFILE} if enabled else {}
    shot, chop = root / "shot.wav", root / "chop.wav"
    assert loops.oneshot_loop(dict(SHOT, **timing), bpm, "C", shot) == 4
    assert vchop.vchop_loop(dict(CHOP, **timing), bpm, chop, key="C") == 8
    return [sf.read(f, dtype="float32")[0] for f in (shot, chop)]


@pytest.mark.parametrize("bpm", [100, 97.3])
@pytest.mark.parametrize("enabled", [False, True])
def test_dry_bounce(signal, bpm, enabled):
    shot, chop = render(signal.parent, bpm, enabled)
    bar = round(240 / bpm * SR)
    assert (len(shot), len(chop)) == (bar, 2 * bar)
    plan = vchop.chop_plan(CHOP, bpm, key="C")
    assert [(h["k"] * 16 + h["s0"], h["L"], h["j"], (h["fx"] or {}).get("fx") == "reverse")
            for h in plan["hits"]] == RUNS
    for vocal, audio in enumerate((shot, chop)):
        edges = np.flatnonzero(np.diff(audio[:, 0] != 0, prepend=False, append=False))
        runs = [(a, *audio[a + SR // 50], b) for a, b in edges.reshape(-1, 2)]
        check_runs(runs, bpm, SR, vocal, browser=False, enabled=enabled)


@pytest.mark.parametrize("duration", [3000, 9000, 12000])
@pytest.mark.parametrize("bend", [None, [3, -2], [-3, 2]])
def test_reverse_window_precedes_wheel(duration, bend):
    """A prepared chop may be longer or shorter than the note. Bend only the selected audio."""
    x = np.linspace(-.75, .75, 9000, dtype=np.float32)
    source = np.stack((x, x ** 2))
    options = dict(bend=bend, steps=duration // 2, glide=.01)
    window = source[:, :duration][:, ::-1].copy()
    expected = vchop.hit_audio(window, duration, None, **options)
    actual = vchop.hit_audio(source, duration, {"fx": "reverse"}, **options)
    np.testing.assert_array_equal(actual, expected)


def export(root, bpm, mode, enabled):
    from digitalcrate import als
    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("Live's installed set template is required")
    section = dict(label="Parts", order=["s", "v"], slots=dict(s=SHOT, v=CHOP))
    path = root / f"{mode}.als"
    live_export.export(mode, bpm, "C", [section], bars=2, layout="both", effects="dry",
                       slicers=mode, to=path, reveal=False, extras=(), groove="fixture", groove_hits=enabled)
    assert "hitGroove" not in SHOT and "hitGroove" not in CHOP
    with gzip.open(path) as f:
        return ET.parse(f).find("LiveSet/Tracks")


@pytest.mark.parametrize("bpm", [100, 97.3])
@pytest.mark.parametrize("enabled", [False, True])
def test_live_parts(signal, bpm, enabled, monkeypatch):
    monkeypatch.setattr(live_export, "target", lambda state, lib: {
        "prof": PROFILE, "label": "fixture", "from": "fixture"})
    root = signal.parent
    shot, chop = render(root, bpm, enabled)
    tracks = export(root, bpm, "audio", enabled)
    shot_track, chop_track = tracks.findall("AudioTrack")
    check_audio(root, shot_track, shot, 4)
    check_audio(root, chop_track, chop, 8)
    editable = export(root, bpm, "chops", enabled)
    shot_track, = editable.findall("AudioTrack")
    check_audio(root, shot_track, shot, 4)
    track, = editable.findall("MidiTrack")
    pads = {}
    for branch in track.find(".//DrumGroupDevice/Branches"):
        key = 128 - int(branch.find("BranchInfo/ReceivingNote").get("Value"))
        device = branch.find(".//OriginalSimpler")
        part = device.find(".//MultiSamplePart")
        start = int(part.find("SampleStart").get("Value"))
        end = int(part.find("SampleEnd").get("Value")) + 1
        reverse = device.find("Player/Reverse/Manual").get("Value") == "true"
        media = root / part.find("SampleRef/FileRef/RelativePath").get("Value")
        np.testing.assert_array_equal(sf.read(media)[0], sf.read(signal)[0])
        pads[key] = (start, end, reverse)
    assert pads == {60: (0, SR // 2, False), 61: (SR // 2, SR, False),
                    62: (SR // 2, SR, True)}
    for clip in clips(track, "MidiClip", 8):
        notes = []
        for lane in clip.iter("KeyTrack"):
            key = int(lane.find("MidiKey").get("Value"))
            for note in lane.iter("MidiNoteEvent"):
                assert note.get("IsEnabled", "true") == "true"
                assert float(note.get("Probability", 1)) == 1
                assert int(note.get("Velocity")) == 100
                notes.append((float(note.get("Time")), key, float(note.get("Duration"))))
        # Live leaves 2% of each run clear before the next note.
        if enabled:
            assert sorted(notes) == [(.05, 60, .4655), (.95, 62, .343), (2.0625, 61, .18375),
                                     (4.05, 60, .4655), (4.95, 62, .343), (6.0625, 60, .18375)]
        else:
            assert sorted(notes) == [(0, 60, .49), (1, 62, .245), (2, 61, .245),
                                     (4, 60, .49), (5, 62, .245), (6, 60, .245)]


def clips(track, kind, beats):
    seq = track.find("DeviceChain/MainSequencer")
    session, = seq.findall(f"ClipSlotList/*/ClipSlot/Value/{kind}")
    arrangement, = seq.findall(f"*/ArrangerAutomation/Events/{kind}")
    assert float(arrangement.find("CurrentStart").get("Value")) == 0
    assert float(arrangement.find("CurrentEnd").get("Value")) == 8
    for clip in (session, arrangement):
        assert clip.find("Disabled").get("Value") == "false"
        assert clip.find("Loop/LoopOn").get("Value") == "true"
        assert float(clip.find("Loop/LoopStart").get("Value")) == 0
        assert float(clip.find("Loop/LoopEnd").get("Value")) == beats
        yield clip


def check_audio(root, track, expected, beats):
    for clip in clips(track, "AudioClip", beats):
        path = root / clip.find("SampleRef/FileRef/RelativePath").get("Value")
        audio, rate = sf.read(path, dtype="float32")
        assert rate == SR
        np.testing.assert_array_equal(audio, expected)


PLAYER = r"""
async ({p, bpm, rate, vocal, signal, enabled, profile}) => {
  const bar=240/bpm, MX={on:true,t0:.1,slots:{p},order:['p']}, barLenM=()=>bar;
  MX.grooveHits=enabled; MX.info={groove:{prof:profile}};
  window.AC=new OfflineAudioContext(2,Math.ceil((.1+2*bar)*rate),rate);
  const buf=AC.createBuffer(2,rate,rate);
  let from=0;
  for(const [end,level] of signal){
    const to=Math.round(end*rate);
    buf.getChannelData(0).fill(level,from,to);
    buf.getChannelData(1).fill(-level,from,to);
    from=to;
  }
  p._c={in:AC.destination};
  const voices=MASHUP.voice(), TR={P:{},semis:x=>x,prAt:()=>0};
  const isOS=()=>true, rackTick=()=>{}, skipTick=()=>{};
  // (Explore with no idea chosen: the clock plays the track's own pattern)
  const explore={tick(){},heard:(id,p)=>p,turn:()=>null,held:(p,v)=>v};
  // ONE_SHOT_PLAYER
  if(vocal){
    p._vm={buf,dur:1,hop:.01,bits:[],f0:[],key:'signal'};
    const vc=MASHUP.chopper({MX,heard:(id,p)=>p,voices,TR,barLenM,skKey:()=>'C',isSk:()=>true,skFrom:f=>f,
      skTrack:SLICETUNE.trackOf,skCond:p=>p.cond,L:document});
    for(let now=0;now<2*bar-.2;now+=.05)vc.vcTick('p',p,now);
  }else{
    p.buf=buf;
    let clock=0;
    Object.defineProperty(AC,'currentTime',{get:()=>clock,configurable:true});
    for(;clock<2*bar-.2;clock+=.05)osTick();
    delete AC.currentTime;
  }
  const audio=await AC.startRendering(), x=audio.getChannelData(0), y=audio.getChannelData(1);
  const runs=[];
  for(let i=1;i<x.length;i++){
    if(x[i]&&!x[i-1])runs.push([i-Math.round(.1*rate),x[i+rate/50],y[i+rate/50]]);
    if(!x[i]&&x[i-1])runs.at(-1).push(i-Math.round(.1*rate));
  }
  return {runs,log:(p._vlog||[]).map(e=>[e.step,e.j])};
}
"""


@pytest.mark.ui
@pytest.mark.parametrize("enabled", [False, True])
def test_browser_parts(enabled):
    from playwright.sync_api import sync_playwright

    # The one-shot scheduler is local to the Studio closure.
    studio = (STATIC / "studio.js").read_text()
    start = studio.index(" const osTrim=")
    player = PLAYER.replace("// ONE_SHOT_PLAYER", studio[start:studio.index(" function play(on)", start)])
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("DC_TEST_BROWSER"))
        try:
            page = browser.new_page()
            for script in ("mx-voice.js", "slicetune.js", "mx-chopper.js"):
                page.add_script_tag(path=str(STATIC / script))
            for bpm in (100, 97.3):
                for rate in (44100, 48000):
                    for vocal, part in enumerate((SHOT, CHOP)):
                        args = dict(p=part, bpm=bpm, rate=rate, vocal=vocal, signal=SIGNAL,
                                    enabled=enabled, profile=PROFILE)
                        got = page.evaluate(player, args)
                        check_runs(got["runs"], bpm, rate, vocal, browser=True, enabled=enabled)
                        if vocal:
                            assert got["log"] == [[k, j] for k, _, j, _ in RUNS]
        finally:
            browser.close()


@pytest.mark.parametrize("part", [SHOT, CHOP], ids=["shot", "chopper"])
def test_hit_groove_cache_and_strip(signal, part):
    from digitalcrate.mix import strip

    render_part = loops.shot_render if part is SHOT else loops.skip_render
    legacy = render_part(part, 100, key="C")
    assert render_part(dict(part, hitGroove=[0] * 16), 100, key="C") == legacy
    grooved = dict(part, hitGroove=PROFILE)
    other = dict(part, hitGroove=[0, .2] * 8)
    path = render_part(grooved, 100, key="C")
    assert path != legacy and path != render_part(other, 100, key="C")
    assert path.read_bytes() != legacy.read_bytes()
    assert strip.same_audio(grooved, dict(grooved))
    assert not strip.same_audio(grooved, part)
    assert not strip.same_audio(grooved, other)


@pytest.mark.parametrize("res,step,beat", [(8, 2, .95), (16, 4, .95), (32, 11, 1.4)])
def test_chopper_subdivisions(signal, res, step, beat):
    seq = [-1] * res
    seq[step] = 0
    part = dict(CHOP, res=res, seq=seq, cond=None, hitGroove=PROFILE)
    hit, = vchop.chop_plan(part, 100)["hits"]
    assert hit["startBeat"] == pytest.approx(beat)
    assert hit["endBeat"] > hit["startBeat"]


def test_early_downbeat_and_late_last_step(signal):
    profile = [-.2] + [0] * 14 + [.25]
    shot = dict(SHOT, hitGroove=profile, steps=[0], gate={"0": .25})
    chop = dict(CHOP, hitGroove=profile, seq=[0] + [-1] * 14 + [1], cond=None)
    path = signal.parent / "wrap.wav"
    loops.oneshot_loop(shot, 100, "C", path)
    y, _ = sf.read(path)
    assert y[-882, 0] > .3 and y[0, 0] > .3
    assert not y[int(.05 * SR):int(2.36 * SR)].any()
    vchop.vchop_loop(chop, 100, path)
    y, _ = sf.read(path)
    # Step 15 enters 37.5 ms late and yields to step zero 30 ms early.
    assert y[round(2.27 * SR), 0] == 0
    assert y[round(2.31 * SR), 0] == pytest.approx(.3125)
    assert y[-882, 0] == pytest.approx(.125)
    assert y[0, 0] == pytest.approx(.125)


def test_held_pad_ends_at_shifted_retrigger(signal, monkeypatch):
    monkeypatch.setattr(loops, "held_loop", lambda *args: (100, 20000, 200))
    part = dict(SHOT, stem="pad", steps=[0, 4], hold=True, off=0, trim=None,
                back=False, vel={"4": .5}, hitGroove=PROFILE)
    path = signal.parent / "held.wav"
    loops.oneshot_loop(part, 100, "C", path)
    y, _ = sf.read(path)
    for edge in (.03, .57):
        i = round(edge * SR)
        assert y[i, 0] == 0
        assert min(y[i - 441, 0], y[i + 441, 0]) > .05


@pytest.mark.parametrize("layout", ["session", "arrangement", "both", "strip"])
def test_live_preview_matches_written_report(signal, layout):
    from digitalcrate import als
    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("Live's installed set template is required")
    sections = [dict(label=label, order=["s", "v"], slots=dict(s=SHOT, v=CHOP)) for label in ("A", "B")]
    root = signal.parent / "preview"
    options = dict(layout=layout, effects="dry", to=root / "Parts.als", reveal=False, extras=())
    preview = live_export.export("Parts", 100, "C", sections, preview=True, **options)
    assert not root.exists()
    assert {t["id"] for t in preview["tracks"]} == {"s", "v"}
    assert all(len(t["details"]) == 1 for t in preview["tracks"])
    written = live_export.export("Parts", 100, "C", sections, **options)
    assert written["fidelity"] == preview
    assert (root / "Parts.als").exists()


@pytest.mark.parametrize("form", [list, dict])
def test_slicer_preview_conditions(form):
    cond = dict(w=.5, ab=[1, 3])
    p = dict(n=1, res=16, loops=[dict(track=1)], seq=[0],
             cond=[cond] if form is list else {"0": cond})
    issues = live_export._clip_limits(p, live_export.role_kind("skip", p), "midi", "chops", None, 16, None, None)
    assert "independently" in issues[0]
    assert "mid-cycle" in issues[1]


@pytest.mark.parametrize("layout", ["session", "arrangement", "both", "strip"])
@pytest.mark.parametrize("passes", [None, 3])
def test_print_one_chopper_keep_other_editable(signal, layout, passes):
    from digitalcrate import als
    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("Live's installed set template is required")
    sections = [dict(label=label, order=["v1", "v2"], slots=dict(v1=CHOP, v2=CHOP)) for label in ("A", "B")]
    root = signal.parent / "selective"
    path = root / "Parts.als"
    options = dict(layout=layout, effects="dry", to=path, reveal=False, extras=(),
                   slicers="chops", audio_tracks=["v1"], audio_passes=passes, names=dict(v1="Printed", v2="Editable"))
    preview = live_export.export("Parts", 100, "C", sections, preview=True, **options)
    assert not root.exists()
    assert [(c["id"], c["audio"]) for c in preview["audioChoices"]] == [("v1", True), ("v2", False)]
    written = live_export.export("Parts", 100, "C", sections, **options)
    assert written["fidelity"] == preview
    assert written["slicers"]["form"] == "mixed"
    with gzip.open(path) as f:
        tracks = ET.parse(f).find("LiveSet/Tracks")
    audio, midi = tracks.find("AudioTrack"), tracks.find("MidiTrack")
    assert "Printed" in audio.find("Name/EffectiveName").get("Value")
    assert "Editable" in midi.find("Name/EffectiveName").get("Value")
    assert list(midi.iter("MidiNoteEvent"))
    expected = root / "expected.wav"
    vchop.vchop_loop(CHOP, 100, expected, key="C")
    reference = sf.read(expected)[0]
    if passes:
        reference = np.concatenate([reference, reference[:len(reference) // 2]])
    assert preview["audioPasses"] == passes
    assert all(p["autoPasses"] == 2 and p["loopBars"] == (passes or 2) for p in preview["patterns"])
    assert ("2-pass Auto cycle" in str(preview["tracks"])) == bool(passes)
    assert all(float(c.find("Loop/LoopEnd").get("Value")) == 8 for c in midi.iter("MidiClip"))
    clips = list(audio.iter("AudioClip"))
    assert len(clips) >= 2
    for clip in clips:
        ref = root / clip.find("SampleRef/FileRef/RelativePath").get("Value")
        assert float(clip.find("Loop/LoopEnd").get("Value")) == (passes or 2) * 4
        np.testing.assert_array_equal(sf.read(ref)[0], reference)


@pytest.mark.parametrize("count", [0, -1, True, 1.5, "3", 9])
def test_bad_audio_pass_count_does_not_create_files(tmp_path, count):
    path = tmp_path / "bad" / "bad.als"
    with pytest.raises(ValueError, match="passes"):
        live_export.export("bad", 100, "C", [], to=path, audio_passes=count, reveal=False)
    assert not path.parent.exists()


def test_chopper_pass_range_rebases_wav_and_midi(signal):
    from digitalcrate import als
    try:
        als.template()
    except FileNotFoundError:
        pytest.skip("Live's installed set template is required")
    p = dict(CHOP, cond={"8": {"ab": [2, 3]}})
    sec = dict(order=["v"], slots=dict(v=p), label="A")
    path = signal.parent / "Range.als"
    opts = dict(to=path, audio_start=5, audio_passes=4, bars=2, effects="dry", reveal=False, layout="both")
    expected = signal.parent / "full.wav"
    vchop.vchop_loop(p, 100, expected, key="C", passes=8)
    full = sf.read(expected)[0]
    assert not np.array_equal(full[:len(full)//2], full[len(full)//2:])
    for midi in (False, True):
        r = live_export.export("Range", 100, "C", [sec], fixed_midi=midi,
                               slicers="chops" if midi else "audio", **opts)
        assert r["fidelity"]["audioStart"] == 5
        with gzip.open(path) as f:
            tracks = ET.parse(f).find("LiveSet/Tracks")
        if midi:
            track = tracks.find("MidiTrack")
            for clip in clips(track, "MidiClip", 16):
                lane = next(k for k in clip.iter("KeyTrack") if k.find("MidiKey").get("Value") == "60")
                times = [float(note.get("Time")) for note in lane.iter("MidiNoteEvent")]
                # The selected first chop wins at step 8 on passes 5 and 8.
                assert sorted(t for t in times if t % 4 == 2) == [2, 14]
        else:
            for clip in clips(tracks.find("AudioTrack"), "AudioClip", 16):
                ref = path.parent / clip.find("SampleRef/FileRef/RelativePath").get("Value")
                np.testing.assert_array_equal(sf.read(ref)[0], full[len(full)//2:])


@pytest.mark.parametrize("start", [0, -1, 33, 1.5, True, "5"])
def test_invalid_start_does_not_write(tmp_path, start):
    with pytest.raises(ValueError, match="starting pass"):
        live_export.export("Bad", 100, "C", [], audio_start=start, to=tmp_path / "Bad.als")
    assert not list(tmp_path.iterdir())
