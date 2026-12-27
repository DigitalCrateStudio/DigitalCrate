"""A Vocal Chopper's vocals cleaned: a song's vocals stem with its backing voices taken out (a karaoke model's lead
vocal) and then its reverb (a de-reverb model), both by audio-separator (config.VCLEAN_MODELS). Made once a song, in
the background (its own process, one song at a time) when nothing plays, once a chopper that uses that song stays in the
mix, and kept beside its stems (t<id>/vocals-clean<VCLEAN_V>.flac, sample for sample in time with vocals.flac). A
chopper's slot says whether it plays them (clean: on unless False); until a song's are made it plays the stem as it
is, so a chopper never waits for them. A Vocals track with "Lead only" on plays the same file (render's lead, defer_lead)."""
import subprocess
import sys
import threading
import time
from functools import lru_cache

import numpy as np

from .. import config as C, memguard, quiet
from . import core
from .common import load_audio, song_bars

VCLEAN_V = 2   # bump when the models, their order or what is done to them change (the file's name carries it; 2: the
#               de-reverb softened, vclean_soft)


def vclean_file(track):
    return core.DIR / f"t{int(track)}" / f"vocals-clean{VCLEAN_V}.flac"


def vclean_ready(track):
    """True when the song's clean vocals are on disk and current (newer than its vocals stem)."""
    src = core.DIR / f"t{int(track)}" / "vocals.flac"
    try:
        return vclean_file(track).stat().st_mtime_ns >= src.stat().st_mtime_ns
    except OSError:
        return False


_VC_LOCK = threading.Lock()   # guards what follows
_VC_BUSY = {}                 # track -> [first asked for, last asked for, how long that counts]: wanted, or at it
_VC_FAILED = set()            # tracks that could not be cleaned this run: played as they are, not asked again
_VC_RUN = [None]              # the thread that cleans them, one song at a time
VC_STAYS = 20.0               # s a song is asked for before it counts as one that stays in the mix (a voice passed by with Next isn't)
VC_ASKED, VC_AWAY = 25.0, 75.0   # s it counts after it was last asked for: by a page in view, by one that is not (its timers are slow)
VC_LOOK = 1.0                 # s between two looks at whether it is quiet
VC_GB = 5.0                   # GB of memory a cleaning takes: it begins where there is room for that and some to spare
VC_FULL, VC_CROWDED = 60.0, 600.0      # s until the next look when there isn't, and after one that was ended for it
_VC_REST = [0.0]              # no look at the memory before this
VC_AFTER = 3.0                # s of silence before one you asked for goes on
_VC_NOW = {}                  # track -> seconds of singing to read: those you asked to have cleaned now, in turn (vclean_now)
_VC_AT = dict(track=None, since=0.0, crowded=False)      # what is being cleaned, and since when; whether the last look found no room for it
VC_TAKES = 1.5                # s a second of song takes, until one was timed on this Mac (vclean_times)
VC_FIRST = 0.9                # the share of it the first model has


def _off():
    import os
    return os.environ.get("DIGITALCRATE_NO_VCLEAN")


def vclean_make(track, asked=False, now=False):
    """Clean one song's vocals in a process of its own (vclean_song there), so its models never sit in the app's memory. As the app does it by
    itself it is the least urgent thing on this Mac, and quiet.Stopped as soon as something plays; now: you asked for it, so as quick as it can be,
    but it is ended by sound as well, and by vclean_stop; asked: part of a job you started, below the app's CPU and disk priority. Raises when it fails (and at once with DIGITALCRATE_NO_VCLEAN set: the tests' songs are never run through the
    models)."""
    import os
    if _off():
        raise RuntimeError("cleaning vocals is off (DIGITALCRATE_NO_VCLEAN)")
    cmd = [sys.executable, "-m", "digitalcrate.mix.vclean", str(int(track))]
    if asked:
        r = subprocess.run([*cmd, "wait"], capture_output=True, text=True, env=dict(os.environ, DC_PRIORITY="10,utility"))   # (as a job the app starts: memguard.priority)
    else:
        few = {} if now else {k: "2" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "OPENBLAS_NUM_THREADS", "DC_THREADS")}
        began = time.time()
        try:
            r = quiet.run(cmd, env=dict(os.environ, **few, DC_PRIORITY="" if now else "19,throttle,background"), stop=(lambda: int(track) not in _VC_NOW) if now else (lambda: bool(_VC_NOW) or memguard.paused()))      # (one you asked for goes first)
        except quiet.Stopped:
            # (ended in the middle, it may leave what it was writing)
            for f in [*(C.DATA_DIR / "tmp_sep").glob(f"vclean-t{int(track)}-*.wav"), *(f for f in vclean_file(track).parent.glob("tmp*.flac") if f.stat().st_mtime >= began)]:
                f.unlink(missing_ok=True)
            raise
    if r.returncode or not vclean_ready(track):
        raise RuntimeError(((r.stderr or r.stdout).strip().splitlines() or ["no file written"])[-1])


def vclean_start(track, away=False):
    """Ask for the song's clean vocals. They are made in the background, once, when it has been quiet for a while (quiet.may) and the song is
    still asked for: a chopper on the page asks again every few seconds (vclean_ask). away: that page is out of view. -> True when they are
    wanted now (or on their way); False when ready, failed before, or the song has no vocals stem."""
    t, at = int(track), quiet.clock()
    with _VC_LOCK:
        if t in _VC_BUSY and vclean_ready(t):      # (a job you started made them meanwhile)
            del _VC_BUSY[t]
            return False
        if t in _VC_BUSY:
            _VC_BUSY[t][1:] = at, VC_AWAY if away else VC_ASKED
            return True
        if t in _VC_FAILED or vclean_ready(t) or not (core.DIR / f"t{t}" / "vocals.flac").exists():
            return False
        _VC_BUSY[t] = [at, at, VC_AWAY if away else VC_ASKED]
        _vclean_go()
    return True


def _vclean_go():
    if _VC_RUN[0] is None:
        _VC_RUN[0] = threading.Thread(target=_vclean_all, name="vclean", daemon=True)
        _VC_RUN[0].start()


# ---------- asked for with a press: these voices, now

def _secs(t):
    import soundfile as sf
    return sf.info(str(core.DIR / f"t{t}" / "vocals.flac")).duration


def _times(took=None):
    """How many seconds a second of song took the last few times; took: one more. -> their median, or VC_TAKES"""
    import json
    f = C.DATA_DIR / "vclean.json"
    try:
        got = [float(v) for v in json.loads(f.read_text())][-5:]
    except (OSError, ValueError, TypeError):
        got = []
    if took:
        got = (got + [round(took, 3)])[-5:]
        f.write_text(json.dumps(got))
    return float(np.median(got)) if got else VC_TAKES


def _half(track):
    """Where the first model's result is kept until the second is through, so that one ended in between goes on from there."""
    return C.DATA_DIR / "tmp_sep" / f"vclean{VCLEAN_V}-half-t{int(track)}.wav"


def _halved(track):
    try:
        return _half(track).stat().st_mtime_ns >= (core.DIR / f"t{int(track)}" / "vocals.flac").stat().st_mtime_ns
    except OSError:
        return False


def vclean_now(tracks):
    """Clean these songs' vocals now, one after the other. A mix that plays comes first: it goes on after. Refused, with the reason, where there is no
    room for it in memory or nothing to clean. -> vclean_state()"""
    if _off():
        raise ValueError("cleaning vocals is off")
    todo = [t for t in dict.fromkeys(int(t) for t in tracks) if (core.DIR / f"t{t}" / "vocals.flac").exists() and not vclean_ready(t)]
    if not todo:
        raise ValueError("these voices are clean already")
    if _VC_AT["track"] is None and not memguard.fits(VC_GB):
        raise ValueError(f"cleaning needs about {VC_GB:.0f} GB of free memory, and there isn't that much now: close something large first")
    with _VC_LOCK:
        for t in todo:
            _VC_FAILED.discard(t)
            _VC_NOW.setdefault(t, _secs(t))
        _VC_REST[0], _VC_AT["crowded"] = 0.0, False
        _vclean_go()
    return vclean_state()


def vclean_stop(tracks=()):
    """No more of those asked for; the one being cleaned is ended. What its first model made is kept. -> vclean_state(tracks), so they are on offer again"""
    with _VC_LOCK:
        _VC_NOW.clear()
    return vclean_state(tracks)


def vclean_state(tracks=()):
    """-> dict(left: [tracks] asked for and still to come, at: the one being cleaned, or None, secs: about how long they all take from here, waits: why none is
    being cleaned (playing, memory) or None, failed: those of tracks that couldn't be cleaned, todo: those that could be, takes: s for these)"""
    a = _times()
    need = lambda t, secs: secs * a * (1 - VC_FIRST if _halved(t) else 1)       # noqa: E731
    with _VC_LOCK:
        left, at, since, crowded = dict(_VC_NOW), _VC_AT["track"], _VC_AT["since"], _VC_AT["crowded"]
    secs = sum(need(t, s) for t, s in left.items())
    if at in left:
        secs = max(secs - need(at, left[at]), secs - (quiet.clock() - since), 5)
    some = [t for t in dict.fromkeys(int(t) for t in tracks) if (core.DIR / f"t{t}" / "vocals.flac").exists()]
    todo = [t for t in some if not vclean_ready(t) and t not in left]
    return dict(left=list(left), at=at if at in left else None, secs=round(secs), waits=None if not left or at in left else "playing" if quiet.since() < VC_AFTER else "memory" if crowded else None,
                failed=[t for t in some if t in _VC_FAILED], todo=todo, takes=round(sum(need(t, _secs(t)) for t in todo)))


def _vclean_next():
    """The song to clean now, None: none may begin yet, False: none is wanted any more."""
    at = quiet.clock()
    for t, (_, last, keeps) in list(_VC_BUSY.items()):
        if at - last > keeps:
            del _VC_BUSY[t]
    if not _VC_BUSY and not _VC_NOW:
        return False
    if _VC_NOW:
        if quiet.since() < VC_AFTER or at < _VC_REST[0]:
            return None
        _VC_AT["crowded"] = not memguard.fits(VC_GB)
        if _VC_AT["crowded"]:
            _VC_REST[0] = at + VC_FULL / 4
            return None
        return next(iter(_VC_NOW))
    if _off():                 # (said at once, not in the quiet: there is nothing to run)
        return next(iter(_VC_BUSY))
    stay = [t for t, (first, last, _) in _VC_BUSY.items() if last - first >= VC_STAYS]
    if not stay or at < _VC_REST[0] or not quiet.may():
        return None
    if not memguard.fits(VC_GB):
        _VC_REST[0] = at + VC_FULL
        return None
    return stay[0]


def _vclean_all():
    while True:
        with _VC_LOCK:
            t = _vclean_next()
            if t is False:
                _VC_RUN[0] = None
                return
        if t is None:
            time.sleep(VC_LOOK)
            continue
        now, half, at = t in _VC_NOW, _halved(t), quiet.clock()
        _VC_AT.update(track=t, since=at)
        try:
            if not vclean_ready(t):
                vclean_make(t, **(dict(now=True) if now else {}))
                if now and not half and vclean_ready(t):
                    _times((quiet.clock() - at) / max(1.0, _secs(t)))
        except quiet.Crowded:
            _VC_REST[0] = quiet.clock() + (VC_FULL if now else VC_CROWDED)
            _VC_AT["crowded"] = True
            continue
        except quiet.Stopped:
            continue            # (something plays: it is done later, if it is still asked for then)
        except Exception as e:
            _VC_FAILED.add(t)
            print(f"    vocals not cleaned (t{t}): {str(e)[:120]}", flush=True)
        finally:
            _VC_AT["track"] = None
        with _VC_LOCK:
            _VC_BUSY.pop(t, None)
            _VC_NOW.pop(t, None)


def vclean_ask(loops, away=False):
    """A chopper that plays songs as they are asks for their clean vocals again. -> True while they are still to come."""
    for t in {int(q["track"]) for q in loops or () if q and not q.get("bounce") and q.get("track") is not None}:
        vclean_start(t, away)
    return vclean_pending(loops)


def vclean_tracks(loops, clean=None):
    """The songs a chopper plays clean (its loops: a song's, or a bounce, never cleaned): clean None or True (its slot's
    clean, on unless False), those whose clean vocals are ready, the others started; a list, those already resolved
    (skip_render resolves them once, so its cache's name and its render agree); False, none. -> sorted track ids"""
    if clean is False:
        return []
    ts = {int(q["track"]) for q in loops or () if q and not q.get("bounce") and q.get("track") is not None}
    if isinstance(clean, (list, tuple)):
        return sorted(ts & {int(x) for x in clean})
    out = []
    for t in sorted(ts):
        if vclean_ready(t):
            out.append(t)
        else:
            vclean_start(t)
    return out


@lru_cache(maxsize=512)
def _fits(clean, stem, changed):
    """Is the one as long as the other, frame for frame, at the same rate?"""
    import soundfile as sf
    try:
        a, b = sf.info(clean), sf.info(stem)
    except (OSError, RuntimeError):
        return False
    return (a.frames, a.samplerate) == (b.frames, b.samplerate)


def vclean_lead(track):
    """The song's clean vocals as a Vocals track plays them (render's lead), or None: not made yet, or not in time with its stem."""
    f, src = vclean_file(track), core.DIR / f"t{int(track)}" / "vocals.flac"
    return f if vclean_ready(track) and _fits(str(f), str(src), (f.stat().st_mtime_ns, src.stat().st_mtime_ns)) else None


def defer_lead(track, stem, lead):
    """"Lead only" for a request that must not wait -> (whether to render the lead, what to say). Not made yet: the voice as it is, and it is
    asked for as a chopper asks (vclean_start); lead_failed: it can't be made, so there is nothing to wait for."""
    if lead is not True or stem != "vocals":
        return False, {}
    if vclean_lead(track):
        return True, {}
    if vclean_start(track):
        return False, dict(lead_pending=True)
    return (True, {}) if vclean_lead(track) else (False, dict(lead_failed=True))


def vclean_pending(loops, clean=None):
    """True while a chopper with clean on plays a song as it is because its clean vocals are being made."""
    if clean is False:
        return False
    with _VC_LOCK:
        return any(q and not q.get("bounce") and q.get("track") is not None and (int(q["track"]) in _VC_BUSY or int(q["track"]) in _VC_NOW) for q in loops or ())


def vclean_loops(L, clean=None):
    """A chopper's loops (vchop's, cleaned) with {"clean": 1} on those that play their song's clean vocals
    (vclean_tracks), so the material's cache name says so."""
    ts = set(vclean_tracks(L, clean))
    return [dict(q, clean=1) if not q.get("bounce") and q.get("track") is not None and int(q["track"]) in ts else q for q in L]


def vclean_bars(track, bar0, n):
    """The song's bars of its clean vocals, cut as vchop._vocal_bars cuts the stem's, at the library's rate. -> (2, N)"""
    from .prep import library
    return song_bars(vclean_file(track), library()[int(track)]["bars"], bar0, n, C.SR)[0]


def vclean_audio(q, y, n, tv=100):
    """A chopper loop's audio as its material takes it: its song's clean vocals over the same bars (level-matched and
    its Transients shaped as y, the stem as it is, was) when q is marked clean, else y. The material's cuts come from
    y, so a chop sits on the same spot either way. A clean file that cannot be read, or reads another length: y."""
    if not q.get("clean"):
        return y
    from .loops import skip_gain
    from .render import transients_loop
    try:
        z = vclean_bars(q["track"], q.get("bar0") or 0, n)
    except (FileNotFoundError, KeyError, OSError, TypeError, ValueError, IndexError, RuntimeError):
        return y
    if z.shape[0] == 1:
        z = np.repeat(z, 2, 0)
    z = z[:2]
    if z.shape != y.shape:
        return y
    z = (z * skip_gain(z)).astype(np.float32)
    return transients_loop(z, C.SR, tv) if tv < 100 else z


# ---- the work itself (in its own process: python -m digitalcrate.mix.vclean <track>)
VCLEAN_GONE = 15.0   # dB: a stage that leaves less than this of a sounding stretch took it all for what it removes
VCLEAN_WIN = 0.4     # s: judged over this window, and faded back in over it
VCLEAN_SPLIT = 6000.0   # Hz: a softened stage acts below this only (its mask flickers into a hiss above it)
VCLEAN_MED = 9          # STFT frames (12 ms apart): a softened stage's mask, a median over this many in time...
VCLEAN_BINS = 5         # ...then a mean over this many bins (21.5 Hz apart) in frequency


def vclean_keep(x, y, sr=None):
    """A stage's output y, except where it took all of a sung stretch of its input x (within 20 dB of x's loud level,
    y VCLEAN_GONE dB or more under it over VCLEAN_WIN): a karaoke model hears a chorus of stacked voices, or a voice it
    takes for backing, as no lead at all. There x stays, faded in and out over the window, so a chop is never left
    silent. (2, n) each -> (2, n)"""
    sr = sr or C.SR
    F = max(1, int(0.01 * sr))
    nf = x.shape[1] // F
    if not nf:
        return y

    def e(z):   # (the energy over the window, in 10 ms frames)
        f = (z[:, :nf * F].astype(np.float64) ** 2).mean(0).reshape(nf, F).mean(1)
        W = max(1, int(VCLEAN_WIN * sr / F))
        return np.convolve(f, np.ones(W) / W, "same") + 1e-12
    ex, ey = e(x), e(y)
    dx = 10 * np.log10(ex)
    gone = (dx > np.percentile(dx, 95) - 20) & (10 * np.log10(ey) < dx - VCLEAN_GONE)
    if not gone.any():
        return y
    W = max(1, int(VCLEAN_WIN * sr / F))
    m = np.clip(np.convolve(gone.astype(np.float64), np.ones(W) / W, "same") * 2, 0, 1)   # (all of x inside, faded at the edges)
    m = np.interp(np.arange(x.shape[1]), np.arange(nf) * F + F / 2, m).astype(np.float32)
    return (y * (1 - m) + x * m).astype(np.float32)


def vclean_soft(x, y, sr=None):
    """A stage's output y made gentler on its input x: y's own mask (|Y|/|X|, at most 1) smoothed (a median over
    VCLEAN_MED frames, a mean over VCLEAN_BINS bins) and laid on x, so it no longer flickers from frame to frame (the
    watery, hissing "musical noise"); and above VCLEAN_SPLIT x as it was (a zero-phase crossover, 1 kHz wide). By ear,
    the de-reverb's hiss and aliasing on wet, lossy vocals was there; measured on 9 songs it halves the mask's flicker
    under 8 kHz and takes it to the input's own above, for about 4 dB less taken off the reverb tails. (2, n) -> (2, n)"""
    import scipy.signal as ss
    from scipy.ndimage import median_filter, uniform_filter1d
    sr = sr or C.SR
    n, hop = 2048, 512
    z = np.zeros_like(y)
    for ch in range(y.shape[0]):
        _, _, X = ss.stft(x[ch], sr, nperseg=n, noverlap=n - hop)
        _, _, Y = ss.stft(y[ch], sr, nperseg=n, noverlap=n - hop)
        G = np.clip(np.abs(Y) / (np.abs(X) + 1e-8), 0, 1).astype(np.float32)
        del Y
        G = uniform_filter1d(median_filter(G, size=(1, VCLEAN_MED)), VCLEAN_BINS, axis=0)
        z[ch] = ss.istft(X * G, sr, nperseg=n, noverlap=n - hop)[1][:y.shape[1]]
    F = np.fft.rfft(z - x, axis=1)
    f = np.fft.rfftfreq(x.shape[1], 1 / sr)
    g = 0.5 - 0.5 * np.cos(np.pi * np.clip((VCLEAN_SPLIT + 500 - f) / 1000, 0, 1))   # (1 below, 0 above, raised cosine)
    return (x + np.fft.irfft(F * g, x.shape[1], axis=1)).astype(np.float32)


def vclean_song(track):
    """Clean one song's vocals stem: each of config.VCLEAN_MODELS in turn (audio-separator, its wanted stem; then
    vclean_keep or vclean_soft as it is marked), the result the stem's length, written beside it."""
    import soundfile as sf
    from .. import models
    from .core import _cache_output
    src = core.DIR / f"t{int(track)}" / "vocals.flac"
    x = load_audio(src, C.SR, two=False)[0]
    tmp = C.DATA_DIR / "tmp_sep"
    tmp.mkdir(parents=True, exist_ok=True)
    cur, made, half, done = src, [], _half(track), 0
    for f in tmp.glob("vclean*-half-t*.wav"):          # (of songs nobody came back to)
        if f != half and time.time() - f.stat().st_mtime > 14 * 86400:
            f.unlink(missing_ok=True)
    if _halved(track) and sf.info(str(half)).frames == x.shape[1]:
        x, cur, done = sf.read(str(half), dtype="float32", always_2d=True)[0].T, half, 1
    try:
        for n, (model, stem, how) in enumerate(C.VCLEAN_MODELS):
            if n < done:
                continue
            y = models.separator_stem(cur, x.shape[1], model, stem)
            models.let_go()                            # (the next one needs the room)
            x = vclean_keep(x, y) if how == "keep" else vclean_soft(x, y) if how == "soft" else y
            cur = tmp / f"vclean-t{int(track)}-{n}.wav"
            sf.write(str(cur), x.T, C.SR, subtype="FLOAT")
            if n == 0 and len(C.VCLEAN_MODELS) > 1:
                cur.replace(half)
                cur = half
            else:
                made.append(cur)
        with _cache_output(vclean_file(track)) as out:
            sf.write(str(out), x.T, C.SR, format="FLAC", subtype="PCM_16")
        half.unlink(missing_ok=True)
    finally:
        for f in made:
            f.unlink(missing_ok=True)


if __name__ == "__main__":
    import signal
    from ..memguard import priority, wait
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))      # (so that what it was writing is taken away)
    priority()
    if "wait" in sys.argv[2:]:         # (the app looks at the memory itself before it starts one)
        wait("cleaning vocals")
    vclean_song(int(sys.argv[1]))


# loops (before this module) hashes a chopper's clean songs through this (its VOCAL hooks)
from . import loops as _LP   # noqa: E402
_LP.VOCAL["clean"] = vclean_tracks
# and render plays a Vocals track's lead from here
from . import render as _RD   # noqa: E402
_RD.LEAD.update(file=vclean_lead, v=VCLEAN_V)
