"""When the app may start heavy work of its own accord (cleaning a chopper's vocals, a second opinion on beat 1, the daily finds):
only once nothing has played for QUIET seconds and background work isn't paused. Sound comes first: on a laptop a model run beside a
full mix takes the memory and the processor its audio needs, and it crackles.

    playing(page, on, what)   a page tells: something plays there (told again every few seconds while it does), or it has stopped. A page
                              that is closed or asleep is not heard of again, and counts as stopped after HOLD seconds
    now(but=())               does anything play? but: kinds that don't count ("mixtape")
    may()                     may such work begin?
    since()                   seconds since something last played (0: it does)
    run(cmd, env)             one in a process of its own, ended as soon as something plays or work is paused: Stopped; or memory runs low: Crowded

It is the server's own state: a job you started yourself (mining, bringing songs up to date) is not asked.
"""
import os
import subprocess
import threading
import time

from . import memguard

HOLD = 30.0            # seconds a page counts as playing after it last said so (it says so every 10)
QUIET = float(os.environ.get("DIGITALCRATE_QUIET", 90))        # seconds of silence before anything begins (0: the tests)
KINDS = ("mashup", "sketch", "mixtape", "sample")

_LOCK = threading.Lock()
_ON = {}               # page -> (when it stops counting, what plays)
_LAST = [None]         # when something last played
clock = time.monotonic
_LAST[0] = clock()     # (the app was just opened: its first minute is the page's)


class Stopped(Exception):
    """It was ended because something began to play: to be done again later."""


class Crowded(Stopped):
    """It was ended because memory ran low: to be done again much later."""


def _live():
    t = clock()
    for page, (until, _) in list(_ON.items()):
        if until <= t:
            _LAST[0] = max(_LAST[0], until)
            del _ON[page]
    return _ON


def playing(page, on, what="mashup"):
    with _LOCK:
        live = _live()
        if on:
            if len(live) < 100 or page in live:
                live[str(page)[:40]] = clock() + HOLD, what if what in KINDS else "sample"
        elif live.pop(str(page)[:40], None):
            _LAST[0] = clock()


def now(but=()):
    with _LOCK:
        return any(what not in but for _, what in _live().values())


def may():
    with _LOCK:
        if _live() or clock() - _LAST[0] < QUIET:
            return False
    return not memguard.paused()


LOWS = 3               # so many looks in a row, 5 s apart, find memory low


def since():
    with _LOCK:
        return 0.0 if _live() else clock() - _LAST[0]


def run(cmd, env=None, look=0.5, stop=memguard.paused):
    """-> its CompletedProcess (text). stop: what ends it besides sound (work is paused). Asked to stop first, then ended."""
    low, at = 0, time.monotonic()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
    try:
        while True:
            try:
                out, err = p.communicate(timeout=look)
                return subprocess.CompletedProcess(cmd, p.returncode, out, err)
            except subprocess.TimeoutExpired:
                if now() or stop():
                    raise Stopped from None
                if time.monotonic() - at >= 10 * look:
                    at, low = time.monotonic(), low + 1 if memguard.free_pct() < memguard.LOW else 0
                    if low >= LOWS:
                        raise Crowded from None
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.communicate(timeout=0.5)      # (deep in a library it doesn't hear it)
            except subprocess.TimeoutExpired:
                p.kill()
                p.communicate()
