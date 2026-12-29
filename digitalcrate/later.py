"""What the sound model has to say of a sample that was kept while a mix played (edit.store, later): made afterward, once nothing has
played for a while (quiet.may). Loading the model takes seconds of every core, and beside a full mix it can be heard. Until then the
sample stands with its parent's embedding and moods, and says so in its ops ("later": true): it is never without one, as every reader of
the library counts on it. What is due is in the library itself, so it is finished after a restart, or a backup put back, just the same.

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

DUE = """SELECT id, path, ops FROM samples WHERE source='edit' AND ops LIKE '%"later": true%'"""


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
    from .edit import heard
    con, n = connect(), 0
    for sid, path, ops in con.execute(DUE).fetchall():
        o = json.loads(ops)
        o.pop("later")
        try:
            y = np.ascontiguousarray(sf.read(str(C.LIB_ROOT / path), dtype="float32", always_2d=True)[0].T)
        except Exception as e:      # (its file is gone, or can't be read: it stays as it is, and isn't tried for ever)
            print(f"later: {path}: {e}", flush=True)
            con.execute("UPDATE samples SET ops=? WHERE id=?", (json.dumps(o), sid))
        else:
            clap, moods = heard(y)
            # (with the next row number, as a new row has: what the server keeps of the library, for the search, the taste and the partners,
            # is read again when the highest one changes)
            con.execute("UPDATE samples SET clap=?, mood_sims=?, ops=?, rowid=(SELECT MAX(rowid) + 1 FROM samples) WHERE id=?", (clap, moods, json.dumps(o), sid))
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
