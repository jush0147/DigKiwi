"""Exploratory ranking of public checkpoints. No actions, tuning, stops or exclusions."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
from scipy.stats import rankdata

from diagnostic import integer_correction
from draw import name
from pack import split

SCORES = ("progress", "original", "mean", "tail")
TIMES = (80, 120)
ARMS = ("kite", "wide")


def forecast(binary, observations):
    # Teacher generates synthetic leaves, never logged suffixes. Every position
    # receives exactly the same eight noise keys, all choosing six-lock search.
    leaves = []
    for j, o in enumerate(observations):
        data = b"".join(json.dumps([3*i+1, 0, o]).encode()+b"\n" for i in range(8))
        output = subprocess.check_output([binary], input=data)
        for row in map(json.loads, output.splitlines()):
            key, depth, digs, cap, hand, bag, holes, cost, future = row
            assert depth == 6 and not future
            leaves.append((j, key, cost, [cap, hand, bag, holes]))
    values = defaultdict(list)
    for start in range(0, len(leaves), 8000):
        batch = leaves[start:start+8000]
        query = b"".join(json.dumps(v).encode()+b"\n" for _,_,_,v in batch)
        lines = subprocess.check_output([binary, "encode"], input=query).splitlines()
        x = np.array(list(map(json.loads, lines)), dtype=np.int32)
        avg, tail = [integer_correction(x, m) for m in ("mean","tail")]
        for (j, key, cost, _), a, b in zip(batch, avg, tail, strict=True):
            values[j,key].append([-cost, a-cost, b-cost])
    for j, o in enumerate(observations):
        progress = 100 - o["remaining"]
        worlds = [values[j,3*i+1] for i in range(8)]
        predictions = [np.max(v, axis=0) for v in worlds if v]
        # Keep out-of-range boards in the denominator with a common penalty.
        estimates = np.mean(predictions, axis=0)/1000 if predictions else np.full(3,-3.)
        yield dict(worlds=len(predictions), progress=progress,
                   **dict(zip(SCORES[1:], estimates+progress)))


def measure(folder, binary):
    observations, records = [], []
    seeds = json.loads((folder / "draw.json").read_bytes())["seeds"]
    with ZipFile(folder / "games.zip") as z:
        for i, seed in enumerate(seeds):
            for arm in ARMS:
                turns, _, _ = split(z.read(name(i, arm)), seed, arm)
                for t in TIMES:
                    o = turns[t]["observation"]
                    assert o["locked"] == t
                    observations.append(o)
                    records.append(dict(i=i, arm=arm, t=t))
    for r,p in zip(records, forecast(binary, observations), strict=True):
        r.update(p)
    with (folder / "checkpoints.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def top_quarter(x):
    """Fractional inclusion of all ties at the cutoff. No draw or future tie-break."""
    n = len(x)//4
    cutoff = np.sort(x)[-n]
    top = x > cutoff
    ties = x == cutoff
    return top + ties*((n-top.sum())/ties.sum())


def auc(score, y):
    n = int(y.sum())
    if not 0 < n < len(y):
        return None
    return float((rankdata(score)[y].sum()-n*(n+1)/2)/(n*(len(y)-n)))


def report(folder):
    with (folder / "paired.csv").open() as f:
        outcomes = {(r["arm"],r["i"]): r for r in csv.DictReader(f)}
    with (folder / "checkpoints.csv").open() as f:
        forecasts = list(csv.DictReader(f))
    stats = {}
    for a in ARMS:
        for t in TIMES:
            rows = [r for r in forecasts if r["arm"] == a and int(r["t"]) == t]
            assert [int(r["i"]) for r in rows] == list(range(480))
            y = [outcomes[a,r["i"]] for r in rows]
            d = np.array([int(r["digs"]) for r in y])
            h = d >= 90
            finish = np.array([int(r["finish175"]) for r in y], dtype=bool)
            stats[f"{a}-{t}"] = obj = dict(n=len(d), ge90=int(h.sum()), finish175=int(finish.sum()),
                incomplete=sum(int(r["worlds"]) != 8 for r in rows), scores={})
            for k in SCORES:
                score = np.array([float(r[k]) for r in rows])
                w = top_quarter(score)
                obj["scores"][k] = dict(auc90=auc(score, h), auc175=auc(score, finish),
                    top120_digs=float(w @ d/120), retained90=float(w @ h),
                    retained_finish175=float(w @ finish))
    (folder / "checkpoints.json").write_text(json.dumps(stats, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    assert __debug__
    folder = Path(sys.argv[1])
    if len(sys.argv) == 3:
        measure(folder, sys.argv[2])
    report(folder)
