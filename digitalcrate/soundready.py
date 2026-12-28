"""soundfile made ready for threads.

soundfile reaches libsndfile through cffi, which builds its types the first time each is asked for. On Python 3.11 the garbage collector can run in the
middle of that and let another thread in. When that one builds the same type, there are two of it: Linux builds of cffi stop the whole process there
("realize_c_type.c: Assertion ... failed"), the others go on with types that do not match, and from then on no sound opens until a restart
(cffi issue 271, in 2.1.1). So they are all built once, with the collector off, before there are threads."""
import gc

_DONE = False


def ready():
    """builds every type soundfile has: well under a millisecond, and nothing the second time"""
    global _DONE
    if _DONE:
        return
    import soundfile as sf
    ffi, lib = getattr(sf, "_ffi", None), getattr(sf, "_snd", None)
    if ffi is None or lib is None:                                      # (another soundfile than the one we know: as it was)
        return
    on = gc.isenabled()
    gc.disable()
    try:
        for name in dir(lib):
            getattr(lib, name, None)                                    # (a function that is not on this system: None)
        names, structs, unions = ffi.list_types()
        for name in [*names, *(f"struct {x}" for x in structs), *(f"union {x}" for x in unions)]:
            kind = ffi.typeof(name)
            try:
                ffi.sizeof(kind)
            except ffi.error:                                           # (one with nothing known inside: asking for its fields stops Linux builds too)
                continue
            getattr(kind, "fields", None)                               # (a struct is only complete once they are asked for)
        _DONE = True
    finally:
        if on:
            gc.enable()
