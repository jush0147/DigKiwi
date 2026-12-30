#!/usr/bin/env python3
"""Self-contained grader for NC-Reveal exam arms (PACE=0.535, RATE=183.2, Tail-156 theta=1.67)."""
import collections
import json
import math
import random
import sys

PACE = 0.535
RATE = 183.2
THETA = 1.67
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


def cluster_ratio_ci(seeds, gains, oks, n_boot=10000, seed=42):
    by_seed_g = collections.defaultdict(float)
    by_seed_o = collections.defaultdict(float)
    for s, g, o in zip(seeds, gains, oks):
        by_seed_g[s] += g
        by_seed_o[s] += o
    uniq = sorted(by_seed_g.keys())
    sg = [by_seed_g[s] for s in uniq]
    so = [by_seed_o[s] for s in uniq]
    obs = sum(sg) / sum(so)
    rng = random.Random(seed)
    k = len(uniq)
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
    return obs, boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]


def lse_cost(costs, theta):
    # Lower cost is better; exp(-theta * c) up-weights low-cost (fast/tail-156) futures.
    m = len(costs)
    mx = max(-theta * c for c in costs)
    return -(mx + math.log(sum(math.exp(-theta * c - mx) for c in costs) / m)) / theta


def main():
    main_csv = sys.argv[1]
    arm_files = sys.argv[2:]
    B = load_measured(main_csv)
    sample_vals = next(iter(B.values()))[1][0]
    print(f"Loaded {len(B)} boards; sample costs[0][:5] = {sample_vals[:5]}")

    for path in arm_files:
        picks, times, gone, names = load_decisions(path)
        arm = [n for n in names if n != "shipped"][0]
        keys = [b for b in B if len(B[b][0]) < 2 or b in picks]
        seeds = [b[0] for b in keys]

        mean_gains, lse_gains, oks = [], [], []
        changed = better = worse = 0
        for q in keys:
            if q not in picks:
                mean_gains.append(0.0)
                lse_gains.append(0.0)
                oks.append(1.0)
                continue
            xa = picks[q][arm]
            xb = picks[q]["shipped"]
            if xa < 0 or xb < 0:
                mean_gains.append(0.0)
                lse_gains.append(0.0)
                oks.append(0.0)
                continue
            oks.append(1.0)
            if xa != xb:
                changed += 1
                u = B[q][1][xb]
                v = B[q][1][xa]
                m = min(len(u), len(v))
                diff_mean = sum(u[i] - v[i] for i in range(m)) / m
                diff_lse = lse_cost(u[:m], THETA) - lse_cost(v[:m], THETA)
                mean_gains.append(diff_mean)
                lse_gains.append(diff_lse)
                if diff_mean > 0:
                    better += 1
                elif diff_mean < 0:
                    worse += 1
            else:
                mean_gains.append(0.0)
                lse_gains.append(0.0)

        m_obs, m_lo, m_hi = cluster_ratio_ci(seeds, mean_gains, oks)
        t_obs, t_lo, t_hi = cluster_ratio_ci(seeds, lse_gains, oks)
        mp = [100.0 * x / PACE for x in (m_obs, m_lo, m_hi)]
        tp = [100.0 * x / PACE for x in (t_obs, t_lo, t_hi)]
        pc = [RATE * (1.0 - 1.0 / (1.0 + p / 100.0)) for p in mp]

        ts = sorted(times[arm])
        lat_mean = sum(ts) / len(ts)
        lat_p95 = ts[int(0.95 * len(ts))]
        lat_max = ts[-1]
        o250 = sum(1 for x in ts if x > 250.0)
        ok_n = int(sum(oks))

        print(f"\n=== {arm} vs shipped (unmeasured={dict(gone)}) ===")
        print(f"  Changed : {changed}/{ok_n} ({100*changed/ok_n:.2f}% all, {100*changed/len(picks):.2f}% of 2422 choice); better={better}, worse={worse}")
        print(f"  MeanPace: {mp[0]:+.3f}% [{mp[1]:+.3f}%, {mp[2]:+.3f}%]  (100L equiv {-pc[0]:+.2f} [{-pc[2]:+.2f}, {-pc[1]:+.2f}] pcs)")
        print(f"  Tail167 : {tp[0]:+.3f}% [{tp[1]:+.3f}%, {tp[2]:+.3f}%]")
        print(f"  Latency : mean={lat_mean:.2f}ms, p95={lat_p95:.2f}ms, max={lat_max:.2f}ms, >250ms={o250}/{len(ts)}")


if __name__ == "__main__":
    main()
