"""What the Mixtape does behind the page: READER reads songs one after the other, RENDERS makes the previews; and CORES, which every heavy piece of
work goes through, so that all of it together never takes more of the processor than there is to spare: what plays needs its share."""
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar, copy_context

from .. import memguard, quiet

AWAY = 5.0         # seconds between two looks at whether it may go on


JOB = ContextVar("job", default=None)      # what the work on this thread is for: a job of RENDERS, or PICTURE; None: somebody waits for it
PICTURE = dict(level=2)


class Cores:
    """At most so many pieces of heavy work at a time, wherever they come from, each on one core: PLAYING of them while anything plays, else QUIET. What is
    waited for goes first, then what is prepared ahead, then pictures. Never held by one that waits for another thread's work."""
    PLAYING, QUIET = 2, 4

    def __init__(self):
        self._c, self._on, self._line, self._n, self._mine = threading.Condition(), 0, [], 0, threading.local()

    def _rank(self, x):
        job, n = x
        return (0 if job is None else job["level"] if "level" in job else 0 if job["now"] else 1), n

    @contextmanager
    def one(self):
        if getattr(self._mine, "on", False):       # (part of a piece that has its core)
            yield
            return
        with self._c:
            self._n += 1
            me = JOB.get(), self._n
            self._line.append(me)
            while self._on >= (self.PLAYING if quiet.now() else self.QUIET) or min(self._line, key=self._rank) is not me:
                self._c.wait(0.5)                  # (it looks again by itself: something may have begun to play, or stopped)
            self._line.remove(me)
            self._on += 1
            self._c.notify_all()
        self._mine.on = True
        try:
            yield
        finally:
            self._mine.on = False
            with self._c:
                self._on -= 1
                self._c.notify_all()


CORES = Cores()


class Pool(ThreadPoolExecutor):
    """Threads that work for the same job as the one that asks them."""

    def submit(self, fn, /, *a, **k):
        return super().submit(copy_context().run, fn, *a, **k)


class Reader:
    """One thread, started by the first song asked for. read(track id) -> why it can't be used, or None."""

    def __init__(self, read, wait=lambda: None, more=None):
        """wait: called before each song; comes back when nobody is waiting for something else. more(track id): what later() asks for."""
        self._read, self._wait, self._more, self._c = read, wait, more, threading.Condition()
        self._later, self._tried, self._now = [], set(), None          # (_now: the one more() is at)
        self._queue, self._doing, self._done, self._bad, self._thread = [], None, [], {}, None

    def ask(self, ids, first=False):
        """-> how many are left. One that failed is tried again."""
        with self._c:
            ids = [t for t in dict.fromkeys(ids) if t != self._doing]
            for t in ids:
                self._bad.pop(t, None)
            if first:
                self._queue = ids + [t for t in self._queue if t not in set(ids)]
            else:
                self._queue += [t for t in ids if t not in set(self._queue)]
            self._go()
            return self._left()

    def later(self, ids):
        """Songs that are read but could be known better: once each, whether it works or not, when there is nothing else to read.
        Not counted among those left. -> asking()"""
        with self._c:
            self._later += [t for t in ids if t not in self._tried]
            self._tried.update(ids)
            self._go()
            return self.asking()

    def asking(self):
        """The songs later() is still to do, the one it is at included."""
        with self._c:
            return {*self._later, *([] if self._now is None else [self._now])}

    def _go(self):
        if (self._queue or self._later) and self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True, name="mixtape-reader")
            self._thread.start()
        self._c.notify_all()

    def _free(self):
        """May the next one begin? A song you added waits for a mix or a sketch to end, not for the Mixtape, which plays as far as it is read;
        what later() asks for begins in the quiet alone."""
        return bool(self._queue and not memguard.paused() and not quiet.now(but=("mixtape", "sample")) or self._later and not self._queue and quiet.may())

    def _left(self):
        return len(self._queue) + (self._doing is not None)

    def fail(self, t, why):
        with self._c:
            self._bad[t] = why

    def why(self, t):
        return self._bad.get(t)

    def status(self):
        with self._c:
            return dict(doing=self._doing, left=self._left(), done=list(self._done), failed={str(t): w for t, w in self._bad.items()})

    def _run(self):
        memguard.gentle()
        while True:
            with self._c:
                while not self._free():
                    self._c.wait(AWAY if self._queue or self._later else None)
            self._wait()
            with self._c:
                t = self._now = self._later.pop(0) if self._later and not self._queue else None
                if t is None:
                    if not self._queue:
                        continue
                    t = self._doing = self._queue.pop(0)
            if self._doing is None:
                try:
                    self._more(t)
                except Exception:
                    traceback.print_exc()
                with self._c:
                    self._now = None
                continue
            with self._c:
                t = self._doing
            try:
                why = self._read(t)
            except Exception:
                traceback.print_exc()
                why = "it could not be read"
            with self._c:
                self._doing = None
                if why:
                    self._bad[t] = why
                else:
                    self._bad.pop(t, None)
                    self._done = [x for x in self._done if x != t] + [t]


class Failed(Exception):
    pass


class Dropped(Exception):
    """It wasn't wanted any more by the time it was its turn."""


class Renders:
    """At most MOST at once, each key once however many ask. What is wanted now goes before what is prepared ahead, the last
    asked for first; and no more than AHEAD are prepared ahead at a time, so there is always room for one that is wanted now. Fewer while
    anything plays (WHILE): CORES has less for them then, and each holds a lot of memory."""
    MOST, AHEAD = 4, 3     # (three at once are done in a third of the time; more than that gain nothing)
    WHILE = 2, 1

    def __init__(self):
        self._c, self._jobs, self._n, self._threads = threading.Condition(), {}, 0, 0

    def get(self, key, make, now=True):
        """make() is run once for everyone who asks for key meanwhile; back when it is done. Failed: make() went wrong."""
        with self._c:
            job = self._jobs.get(key)
            if job is None:
                job = self._jobs[key] = dict(make=make, now=False, runs=False, at=self._next(), done=threading.Event(), wrong=None)
            if now and not job["now"]:
                job.update(now=True, at=self._next())
            if self._threads < self.MOST:
                self._threads += 1
                threading.Thread(target=self._run, daemon=True, name="mixtape-render").start()
            self._c.notify_all()
        job["done"].wait()
        if job["wrong"]:
            raise Failed(job["wrong"]) from job["wrong"]

    def _next(self):
        self._n += 1
        return self._n

    def idle(self, most=60):
        """Back when nobody waits for a render (or after so many seconds)."""
        with self._c:
            self._c.wait_for(lambda: not any(j["now"] for j in self._jobs.values()), most)

    def _pick(self):
        todo, (most, ahead) = [(k, j) for k, j in self._jobs.items() if not j["runs"]], self.WHILE if quiet.now() else (self.MOST, self.AHEAD)
        if len(self._jobs) - len(todo) >= most:
            return None
        now = [x for x in todo if x[1]["now"]]
        if now:
            return max(now, key=lambda x: x[1]["at"])
        return min(todo, key=lambda x: x[1]["at"]) if todo and len(self._jobs) - len(todo) < min(ahead, self.AHEAD) else None

    def _run(self):
        while True:
            with self._c:
                while (got := self._pick()) is None:
                    self._c.wait(1.0 if any(not j["runs"] for j in self._jobs.values()) else None)      # (there may be more room by then)
                key, job = got
                job["runs"] = True
            JOB.set(job)
            try:
                job["make"]()
            except Exception as e:
                if not isinstance(e, Dropped):
                    traceback.print_exc()
                job["wrong"] = e
            with self._c:
                del self._jobs[key]
                self._c.notify_all()
            job["done"].set()
