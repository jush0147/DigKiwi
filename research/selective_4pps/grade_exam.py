#!/usr/bin/env python3
"""Pure-stdlib grader reproducing Opus's 2,422-board headroom exam (PACE=0.535, RATE=183.2)."""
import collections
import json
import math
import random
import sys

PACE = 0.535
RATE = 183.2
T = "IOTSZJL"
SPAWN = {
    "I": [(1, 0), (1, 1), (1, 2), (1, 3)],
    "O": [(1, 1), (1, 2), (2, 1), (2, 2)],
    "T": [(1, 0), (1, 1), (1, 2), (2, 1)],
    "S": [(1, 0), (1, 1), (2, 1), (2, 2)],
    "Z": [(1, 1), (1, 2), (2, 0), (2, 1)],
    "J": [(1, 0), (1, 1), (1, 2), (2, 0)],
    "L": [(1, 0), (1, 1), (1, 2), (2, 2)],
}


def _cells(p, r):
    c = SPAWN[p]
    for _ in range(r):
        c = [(-x, y) for y, x in c]
    y = min(a for a, _ in c)
    x = min(b for _, b in c)
    return [(a - y, b - x) for a, b in c]


SHAPE = {(p, r): _cells(p, r) for p in T for r in range(4)}


def after(o, d):
    rows = list(o["rows"])
    g = o["garbage_rows"]
    for y, x in SHAPE[(d["piece"], d["rotation"])]:
        y += d["row"]
        x += d["column"]
        assert not ((rows[y] >> x) & 1), "overlap"
        rows[y] |= 1 << x
    dig = any(r == 1023 for r in rows[:g])
    rest = [r for r in rows[g:] if r != 1023]
    cap = sum(r << (10 * i) for i, r in enumerate(rest))
    hand = T.index(o["current"] if d["inputs"][0] == "Hold" else o["hold"])
    return (cap, hand, int(dig))


def load_measured(path):
    B = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            h, *locks = line.split(";")
            s, t = h.split(",")[:2]
            v = [x.split(",") for x in locks]
            words = [float(x[0]) for x in v]
            costs = [[float(y) / 1000.0 for y in x[1:]] for x in v]
            B[(s, int(t))] = (words, costs)
    return B


def load_decisions(path):
    picks = {}
    times = collections.defaultdict(list)
    gone = collections.Counter()
    names = []
    with open(path) as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            s, t_str, v_str, o_str, *rest = parts
            key = (s, int(t_str))
            o = json.loads(o_str)
            v = [tuple(int(x) for x in q.split(",")[:3]) for q in v_str.split(";")]
            row = {}
            for entry in rest:
                name, payload = entry.split("=", 1)
                if name not in names:
                    names.append(name)
                ms_str, d_str = payload.split(" ", 1)
                ms = float(ms_str)
                d = json.loads(d_str)
                a = after(o, d) if d["action"] == "play" else None
                if a in v:
                    row[name] = v.index(a)
                else:
                    row[name] = -1
                    gone[name] += 1
                times[name].append(ms)
            picks[key] = row
    return picks, times, gone, names


def cluster_ratio_ci(seed_list, gains, oks, n_boot=10000, seed=1):
    # Group sums by seed (whole walks)
    by_seed_g = collections.defaultdict(float)
    by_seed_ok = collections.defaultdict(float)
    for s, g, ok in zip(seed_list, gains, oks):
        by_seed_g[s] += g
        by_seed_ok[s] += ok
    uniq = sorted(by_seed_g.keys())
    k = len(uniq)
    sg = [by_seed_g[s] for s in uniq]
    so = [by_seed_ok[s] for s in uniq]
    obs = sum(sg) / sum(so)
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        num = 0.0
        den = 0.0
        for _ in range(k):
            idx = rng.randrange(k)
            num += sg[idx]
            den += so[idx]
        boots.append(num / den)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    return obs, lo, hi


def main():
    main_csv, dec_tsv = sys.argv[1], sys.argv[2]
    B = load_measured(main_csv)
    picks, times, gone, names = load_decisions(dec_tsv)

    keys = [b for b in B if len(B[b][0]) < 2 or b in picks]
    seed_list = [b[0] for b in keys]
    print(
        f"{len(keys)} total boards ({len(picks)} with a choice, {len(keys)-len(picks)} single-lock); "
        f"unmeasured picks: {dict(gone)}"
    )

    if "shipped" in names:
        same0 = sum(1 for b in picks if picks[b]["shipped"] == 0)
        print(f"Parity check: shipped matches original lock-0 on {same0}/{len(picks)} ({100*same0/len(picks):.2f}%)")

    def against(a, b):
        gains = []
        oks = []
        changed = 0
        better = 0
        worse = 0
        for q in keys:
            if q not in picks:
                gains.append(0.0)
                oks.append(1.0)
                continue
            xa = picks[q][a]
            xb = picks[q][b]
            if xa < 0 or xb < 0:
                gains.append(0.0)
                oks.append(0.0)
                continue
            oks.append(1.0)
            if xa != xb:
                changed += 1
                u = B[q][1][xb]
                v = B[q][1][xa]
                m = min(len(u), len(v))
                diff = sum(u[i] - v[i] for i in range(m)) / m
                gains.append(diff)
                if diff > 0:
                    better += 1
                elif diff < 0:
                    worse += 1
            else:
                gains.append(0.0)
        obs, lo, hi = cluster_ratio_ci(seed_list, gains, oks)
        pct = [100.0 * x / PACE for x in (obs, lo, hi)]
        pc = [RATE * (1.0 - 1.0 / (1.0 + p / 100.0)) for p in pct]
        ok_n = sum(oks)
        print(
            f"{a:10} vs {b:10}: changed {changed:4}/{int(ok_n)} ({100*changed/ok_n:4.1f}%), "
            f"saves {pct[0]:+.2f}% [{pct[1]:+.2f}, {pct[2]:+.2f}], "
            f"100L equiv {-pc[0]:+.2f} [{-pc[2]:+.2f}, {-pc[1]:+.2f}] pcs; "
            f"better {better}, worse {worse}"
        )

    pairs = []
    if "sel_v3" in names and "fun_base" in names:
        pairs.append(("sel_v3", "fun_base"))
    if "sel_v3" in names and "sel_v2" in names:
        pairs.append(("sel_v3", "sel_v2"))
    if "sel_v2" in names and "fun_base" in names:
        pairs.append(("sel_v2", "fun_base"))
    if "sel_v2" in names and "shipped" in names:
        pairs.append(("sel_v2", "shipped"))
    if "fun_base" in names and "shipped" in names:
        pairs.append(("fun_base", "shipped"))
    for a, b in pairs:
        against(a, b)

    # Also compare every variant directly against original exam lock-0 (shipped)
    print("\nAgainst original exam lock-0 (shipped):")
    for a in names:
        gains, oks, changed, better, worse = [], [], 0, 0, 0
        for q in keys:
            if q not in picks:
                gains.append(0.0)
                oks.append(1.0)
                continue
            xa = picks[q][a]
            if xa < 0:
                gains.append(0.0)
                oks.append(0.0)
                continue
            oks.append(1.0)
            if xa != 0:
                changed += 1
                u, v = B[q][1][0], B[q][1][xa]
                m = min(len(u), len(v))
                diff = sum(u[i] - v[i] for i in range(m)) / m
                gains.append(diff)
                better += int(diff > 0)
                worse += int(diff < 0)
            else:
                gains.append(0.0)
        obs, lo, hi = cluster_ratio_ci(seed_list, gains, oks)
        pct = [100.0 * x / PACE for x in (obs, lo, hi)]
        pc = [RATE * (1.0 - 1.0 / (1.0 + p / 100.0)) for p in pct]
        ok_n = sum(oks)
        print(
            f"{a:10} vs lock-0    : changed {changed:4}/{int(ok_n)} ({100*changed/ok_n:4.1f}%), "
            f"saves {pct[0]:+.2f}% [{pct[1]:+.2f}, {pct[2]:+.2f}], "
            f"100L equiv {-pc[0]:+.2f} [{-pc[2]:+.2f}, {-pc[1]:+.2f}] pcs; "
            f"better {better}, worse {worse}"
        )

    print("\nLatency on 2,422 choice boards (4 cores):")
    for n in names:
        ts = sorted(times[n])
        m = sum(ts) / len(ts)
        p95 = ts[int(0.95 * len(ts))]
        mx = ts[-1]
        o250 = sum(1 for x in ts if x > 250.0)
        print(f"  {n:10}: mean={m:6.2f}ms, p95={p95:6.2f}ms, max={mx:6.2f}ms, >250ms={o250}/{len(ts)} ({100*o250/len(ts):.3f}%)")


if __name__ == "__main__":
    main()
