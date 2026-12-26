"""What failed but may not stop the rest: said in the log, so a part that is missing can be traced."""
import sys


def warn(what, e):
    print(f"{what} failed: {type(e).__name__}: {str(e)[:300]}", file=sys.stderr, flush=True)
