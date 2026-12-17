"""Changing a bounced stem needs a new strip voice even when its song fields match."""
import pytest

from digitalcrate.mix import strip
from test_groove_ui import ctx, groove_site  # noqa: F401


def _snap(**changes):
    part = dict(stem="drums", track=1, bar0=0, n=1, k=1, **changes)
    return dict(order=["drums"], slots=dict(drums=part))


A = _snap(bounce="Loops/first.wav")
B = _snap(bounce="Loops/second.wav")
CASES = [
    (A, B, "change"),
    (A, _snap(), "change"),
    (_snap(), A, "change"),
    (_snap(), _snap(bounce=""), "same"),
    (A, _snap(bounce="Loops/first.wav", db=-6), "same"),
    (A, _snap(bounce="Loops/first.wav", ct=20), "change"),
]


def test_strip_uses_bounced_file_identity():
    for left, right, expected in CASES:
        assert strip.strip_rows(left, right)[0]["kind"] == expected


@pytest.mark.ui
def test_browser_strip_uses_bounced_file_identity(ctx):
    page, _, _ = ctx
    rows = page.evaluate("cases => cases.map(([a,b]) => BLEND.diffSnaps(a,b)[0].kind)", CASES)
    assert rows == [expected for _, _, expected in CASES]
