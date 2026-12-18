"""Check feature boundaries, historical parity and one complete game per frozen arm."""
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from draw import SIZES, name
from pack import HERE, split
from calibrate import replay, summary


def verify(folder, bins, raw=None):
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    for baseline, count in [("neon_baseline",300), ("cpu_slack",180)]:
        with (HERE.parent / baseline / "results/paired.csv").open() as f:
            old = {r["seed"] for r in csv.DictReader(f)}
        assert len(old) == count and not old.intersection(seeds)
    play = bins / "digkiwi-play"
    decide = bins / "digkiwi-decide"
    original = "15818451016100473251"
    trace = subprocess.check_output([play, "--seed", original, "--strategy", "flux",
                                     "--uniform", "--limit", "161", "--trace"])
    *moves, end = map(json.loads, trace.splitlines())
    assert len(moves) == 159 and end["status"] == "finish"
    assert sum(len(t["decision"]["inputs"]) for t in moves) == 729
    print("Flux 159 and 729 keys", flush=True)
    for arm in SIZES:
        filename = name(0, arm)
        if raw:
            blob = (raw / filename).read_bytes()
        else:
            with ZipFile(folder / "games.zip") as z:
                blob = z.read(filename)
        turns, end, _ = split(blob, seeds[0], arm)
        out = subprocess.check_output([play, "--seed", seeds[0], "--strategy", arm,
                                       "--limit", "175", "--trace"])
        rerun, result, _ = split(gzip.compress(out), seeds[0], arm)
        assert result == end
        assert [dict(t, wall_us=0) for t in turns] == [dict(t, wall_us=0) for t in rerun]
        order = [87, 0, 160, 86, 1, 87, len(turns)-1, 0]
        o = turns[0]["observation"]
        bad = [dict(o, seed=seeds[0]), dict(o, next=o["next"]+["L"]),
               dict(o, next=o["next"][:-1]), dict(o, spawned=9), dict(o, deadline=[])]
        payload = b"".join(json.dumps(q).encode()+b"\n" for q in
                           bad + [turns[i]["observation"] for i in order])
        output = subprocess.check_output([decide, "--strategy", arm], input=payload)
        results = list(map(json.loads, output.splitlines()))
        assert [d["action"] for d in results[:len(bad)]] == ["error"]*len(bad)
        assert results[len(bad):] == [turns[i]["decision"] for i in order]
        print(arm, "all", len(turns), "locks and RPC checks matched", flush=True)


def fixtures(folder, bins):
    runs = {}
    for f in ("flux-2pps", "field-100l"):
        runs[f] = {}
        for arm in SIZES:
            print(f, arm, flush=True)
            runs[f][arm] = replay(bins / "digkiwi-decide", arm, f)
    (folder / "fixtures.json").write_text(json.dumps(dict(linux=summary(runs), raw_ms=runs),
                                                     indent=2)+"\n")


if __name__ == "__main__":
    assert __debug__
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("bins", type=Path)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--fixtures", action="store_true")
    args = parser.parse_args()
    if args.fixtures:
        fixtures(args.folder, args.bins.resolve())
    else:
        verify(args.folder, args.bins.resolve(), args.raw)
