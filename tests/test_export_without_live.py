"""The export dialog's preview on a Mac without Ableton Live: it says so, instead of promising devices and editable racks
that cannot be made (as on GitHub's Macs, which have no Live)."""
import pytest

from digitalcrate import als
from digitalcrate.mix import live_export

RACK = dict(stem="rack", pads=[dict(sample="kick.wav", steps=[0])], n=1)


@pytest.fixture
def no_live(monkeypatch):
    def gone(*a, **kw):
        raise FileNotFoundError("Ableton Live isn't installed in /Applications")
    for name in ("template", "device", "devices_ok", "drums_ok", "groove_template", "_rack_template", "_group_template"):
        monkeypatch.setattr(als, name, gone)


def test_the_preview_says_live_is_not_there(no_live, monkeypatch):
    monkeypatch.setattr(live_export, "library", lambda *a, **kw: {})
    sec = dict(label="A", order=["a"], roles=dict(a="rack"), slots=dict(a=RACK))
    r = live_export.export("None", 100, "C", [sec], preview=True, effects="live", racks="midi", names=dict(a="Kit"))
    assert r["effects"] == "dry" and "isn't installed" in r["warnings"][0]
    assert r["audioChoices"] == []                                        # (no rack to keep as MIDI: they are audio)
    assert [t["name"] for t in r["tracks"]] == ["Kit"] and any("isn't installed" in d for d in r["tracks"][0]["details"])
