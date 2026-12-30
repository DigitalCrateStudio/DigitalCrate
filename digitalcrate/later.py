"""What is still to be measured of a sample that was kept or bounced: made afterward, once nothing has played for a while (quiet.may).

    its sound    kept while a mix played (edit.store, later). Loading the model takes seconds of every core, and beside a full mix it can be
                 heard. Until then the sample stands with its parent's embedding and moods, and says so in its ops ("later": true): it is
                 never without one, as every reader of the library counts on it.
    its notes    a bounce's own, never its parent's (which is only one of what sounds in it): all 0 until then. One made before that was so
                 still has its parent's, and is due too (no "own_notes" in its ops). Nothing else in the library is measured again.

What is due is in the library itself, so it is finished after a restart, or a backup put back, just the same.

    keep_finishing()     the server's thread that sees to it
    finish()             all that is due, in a process of its own (python -m digitalcrate.later), one row at a time
"""
import json
import os
import sqlite3
import sys
import time

from . import config as C
from . import memguard, quiet

DUE = """SELECT id, path, ops, clap, mood_sims, chroma FROM samples WHERE source='edit'
         AND (ops LIKE '%"later": true%' OR (ops LIKE '%"bounce": {%' AND ops NOT LIKE '%"own_notes": %'))"""


def waits(ops):
    """Is this sample one of them?"""
    o = json.loads(ops or "{}")
    return "later" in o or ("bounce" in o and "own_notes" not in o)


def due():
    """Is there one to finish? (Read only, and no library is no reason to make one.)"""
    db = C.DB_PATH
    if not db.exists():
        return False
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        return con.execute(DUE + " LIMIT 1").fetchone() is not None
    finally:
        con.close()


def finish():
    import numpy as np
    import soundfile as sf
    from .db import connect
    from .edit import heard, own_notes
    con, n = connect(), 0
    for sid, path, ops, clap, moods, chroma in con.execute(DUE).fetchall():
        o = json.loads(ops)
        sound, notes = o.pop("later", None), "bounce" in o or not any(json.loads(chroma))      # (not any: an edit of a bounce)
        try:
            y = np.ascontiguousarray(sf.read(str(C.LIB_ROOT / path), dtype="float32", always_2d=True)[0].T)
        except Exception as e:      # (its file is gone, or can't be read: it stays as it is, and isn't tried for ever)
            print(f"later: {path}: {e}", flush=True)
            if notes:
                o["own_notes"], chroma = False, json.dumps([0.0] * 12)
            con.execute("UPDATE samples SET chroma=?, ops=? WHERE id=?", (chroma, json.dumps(o), sid))
        else:
            if sound:
                clap, moods = heard(y)
            if notes:
                o["own_notes"], chroma = True, json.dumps(np.round(own_notes(y), 3).tolist())
            # (with the next row number, as a new row has: what the server keeps of the library, for the search, the taste and the partners,
            # is read again when the highest one changes)
            con.execute("UPDATE samples SET clap=?, mood_sims=?, chroma=?, ops=?, rowid=(SELECT MAX(rowid) + 1 FROM samples) WHERE id=?", (clap, moods, chroma, json.dumps(o), sid))
        con.commit()
        n += 1
    return n


def keep_finishing(look=30.0):
    rest = 0.0
    while True:
        time.sleep(look)
        try:
            if quiet.clock() < rest or not quiet.may() or not due():
                continue
            if not memguard.fits(1.5):
                rest = quiet.clock() + 60
                continue
            r = quiet.run([sys.executable, "-m", "digitalcrate.later"], env=dict(os.environ, DC_PRIORITY="19,throttle,background"))
            if r.returncode:
                rest = quiet.clock() + 3600
                print("later:", ((r.stderr or r.stdout).strip().splitlines() or ["?"])[-1][:200], flush=True)
        except quiet.Stopped:
            pass                      # (something plays: what is done is kept, the rest waits for the next silence)
        except Exception as e:
            rest = quiet.clock() + 600
            print("later:", str(e)[:200], flush=True)


if __name__ == "__main__":
    memguard.priority()
    finish()
