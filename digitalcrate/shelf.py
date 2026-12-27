"""Large tables that are read and never changed, such as every sample's sound vector, kept out of the app's own memory.

    shelve(x)     the same array, number for number, read from a file of its own instead of from memory: macOS keeps of it in memory what is in use
                  while there is room, and drops the rest without writing it to swap. The file has no name and is gone with the app. Read only
    sweep()       hand what was freed back to macOS now: after a fit has let go of its working arrays, Python alone would keep the space

The file is in the temporary folder, on the Mac's own disk: never beside the library, whose drive may be unplugged while the app runs."""
import mmap
import tempfile

import numpy as np

LEAST = 4 << 20        # bytes: less than this isn't worth a file


def shelve(x):
    if not isinstance(x, np.ndarray) or x.nbytes < LEAST or x.dtype.hasobject:
        return x
    order = "F" if x.flags.f_contiguous and not x.flags.c_contiguous else "C"          # (as it lies: the same sums in the same order)
    try:
        with tempfile.TemporaryFile() as f:
            f.write(memoryview(np.asarray(x, order=order).ravel(order="K")))
            f.flush()
            m = mmap.mmap(f.fileno(), x.nbytes, access=mmap.ACCESS_READ)
    except (OSError, ValueError):      # (no room on the disk: it stays where it is)
        return x
    return np.frombuffer(m, x.dtype).reshape(x.shape, order=order)


def sweep():
    try:
        import ctypes
        ctypes.CDLL(None).malloc_zone_pressure_relief(None, ctypes.c_size_t(0))
    except (OSError, AttributeError):
        pass                           # (not macOS)
