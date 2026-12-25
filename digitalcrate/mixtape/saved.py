"""Saved Mixtapes: the mixtapes table (name, state, updated_at), as saved mashups are kept (mix/saved.py). A state is kept as
it came, fields nobody here knows included.

mixtape_apart (a, b, apart 0 or 1, at): the pairs of songs you marked to be kept apart, or unmarked, one row each time that changed
between two saves of a Mixtape. For learning from later: nothing reads it yet.

Your corrections to a song (where beat 1 is) are one a song, for Mashup too: beat1.py."""
import json
from contextlib import closing

from ..db import connect


class Changed(ValueError):
    """The saved Mixtape isn't the one that was opened. at: its updated_at now."""

    def __init__(self, say, at):
        super().__init__(say)
        self.at = at


def _db():
    con = connect()
    con.execute("CREATE TABLE IF NOT EXISTS mixtapes (name TEXT PRIMARY KEY, state TEXT, updated_at TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS mixtape_apart (a INTEGER, b INTEGER, apart INTEGER, at TEXT)")
    return con


def _apart(state):
    try:
        return {(min(p), max(p)) for p in (tuple(int(t) for t in p) for p in state.get("apart") or ()) if len(set(p)) == 2}
    except (TypeError, ValueError, AttributeError):
        return set()


def _note_apart(con, before, now, at):
    """A row for each pair marked or unmarked since the last save. One that says what the last row about the pair says is left out
    (another Mixtape with the same mark, one saved again after it was deleted)."""
    for (a, b), on in [(p, 1) for p in sorted(now - before)] + [(p, 0) for p in sorted(before - now)]:
        r = con.execute("SELECT apart FROM mixtape_apart WHERE a=? AND b=? ORDER BY rowid DESC LIMIT 1", (a, b)).fetchone()
        if (r["apart"] if r else 0) != on:
            con.execute("INSERT INTO mixtape_apart(a, b, apart, at) VALUES (?,?,?,?)", (a, b, on, at))


def save(name, state, expected=None):
    """Store a Mixtape under name. expected: the updated_at it was opened with, None for a new one. When there is one by
    that name with another date, nothing is written: Changed. -> its new updated_at"""
    with closing(_db()) as con:
        con.commit()
        con.execute("BEGIN IMMEDIATE")
        r = con.execute("SELECT updated_at, state FROM mixtapes WHERE name=?", (name,)).fetchone()
        if r is not None and r["updated_at"] != expected:
            con.rollback()
            raise Changed(f"“{name}” was saved somewhere else since you opened it" if expected else
                          f"there is already a Mixtape called “{name}”", r["updated_at"])
        # (two saves in one ms still differ, and a clock set back never makes a save look older)
        now = con.execute("SELECT max(strftime('%Y-%m-%d %H:%M:%f','now'), coalesce(strftime('%Y-%m-%d %H:%M:%f', ?, '+0.001 seconds'), ''))",
                          (r and r["updated_at"],)).fetchone()[0]
        con.execute("INSERT OR REPLACE INTO mixtapes(name, state, updated_at) VALUES (?,?,?)", (name, json.dumps(state), now))
        _note_apart(con, _apart(json.loads(r["state"])) if r else set(), _apart(state), now)
        con.commit()
        return now


def saved():
    """[dict(name, songs: how many, updated_at)], newest first."""
    with closing(_db()) as con:
        return [dict(r) for r in con.execute("SELECT name, coalesce(json_array_length(state, '$.songs'), 0) AS songs, updated_at "
                                             "FROM mixtapes ORDER BY updated_at DESC")]


def load(name):
    """dict(state, updated_at), or None."""
    with closing(_db()) as con:
        r = con.execute("SELECT state, updated_at FROM mixtapes WHERE name=?", (name,)).fetchone()
        return r and dict(state=json.loads(r["state"]), updated_at=r["updated_at"])


def delete(name):
    with closing(_db()) as con:
        con.execute("DELETE FROM mixtapes WHERE name=?", (name,))
        con.commit()
