"""Retrospective diagnostics only. The unit is always one of 5,000 openings."""
import argparse
from itertools import combinations
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.stats import hypergeom

from corpus import ARMS, RESEARCH, records

sys.path.append(str(RESEARCH / "tail_value"))
from tail_stats import contrast, paired_hit


def overlap(hit):
    """Null: independently permute rows in each column, keeping hit totals."""
    n = len(hit)
    counts = hit.sum(0).tolist()
    union = int(hit.any(axis=1).sum())
    # Exact distribution of union size after adding one independent set at a time.
    mass = np.array([1.])
    for k in counts:
        prev = np.flatnonzero(mass)[:, None]
        shared = np.arange(k+1)[None, :]
        step = hypergeom.pmf(shared, n, prev, k)
        new = np.zeros(len(mass) + k)
        np.add.at(new, prev + k - shared, step * mass[prev])
        assert np.isclose(new.sum(), 1)
        mass = new
    pairs = [int(hit[:, i] @ hit[:, j].astype(int)) for i, j in combinations(range(4), 2)]
    return dict(hits=counts, multiplicity=np.bincount(hit.sum(1), minlength=5).tolist(),
                union=union, expected_union=n*(1-math.prod(1-k/n for k in counts)),
                pairs=sum(pairs), expected_pairs=sum(i*j/n for i, j in combinations(counts, 2)),
                p_no_overlap=float(mass[-1]), p_union_le_observed=float(mass[:union+1].sum()))


def load():
    rows = records()

    def field(name):
        return np.array([r[name] for r in rows]).reshape(-1, 4)

    finish = field("status") == "finish"
    p = np.where(finish, field("pieces"), np.inf)
    checkpoints = {t: field(f"cleared_at_{t}") for t in (100, 140, 161)}
    return p, checkpoints, field("cpu_us")/1e6, field("pieces"), field("inputs_total")


def baseline(p, d):
    completed = np.isfinite(p)
    return dict(finished=int(completed.sum()), mean=float(p[completed].mean()),
                best=int(p.min()), **{f"le{t}": int(sum(p<=t)) for t in (161,165,170,175,180)},
                D=float(d.mean()), ge90=int(sum(d>=90)), ge92=int(sum(d>=92)),
                ge94=int(sum(d>=94)), ge95=int(sum(d>=95)),
                ge90_and_le175=int(sum((d>=90) & (p<=175))))


def analyze():
    p, c, cpu, moves, keys = load()
    d = c[161]
    stats = {}
    for i, name in enumerate(ARMS):
        stats[name] = dict(**baseline(p[:,i], d[:,i]), cpu_s=float(cpu[:,i].mean()),
                           keys_per_piece=float(keys[:,i].sum()/moves[:,i].sum()),
                           progress={str(t): float(a[:,i].mean()) for t, a in c.items()})
    pair = {}
    for i, j in combinations(range(4), 2):
        ok = np.isfinite(p[:,i]) & np.isfinite(p[:,j])
        pair[f"{ARMS[i]}-{ARMS[j]}"] = dict(
            finished=int(ok.sum()), diff=float((p[ok,i]-p[ok,j]).mean()),
            **{f"le{t}": paired_hit(p[:,i]<=t,p[:,j]<=t) for t in (161,165,170,175,180)},
            **{f"ge{t}": paired_hit(d[:,i]>=t,d[:,j]>=t) for t in range(90,98)})
    hist = {}
    for t, a in c.items():
        hist[t] = {}
        for i, arm in enumerate(ARMS):
            hist[t][arm] = {int(v): [int(mask.sum()), int(sum(d[mask,i]>=90)),
                                     int(sum(p[mask,i]<=175)), int(sum(p[mask,i]<=170))]
                            for v in np.unique(a[:,i]) if (mask := a[:,i] == v).any()}
    return dict(moves=int(moves.sum()), all_finish=int(np.isfinite(p).all(1).sum()),
                per_policy=stats, paired=pair, zero_upper95=1-0.05**(1/len(p)),
                oracle_mean=float(p.min(1).mean()),
                overlap={str(t):overlap(p<=t) for t in (170,175)}, by_progress=hist,
                shape={f"{ARMS[x]}-{ARMS[y]}":contrast(d[:, x], d[:, y])
                       for x,y in ((2,1),(3,2),(3,1))})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.write_text(json.dumps(analyze(), indent=2, allow_nan=False)+"\n")
