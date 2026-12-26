"""Vocals dealt from songs with a voice in their vocals stem, closer to the voices you kept (reco/voices.py), and the switch that turns it off."""
import json

import numpy as np
import pytest

from digitalcrate.reco import live
from digitalcrate.reco import voices as VC


@pytest.fixture
def lib(twelve_songs, monkeypatch):
    stems = twelve_songs
    got = stems.library()
    monkeypatch.setattr(VC, "_direction", lambda: np.zeros(0))
    VC._MADE.clear()
    yield stems, got
    VC._MADE.clear()


def state():
    return dict(bpm=100, key="C", slots={})


def song_with(stems, monkeypatch, **level):
    """The library with other levels: {track: dB of its vocals stem against 0 dB of drums, bass and other each}"""
    got = {t: dict(m, level=dict(drums=-20.0, bass=-20.0, other=-20.0, vocals=-20.0 + 10 * np.log10(3) + level.get(f"t{t}", 0))) for t, m in stems.library().items()}
    monkeypatch.setattr(stems, "library", lambda: got)
    return got


def test_a_stem_far_under_the_song_is_no_voice(monkeypatch):
    monkeypatch.setattr(VC, "_voiced", lambda t: 0.3)
    monkeypatch.setattr(VC, "_direction", lambda: np.zeros(0))
    at = lambda v: dict(level=dict(drums=-20, bass=-20, other=-20, vocals=v))
    assert VC.there(1, at(-20)) and VC.there(1, at(-35)) and not VC.there(1, at(-36)) and not VC.there(1, at(-45))
    assert VC.there(1, dict(level=dict(vocals=-40))) and VC.there(1, {})                       # (nothing to hold it against: a voice)


def test_a_stem_that_is_never_pitched_or_sounds_like_an_instrument_is_no_voice(monkeypatch):
    from digitalcrate.mix import dice
    d, v, w = np.zeros(512), np.zeros(512, np.float32), np.zeros(512, np.float32)
    d[0], v[0], v[1], w[2] = 1, 0.6, 0.8, 1
    monkeypatch.setattr(VC, "_direction", lambda: d)
    monkeypatch.setattr(dice, "_emb", lambda t, s: {1: v, 2: -v, 6: 0.1 * v + 0.99 * w, 7: 0.1 * v + 0.99 * w}.get(t, np.zeros(512, np.float32)))
    monkeypatch.setattr(VC, "_voiced", lambda t: {4: 0.01, 5: None}.get(t, 0.3))
    assert [VC.there(t, {}) for t in (1, 2, 3, 4, 5, 6)] == [True, False, True, False, True, True]     # (3: no embedding; 5: no contour yet)
    quiet = dict(level=dict(drums=-20, bass=-20, other=-20, vocals=-30))                               # (15 dB under)
    assert VC.there(1, quiet) and not VC.there(6, quiet)                                               # (quiet is no fault while it sounds sung)


def test_the_singing_direction_belongs_to_the_sound_model(monkeypatch):
    from digitalcrate import config as C
    monkeypatch.setattr(VC, "_DIR", None)
    assert VC._direction().shape == (512,)
    monkeypatch.setattr(VC, "_DIR", None)
    monkeypatch.setattr(C, "CLAP_MODEL", "another")
    assert len(VC._direction()) == 0                                                            # (another model: not used)


def test_the_dice_leaves_out_songs_without_a_voice_and_the_switch_brings_them_back(lib, monkeypatch):
    stems, songs = lib
    tracks = sorted(songs)
    song_with(stems, monkeypatch, **{f"t{t}": -30 for t in tracks[:-3]})
    drawn = lambda: {stems.pick("vocals", state(), n=4, slot="v", free_tempo=True, rng=np.random.default_rng(s))["track"] for s in range(40)}
    assert drawn() <= set(tracks[-3:])
    rec = {}
    stems.pick("vocals", state(), n=4, slot="v", free_tempo=True, rec=rec)
    assert rec["policy"]["voices"]["without"] == len(tracks) - 3
    assert stems.pick("vocals", state(), n=4, slot="v", track=tracks[0])["track"] == tracks[0]    # (a song you chose is dealt all the same)
    assert {p["track"] for p in stems.top_fits("vocals", state(), "v", 4)} <= set(tracks[-3:])
    live.set_setting("voices", "old")
    assert drawn() - set(tracks[-3:])
    live.set_setting("voices", "new")
    song_with(stems, monkeypatch, **{f"t{t}": -30 for t in tracks})
    assert drawn()                                                                              # (none has one: then as ever)


def test_other_stems_are_dealt_as_before(lib, monkeypatch):
    stems, songs = lib
    monkeypatch.setattr(VC, "voices", lambda *a: pytest.fail("asked for a bass"))
    assert stems.pick("bass", state(), n=4, rng=np.random.default_rng(1))


def test_a_voice_near_its_own_pitch_is_worth_more(lib, monkeypatch):
    from digitalcrate.mix import dice
    stems, songs = lib
    assert [VC.far(x) for x in (0, 1, -1, 2, -3, 4)] == [0, 0, 0, 0.75, 1.5, 2.25]
    ask = lambda **k: {c[1]: c[0] for c in dice._candidates("vocals", state(), songs, lambda t, s: 0.0, (3, "major"), np.asarray(stems.W0, float), 2, set(), per=1, free_tempo=True, **k)}
    v = VC.voices(stems._db(), songs)
    a, b = ask(), ask(voices=v)
    assert a and set(a) == set(b) and all(a[t] - b[t] == pytest.approx(1.5) for t in a)              # (all in C, three semitones off)


def test_what_you_kept_is_read_from_mixes_and_favorites():
    import sqlite3
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE stem_mixes (name, state)")
    con.execute("CREATE TABLE favorites (path)")
    slots = lambda *p: dict(slots={str(i): q for i, q in enumerate(p)})
    con.execute("INSERT INTO stem_mixes VALUES ('a', ?)", (json.dumps(dict(slots("", dict(stem="vocals", track=3, bar0=7), dict(stem="bass", track=4)), snaps=[
        slots(dict(stem="skip", loops=[dict(track=5, bar0=0, n=999), dict(track=5, bar0=2, n=4)], **{"from": "vocals"}), dict(stem="oneshot", sample="Vocals/a.wav")), None])),))
    con.execute("INSERT INTO stem_mixes VALUES ('broken', '{')")
    con.execute("INSERT INTO favorites VALUES ('Vocals/b.wav')")
    con.execute("CREATE TABLE mash_layers (part, fav)")
    con.executemany("INSERT INTO mash_layers VALUES (?,?)", [(json.dumps(p), f) for p, f in ((dict(stem="vocals", track=8, bar0=12), 1), (dict(stem="vocals", track=9, bar0=1), 0),
                                                                                             (dict(stem="bass", track=4, bar0=0), 1), (dict(stem="vox", sample="Vocals/c.wav"), 1))])
    assert VC.kept(con) == ({3: {7: {"a"}}, 5: {None: {"a"}, 2: {"a"}}}, {"Vocals/a.wav": {"a"}}, {"Vocals/b.wav", "Vocals/c.wav"}, {8: {12}})
    con.execute("DROP TABLE favorites")
    assert VC.kept(con)[2] == {"Vocals/c.wav"}


# ------------------------------------------------------------------ the voices you kept, dealt again and listed

@pytest.fixture
def hearts(lib, monkeypatch):
    """lib with voices kept: song 1 hearted at bar 9 and used in two mixes at bar 4, song 2 used all through in one."""
    stems, songs = lib
    at = lambda t, b: songs[t]["bars"][b]
    places = {1: [dict(at=at(1, 9) + 0.1, hearted=True, mixes=0), dict(at=at(1, 4), hearted=False, mixes=2)], 2: [dict(at=None, hearted=False, mixes=1)]}
    real = VC.voices

    def voices(con, lib):
        v = real(con, lib)
        v.places = places
        return v
    monkeypatch.setattr(VC, "voices", voices)
    return stems, songs, places


def deal(stems, seed=0, st=None, **k):
    return stems.pick("vocals", st or state(), n=2, slot="v", free_tempo=True, rng=np.random.default_rng(seed), **k)


def test_a_new_choppers_first_voice_is_one_you_kept_at_its_place(hearts):
    stems, songs, places = hearts
    got = [deal(stems, s, kept=True, words=True) for s in range(12)]
    assert {g["track"] for g in got} == {1, 2} and all(g["kept"] for g in got) and {g["bar0"] for g in got if g["track"] == 1} <= {4, 9}
    assert "kept" not in deal(stems) and all(abs(g["semis"]) <= 2 for g in got)
    rec = {}
    deal(stems, kept=True, rec=rec)
    assert rec["context"]["kept"] and {s["item"][1] for s in rec["shown"]} == {1, 2} and abs(sum(s["p"] for s in rec["shown"]) - 1) < 1e-6


def test_none_is_forced_when_none_suits_or_all_were_just_dealt(hearts, monkeypatch):
    stems, songs, places = hearts
    assert deal(stems, kept=True, avoid=[1])["track"] == 2
    a = deal(stems, kept=True, avoid=[1, 2])
    assert a["kept"] is False and a["track"] not in (1, 2)
    playing = dict(state(), slots={"x": dict(stem="vocals", track=1, bar0=0, n=2, k=1), "y": dict(stem="vocals", track=2, bar0=0, n=2, k=1)})
    assert deal(stems, kept=True, st=playing)["kept"] is False
    assert deal(stems, kept=True, st=dict(state(), key="D#"))["kept"] is False                 # (three semitones away)
    assert deal(stems, kept=True, st=dict(state(), bpm=145))["kept"] is False                  # (a tempo it would have to be stretched too far for)
    live.set_setting("voices", "old")
    assert deal(stems, kept=True)["kept"] is False


def test_the_list_has_the_kept_ones_first_and_never_one_song_twice_in_a_row(hearts):
    stems, songs, places = hearts
    r = stems.chop_voices(state(), "v", 40, bars=2)
    v = r["voices"]
    assert not r["more"] and [x["kept"] for x in v] == [True] * 3 + [False] * (len(v) - 3) and len({x["track"] for x in v}) == len(songs)
    assert {(x["track"], x["bar0"]): x["why"] for x in v[:3] if x["track"] == 1} == {(1, 9): "you hearted it", (1, 4): "used in 2 of your mixes"}
    assert next(x for x in v if x["track"] == 2)["why"] == "used in one of your mixes" and all(a["track"] != b["track"] for a, b in zip(v, v[1:]))
    assert all(set(x) >= {"track", "bar0", "n", "k", "semis", "artist", "title", "kept", "why"} and x["n"] == 2 for x in v)
    pages = [stems.chop_voices(state(), "v", 5, offset=o, bars=2) for o in (0, 5)]
    assert [x for p in pages for x in p["voices"]] == v[:10] and pages[0]["more"]
    some = stems.chop_voices(state(), "v", 40, avoid=[1, "3"], bars=2)["voices"]
    assert not {1, 3} & {x["track"] for x in some}


def test_the_words_of_a_voice_are_given_where_they_are_known(hearts):
    from digitalcrate.mix import singers
    import sqlite3
    con = sqlite3.connect(":memory:")
    assert singers._sung(con, 1, 0, 5) is None
    con.execute("CREATE TABLE samples (id, track_id, start, dur)")
    con.execute("CREATE TABLE words (sample_id, words)")
    con.executemany("INSERT INTO samples VALUES (?,1,?,4)", [("a", 10), ("b", 12), ("c", 30)])
    con.executemany("INSERT INTO words VALUES (?,?)", [("a", json.dumps([["let", 0.5, 0.8], ["it", 1, 1.2], ["go", 1.3, 3]])), ("b", json.dumps([["go", 0, 1]])), ("c", json.dumps([["субтитры", 0, 1], ["создавал", 1, 2]]))])
    assert singers._sung(con, 1, 10, 14) == "let it go" and singers._sung(con, 1, 10.9, 14) == "it go" and singers._sung(con, 1, 30, 34) is None and singers._sung(con, 1, 50, 60) is None


def test_the_calls_the_page_makes(hearts, tmp_path):
    from test_fix_int import post
    gen = getattr(post, "__wrapped__", None) or post.__pytest_wrapped__.obj
    gen = gen(tmp_path)
    ask = next(gen)
    try:
        code, r = ask("/api/stems/voices", dict(state=state(), slot="v", n=3, avoid=[2], offset=0, bars=2))
        assert code == 200 and r["more"] and [v["track"] for v in r["voices"]][0] == 1 and len(r["voices"]) == 3 and 2 not in [v["track"] for v in r["voices"]]
        code, r = ask("/api/stems/pick", dict(stem="vocals", slot="v", state=state(), n=2, free_tempo=True, words=1, kept=1))
        assert code == 200 and r["part"]["kept"] is True and r["part"]["track"] in (1, 2)
        assert "kept" not in ask("/api/stems/pick", dict(stem="vocals", slot="v", state=state(), n=2))[1]["part"]
        long_ago = [1, 2, *range(100, 100 + 2 * 30)]                                # (both dealt long ago: fair again; then 2 was dealt again just now)
        again = [ask("/api/stems/pick", dict(stem="vocals", slot="v", state=state(), n=2, free_tempo=True, kept=1, avoid=[*long_ago, 2]))[1]["part"]["track"] for _ in range(6)]
        assert set(again) == {1}
    finally:
        gen.close()


def test_a_heart_in_the_list_is_kept_for_next_time(lib):
    from digitalcrate import layers
    stems, songs = lib
    assert deal(stems, kept=True)["kept"] is False
    key = "stem:vocals:x"
    con = stems._db()                                                               # (the fixture's own, without Layers yet)
    con.execute(layers.connect().execute("SELECT sql FROM sqlite_master WHERE name='mash_layers'").fetchone()[0])
    con.commit()
    layers.save("vocals", dict(stem="vocals", track=5, bar0=6, n=2, k=1), key=key, con=con)
    got = deal(stems, kept=True)
    assert got["kept"] and (got["track"], got["bar0"]) == (5, 6) and stems.chop_voices(state(), "v", 1, bars=2)["voices"][0]["why"] == "you hearted it"
    layers.unfav(key=key, con=con)
    assert deal(stems, kept=True)["kept"] is False


def test_what_you_do_with_a_voice_is_logged_with_its_mix(hearts, tmp_path):
    from digitalcrate.reco import log as RL
    stems, songs, _ = hearts
    mix = dict(state(), slots={"b": dict(stem="bass", track=4, bar0=8, n=2, k=1), "p": dict(stem="pad", sample="Pads/x.wav", steps=[0]), "q": dict(stem="oneshot", sample="Kicks/y.wav", mute=True),
                               "v": dict(stem="skip"), "v~0": dict(stem="vocals", track=7, bar0=0, n=2, k=1)})
    offered = [dict(track=1, bar0=9, n=2, kept=True, semis=0), dict(track=3, bar0=4, n=2, semis=1), dict(track=None)]
    assert stems.voice_log(mix, "v", "choose", offered[1], dict(track=7, bar0=0, n=2), offered) > 0
    assert stems.voice_log(mix, "v", "heart", offered[0])
    assert stems.voice_log(mix, "v", "shrug", offered[0]) is None and stems.voice_log(mix, "v", "next", dict(track=None)) is None and stems.voice_log({}, "v", "next", None) is None
    a, b = RL.impressions(stems._db(), "mashup.voices")
    assert a["chosen"] == ("part", 3, "vocals", 4, 2) and [(s["item"][1], s["kept"]) for s in a["shown"]] == [(1, True), (3, False)]
    c = a["context"]
    assert c["did"] == "choose" and c["instead"][1] == 7 and [o[0] for o in c["others"]] == [4] and c["samples"] == ["Pads/x.wav"] and c["bpm"] == 100 and c["key"] == "C"
    assert b["context"]["did"] == "heart" and b["chosen"][1] == 1 and b["context"]["kept"] is True
    v = stems.chop_voices(mix, "v", 40, bars=2)["voices"]
    assert not {4, 7} & {x["track"] for x in v}                                                       # (nor a song it has already)
