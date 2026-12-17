"""A changed stem bounce must survive each Live layout and its media references."""
import numpy as np
import pytest
import soundfile as sf

from conftest import SR
from test_units import _live_set, _mash_env, als_pointee


@pytest.mark.parametrize("layout", ["session", "arrangement", "both", "strip"])
def test_live_layout_preserves_changed_bounce(tmp_path, monkeypatch, stems_scratch, layout):
    from digitalcrate import conform
    stems, part, _ = _mash_env(stems_scratch, tmp_path, monkeypatch)
    sources, sections = {}, []
    for label, name, level in [("A", "Verse", .12), ("B", "Hook", .31)]:
        source = tmp_path / f"{label}.wav"
        sf.write(source, np.full((round(SR * 2.4), 2), level), SR, subtype="PCM_24")
        sources[source.name] = source
        slot = part("drums", 1, n=1, bounce=source.name)
        sections.append(dict(label=label, name=name, order=["drums"], slots=dict(drums=slot)))

    monkeypatch.setattr(stems.C, "LIB_ROOT", tmp_path)
    row = dict(bars=1, kind="loop", key_from="none", category="Percussion")
    monkeypatch.setattr(conform, "lookup", lambda rel: (row if rel in sources else None, 0))
    path = tmp_path / "Layout.als"
    result = stems.export("Layout", 100, "C", sections, to=path, layout=layout, effects="dry",
                          bars=4, hold=4, trans=[dict(bars=2, layers={})], reveal=False)
    ls = _live_set(path)
    main = ls.find("MainTrack") if ls.find("MainTrack") is not None else ls.find("MasterTrack")
    assert float(main.find("DeviceChain/Mixer/Tempo/Manual").get("Value")) == 100
    ids = [e.get("Id") for e in ls.iter() if als_pointee(e.tag) and e.get("Id")]
    assert len(ids) == len(set(ids))
    assert max(map(int, ids)) < int(ls.find("NextPointeeId").get("Value"))
    assert {e.get("Value") for e in ls.iter("PointeeId")} <= set(ids)
    locators = [(float(e.find("Time").get("Value")), e.find("Name").get("Value")) for e in ls.iter("Locator")]
    expected = [(0, "Verse"), (16, "Hook")]
    if layout == "strip":
        expected = [(0, "Verse"), (16, "Verse › Hook"), (24, "Hook")]
        assert result["strip"]["tracks"] == 1
    assert locators == ([] if layout == "session" else expected)

    def media(clip):
        ref = clip.find("SampleRef/FileRef/RelativePath").get("Value")
        return (path.parent / ref).read_bytes()

    tracks = ls.findall("Tracks/AudioTrack")
    wanted = [source.read_bytes() for source in sources.values()]
    if layout != "arrangement":
        assert [s.find("Name").get("Value") for s in ls.find("Scenes")] == ["Verse", "Hook"]
        for i, sample in enumerate(wanted):
            slots = [t.find("DeviceChain/MainSequencer/ClipSlotList")[i] for t in tracks]
            assert [media(c) for slot in slots for c in slot.iter("AudioClip")] == [sample]
    clips = [c for t in tracks for a in t.iter("ArrangerAutomation") for c in a.iter("AudioClip")]
    assert [media(c) for c in sorted(clips, key=lambda c: float(c.get("Time")))] == ([] if layout == "session" else wanted)
