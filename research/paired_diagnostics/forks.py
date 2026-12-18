"""Compare policies from identical boards. Account for unchanged starts separately."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from collect import SUFFIXES, check, path_hash, selected
from corpus import ARMS, RESEARCH, records
from diagnose import paired_hit

sys.path.append(str(RESEARCH/"cpu_slack"))
from gate import impossible, low
from clock_model import Clock


def score(replay, suffix):
    src = replay["prefix"]
    full = src["moves"] + suffix["moves"]
    proof = bound = None
    safe = True
    for i, m in enumerate(full[:161]):
        o, upper = m["observation"], m["upper_161"]
        safe &= low(o)
        if upper < o["remaining"] and bound is None:
            bound = i
        if proof is None and (bound is not None or (safe and impossible(o,upper))):
            proof = i
    def progress(t):
        return 100-full[t]["observation"]["remaining"] if len(full)>t else suffix["cleared"]
    clock = Clock(glide=False)
    elapsed = clock.setup
    for m in full[:161]:
        keys = len(m["keys"])
        # Original paths only. No Glide rewrite or contact-time simulation here.
        move = (m["wall_us"], False, False, 100-m["observation"]["remaining"],
                keys, keys, 0, 0, 0, False)
        elapsed += clock.price(move, proof=True)
    return dict(seed=replay["seed"], source=src["arm"], continuation=suffix["arm"],
                c100=src["cleared"], c140=progress(140), d=progress(161),
                gate=proof, bound=bound, status=suffix["status"], pieces=suffix["pieces"],
                key_count=sum(len(m["keys"]) for m in full), paths_hash=path_hash(full),
                projected_seconds_to_161=round(elapsed/1000,4))


def paired_change(event, keep, weights):
    # Several policies can bring the same opening to the checkpoint. Bootstrap
    # origins, preserving all four outcomes and all such prefixes together.
    counts = paired_hit(event, keep)
    del counts["exact_p"]
    net = event.astype(int)-keep.astype(int)
    reps = (weights @ net)/weights.sum(1)
    return dict(**counts, cluster_ci95=np.quantile(reps,[.025,.975]).tolist())


def summary(groups):
    src = [g[0]["source"] for g in groups]
    arms = list(SUFFIXES)+["keep"]
    def outcome(row):
        return row["pieces"] if row["status"]=="finish" else 1001
    table = np.array([[outcome(r) for r in g[:4]] +
                      [outcome(next(r for r in g if r["source"]==r["continuation"]))]
                      for g in groups])
    seeds, index = np.unique([g[0]["seed"] for g in groups], return_inverse=True)
    n = len(seeds)
    weights = np.random.default_rng(9981).multinomial(n,np.full(n,1/n),size=10000)[:,index]
    out = dict(prefixes=len(groups), seeds=len(set(g[0]["seed"] for g in groups)),
               prefix_counts=Counter(src), policies={})
    for arm in ("all",*ARMS):
        mask = np.array([arm in ("all",a) for a in src])
        rows = table[mask]
        stats = {}
        for j, name in enumerate(arms):
            stats[name] = dict(best=int(rows[:,j].min()), **{
                f"le{t}":(paired_change(rows[:,j]<=t,rows[:,-1]<=t,weights) if arm=="all"
                          else paired_hit(rows[:,j]<=t,rows[:,-1]<=t))
                for t in (161,165,170,175)})
        out["policies"][arm] = stats
    out["four_way"] = {f"le{t}":np.bincount((table[:,:4]<=t).sum(1),minlength=5).tolist()
                       for t in (161,165,170,175)}
    # A negative proof is one-sided. Absence of proof does not imply a finish.
    gates = np.array([[r["gate"] if r["gate"] is not None else 162 for r in g[:4]]
                      for g in groups])
    out["still_live_by_gate"] = {t:np.bincount((gates>t).sum(1),minlength=5).tolist()
                                 for t in (100,110,120,125,130,135,140,145,150,155,160)}
    out["distinct_seeds_le170"] = int(len(set(index[table[:,:4].min(1)<=170])))
    out["best_paths"] = [r for g in groups for r in g if outcome(r)==table.min()]
    out["timing"] = {}
    for a in SUFFIXES:
        group = [r for g in groups for r in g if r["continuation"]==a]
        out["timing"][a] = dict(
            D=float(np.mean([r["d"] for r in group])),
            median_seconds=float(np.median([r["projected_seconds_to_161"] for r in group])),
            gate_by140=sum(r["gate"] is not None and r["gate"]<=140 for r in group),
            gate_median=float(np.median([r["gate"] for r in group if r["gate"] is not None])))
    # Public rule on the full denominator. Apply a change ONLY to qualifying
    # prefixes. Every other record retains its original outcome including losses.
    policies = {}
    full = records()
    for a in ARMS:
        for b in SUFFIXES:
            changed = {r["seed"]:outcome(r) for g in groups for r in g
                       if r["source"]==a and r["continuation"]==b}
            original = [r for r in full if r["strategy"] == a]
            assert len(changed)==sum(r["cleared_at_100"]>=59 for r in original)
            new = [changed.get(r["seed"],outcome(r)) for r in original]
            policies[f"{a}-{b}"] = {f"le{t}":sum(v<=t for v in new) for t in (161,165,170,175)}
    out["per_5000"] = policies
    return out


def run(folder):
    groups = []
    with gzip.open(folder/"replays.jsonl.gz") as f:
        for r, replay in zip(selected(), map(json.loads, f), strict=True):
            check(r, replay)
            groups.append([score(replay, s) for s in replay["suffixes"]])
    with (folder/"forks.csv").open("w",newline="") as f:
        w = csv.DictWriter(f, fieldnames=groups[0][0],lineterminator="\n")
        w.writeheader()
        w.writerows(row for group in groups for row in group)
    (folder/"forks.json").write_text(json.dumps(summary(groups),indent=2,allow_nan=False)+"\n")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Keep assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    run(**vars(parser.parse_args()))
