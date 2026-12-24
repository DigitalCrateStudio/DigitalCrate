"""python -m digitalcrate.mixtape ID ID ...      an order for these songs, every join with its reasons

    --first ID  --last ID  --pin ID=PLACE       songs that stay where you put them (places from 1)
    --lock ID,ID                                a join to keep: the first straight into the second
    --tempo 4  --key 1  --mode meet|drift|steady  --bpm 122  --keep ID     how far songs may be moved
    --off ID (or all)                           songs that may be joined off the beat
    --shape rise|fall|arc|flat  --seed 0
    --as-given                                  judge the songs in the order given, moving none
    --groups                                    which of them run together
    --bridge A B                                which of the songs given go between A and B
    --json                                      the whole answer as JSON

A song not read yet is read first (a few seconds each) and kept in _data/mixtape. Nothing else is written.
"""
import argparse
import json
import sys

from . import bridges, evaluate, features, groups, suggest, timeline


def _args(argv):
    p = argparse.ArgumentParser(prog="python -m digitalcrate.mixtape", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ids", nargs="+", type=int)
    p.add_argument("--first", type=int)
    p.add_argument("--last", type=int)
    p.add_argument("--pin", action="append", default=[])
    p.add_argument("--lock", action="append", default=[])
    p.add_argument("--tempo", type=float)
    p.add_argument("--key", type=int)
    p.add_argument("--mode", choices=("meet", "drift", "steady"))
    p.add_argument("--bpm", type=float)
    p.add_argument("--keep", type=int, action="append", default=[])
    p.add_argument("--off", action="append", default=[])
    p.add_argument("--shape", choices=("rise", "fall", "arc", "flat"))
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--as-given", action="store_true")
    p.add_argument("--groups", action="store_true")
    p.add_argument("--bridge", type=int, nargs=2)
    p.add_argument("--json", action="store_true")
    return p.parse_args(argv)


def _name(s):
    return f"{s['artist']} - {s['title']}" if s["artist"] else s["title"] or f"song {s['track']}"


def _clock(s):
    return f"{int(s // 60)}:{int(s % 60):02d}"


def show(r, line, say=print):
    """An answer in words."""
    at = {t["track"]: t["at"] for t in line["tracklist"]}
    say(f"{len(r['order'])} songs, {_clock(line['length'])}" + (f", all at {r['bpm']:.1f} bpm" if r["bpm"] else ""))
    for n, s in enumerate(r["songs"]):
        t, k = s["tempo"], s["key"]
        say(f"\n{n + 1:3}  {_clock(at[s['track']]):>6}  [{s['track']}] {_name(s)}")
        say(f"             {t['bpm']:.1f} bpm" + (" by hand" if t["grid"] == "loose" else "") if t["bpm"] else "             no steady beat", )
        keys = [x["name"] for x in (k["start_was"], k["end_was"]) if x]
        say("             " + ("key unclear" if k["unsure"] else keys[0] if keys[0] == keys[-1] else f"{keys[0]}, ends in {keys[-1]}")
            + ("" if s["how"] == "as is" else f"; {s['say']}"))
        if n < len(r["joins"]):
            j = r["joins"][n]
            say(f"        > {j['word']}: " + "; ".join(w["say"] for w in j["why"][:3]))
    if r["not_placed"]:
        say(f"\nNot placed ({len(r['not_placed'])})")
        for x in r["not_placed"]:
            say(f"     [{x['track']}] {x['say']}")
    for x in r["asked"]:
        if x["size"] != "none":
            say("\nThe order could be better without " + (f"the lock {x['a']} into {x['b']}" if x["what"] == "lock" else f"the pin on {x['track']}"))
            break
    for x in r["notes"]:
        say(f"\n({x})")


def main(argv=None):
    a = _args(argv)
    lim = {k: v for k, v in dict(tempo=a.tempo, key=a.key, mode=a.mode, bpm=a.bpm, keep=a.keep).items() if v is not None}
    ids = a.ids + (a.bridge or [])
    feats, bad = features(ids, progress=lambda n, of, t: print(f"reading song {t} ({n + 1} of {of})", file=sys.stderr, flush=True))
    for t, why in bad.items():
        print(f"song {t} left out: {why}", file=sys.stderr)
    if a.bridge:
        if any(t not in feats for t in a.bridge):
            raise SystemExit("both ends of the gap must be readable")
        r = bridges(feats, *a.bridge, [t for t in feats if t not in a.bridge], lim)
        if a.json:
            print(json.dumps(r, indent=1))
            return r
        print(f"{a.bridge[0]} into {a.bridge[1]} is {r['now']['word']}: {r['now']['why'][0]['say']}")
        for b in r["bridges"]:
            print(f"  [{b['track']}] {b['word']}: " + " | ".join(j["why"][0]["say"] for j in b["joins"]))
        print(r["say"] or "", end="\n" if r["say"] else "")
        return r
    if a.groups:
        r = groups(feats, lim, a.seed)
        if a.json:
            print(json.dumps(r, indent=1))
            return r
        for g in r["groups"]:
            print(f"{g['say']}: {' '.join(map(str, g['songs']))}")
        for x in r["alone"]:
            print(f"  [{x['track']}] on its own: {x['say']}")
        return r
    try:
        if a.as_given:
            r = evaluate(feats, [t for t in dict.fromkeys(ids) if t in feats], lim)
        else:
            r = suggest(feats, lim, a.first, a.last, {int(t): int(p) - 1 for t, p in (x.split("=") for x in a.pin)},
                        [tuple(map(int, x.split(","))) for x in a.lock], off="all" if "all" in a.off else [int(t) for t in a.off],
                        shape=a.shape, seed=a.seed)
    except ValueError as e:
        raise SystemExit(str(e)) from None
    line = timeline(r, feats)
    if a.json:
        print(json.dumps(dict(plan=r, timeline=line, unreadable=bad), indent=1))
    else:
        show(r, line)
    return r


if __name__ == "__main__":
    main()
