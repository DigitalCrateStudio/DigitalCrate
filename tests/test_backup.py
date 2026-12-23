"""The nightly backup, and the app making a missed one (backup.py). Everything on folders of the test's own."""
import os
import plistlib
import sqlite3
import time
import zipfile

import pytest

from digitalcrate import backup as B, config as C


@pytest.fixture
def lib(tmp_path, monkeypatch):
    """A small library with the nightly backup "installed" for it. -> (the library, the backup folder)"""
    data = tmp_path / "lib" / "_data"
    data.mkdir(parents=True)
    con = sqlite3.connect(data / "samples.sqlite")
    con.execute("CREATE TABLE favorites (path TEXT)")
    con.executemany("INSERT INTO favorites VALUES (?)", [(f"a/{i}.wav",) for i in range(500)])
    con.commit(); con.close()
    (data / "scout.json").write_text("{}")
    plist = tmp_path / "agent.plist"
    plist.write_bytes(plistlib.dumps(dict(WorkingDirectory=str(C.PROJECT_DIR))))
    for k, v in (("LIB_ROOT", tmp_path / "lib"), ("DATA_DIR", data), ("DB_PATH", data / "samples.sqlite")):
        monkeypatch.setattr(C, k, v)
    monkeypatch.setattr(B, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.setattr(B, "_plist", lambda: plist)
    monkeypatch.setattr(B, "_config_file", lambda: None)
    monkeypatch.setattr(B, "_failed", None)
    for k in ("DIGITALCRATE_CONFIG", "DIGITALCRATE_LIBRARY"):
        monkeypatch.delenv(k, raising=False)
    return tmp_path / "lib", tmp_path / "backups"


def _old(folder, days, name="digitalcrate-2020-01-01_0330.zip"):
    folder.mkdir(exist_ok=True)
    f = folder / name
    f.write_bytes(b"old")
    os.utime(f, (time.time() - days * 86400,) * 2)
    return f


def test_a_missed_night_is_made_up_for_once(lib):
    _old(lib[1], 5)
    assert B.last_backup()["late"]
    out = B.catch_up()
    with zipfile.ZipFile(out) as z:
        assert {"_data/samples.sqlite", "_data/scout.json"} <= set(z.namelist())
    assert not B.last_backup()["late"]
    assert B.catch_up() is None                       # there is a fresh one now
    assert not list(lib[1].glob("*.part"))


def test_last_nights_backup_is_enough(lib):
    _old(lib[1], 0.9)
    assert B.catch_up() is None and len(list(lib[1].glob("*.zip"))) == 1


@pytest.mark.parametrize("env", ["DIGITALCRATE_CONFIG", "DIGITALCRATE_LIBRARY"])
def test_another_library_never_backs_up_into_the_real_folder(lib, monkeypatch, env):
    """A test's server or a copy's shares the backup folder, where each new backup drops the oldest."""
    old = _old(lib[1], 5)
    monkeypatch.setenv(env, "/somewhere/else")
    assert B.catch_up() is None and not B.last_backup()["late"]
    assert list(lib[1].glob("*.zip")) == [old]


def test_not_installed_or_another_checkouts_means_no_catch_up(lib, monkeypatch, tmp_path):
    _old(lib[1], 5)
    B._plist().write_bytes(plistlib.dumps(dict(WorkingDirectory=str(tmp_path))))
    assert B.catch_up() is None
    monkeypatch.setattr(B, "_plist", lambda: tmp_path / "none.plist")
    assert B.catch_up() is None and not B.last_backup()["late"]


def test_the_drive_away_makes_nothing_and_still_counts_as_late(lib, monkeypatch, tmp_path):
    _old(lib[1], 5)
    monkeypatch.setattr(C, "DB_PATH", tmp_path / "away" / "samples.sqlite")
    assert B.catch_up() is None and B.last_backup()["late"]
    assert not (tmp_path / "away").exists()


def test_a_damaged_database_never_replaces_a_good_backup(lib, monkeypatch):
    monkeypatch.setattr(B, "KEEP", 1)
    good = _old(lib[1], 5)
    raw = bytearray(C.DB_PATH.read_bytes())
    raw[4096:4096 + 2000] = b"\xff" * 2000            # its table's pages, not the header
    C.DB_PATH.write_bytes(raw)
    assert B.catch_up() is None
    st = B.last_backup()
    assert st["error"] and st["late"] and list(lib[1].glob("*.zip")) == [good]


def test_two_at_once_make_one(lib):
    lib[1].mkdir()
    with B._alone(lib[1]) as free:
        assert free and B.backup() is None
    assert B.backup().exists()
