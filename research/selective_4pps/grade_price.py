#!/usr/bin/env python3
"""Pure-stdlib dual grader: Mean Pace (T->0) AND God-Run Price (T=1.67) on 3,206-board exam."""
import collections
import gzip
import json
import math
import random
import sys

PACE = 0.535
RATE = 183.2
T_GOD = 1.67
T_PIECES = "IOTSZJL"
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


SHAPE = {(p, r): _cells(p, r) for p in T_PIECES for r in range(4)}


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
    hand = T_PIECES.index(o["current"] if d["inputs"][0] == "Hold" else o["hold"])
    return (cap, hand, int(dig))


def price_t(xs, T=T_GOD):
    m0 = min(xs)
    s = sum(math.exp(-T * (x - m0)) for x in xs) / len(xs)
    return m0 - math.log(s) / T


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


def open_maybe_gz(path):
    return gzip.open(path, "rt") if path.endswith(".gz") else open(path, "r")


def load_decisions(paths):
    picks = collections.defaultdict(dict)
    times = collections.defaultdict(list)
    gone = collections.Counter()
    names = []
    for path in paths:
        with open_maybe_gz(path) as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                s, t_str, v_str, o_str, *rest = parts
                key = (s, int(t_str))
                o = json.loads(o_str)
                v = [tuple(int(x) for x in q.split(",")[:3]) for q in v_str.split(";")]
                for entry in rest:
                    name, payload = entry.split("=", 1)
                    if name not in names:
                        names.append(name)
                    ms_str, d_str = payload.split(" ", 1)
                    ms = float(ms_str)
                    d = json.loads(d_str)
                    a = after(o, d) if d["action"] == "play" else None
                    if a in v:
                        picks[key][name] = v.index(a)
                    else:
                        picks[key][name] = -1
                        gone[name] += 1
                    times[name].append(ms)
    return picks, times, gone, names


def cluster_ratio_ci(seed_list, gains, oks, n_boot=10000, seed=1):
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
    return obs, boots[int(0.025 * n_boot)], boots[int(0.975 * n_boot)]


def main():
    main_csv = sys.argv[1]
    dec_paths = sys.argv[2:]
    B = load_measured(main_csv)
    picks, times, gone, names = load_decisions(dec_paths)
    keys = [b for b in B if len(B[b][0]) < 2 or b in picks]
    seed_list = [b[0] for b in keys]
    print(f"{len(keys)} total boards ({len(picks)} choice), unmeasured: {dict(gone)}")

    def compare(a, b, mode):
        gains, oks, ch, bt, wr = [], [], 0, 0, 0
        for q in keys:
            if q not in picks:
                gains.append(0.0)
                oks.append(1.0)
                continue
            xa = 0 if a == "lock0" else picks[q][a]
            xb = 0 if b == "lock0" else picks[q][b]
            if xa < 0 or xb < 0:
                gains.append(0.0)
                oks.append(0.0)
                continue
            oks.append(1.0)
            if xa != xb:
                ch += 1
                u = B[q][1][xb]
                v = B[q][1][xa]
                m = min(len(u), len(v))
                if mode == "mean":
                    d = sum(u[i] - v[i] for i in range(m)) / m
                else:
                    d = price_t(u[:m], T_GOD) - price_t(v[:m], T_GOD)
                gains.append(d)
                bt += int(d > 0)
                wr += int(d < 0)
            else:
                gains.append(0.0)
        obs, lo, hi = cluster_ratio_ci(seed_list, gains, oks)
        pct = [100.0 * x / PACE for x in (obs, lo, hi)]
        if mode == "mean":
            pc = [RATE * (1.0 - 1.0 / (1.0 + p / 100.0)) for p in pct]
            extra = f"100L {-pc[0]:+.2f} [{-pc[2]:+.2f}, {-pc[1]:+.2f}] pcs"
        else:
            mult = [math.exp(T_GOD * 140.0 * x) for x in (obs, lo, hi)]
            extra = f"156L {mult[0]:.2f}x [{mult[1]:.2f}, {mult[2]:.2f}]"
        ok_n = sum(oks)
        print(
            f"  {a:13} vs {b:10} | chg {ch:4} ({100*ch/ok_n:4.1f}%) | "
            f"{pct[0]:+.2f}% [{pct[1]:+.2f}, {pct[2]:+.2f}] | {extra} | {bt}W/{wr}L"
        )

    pairs = [
        ("sel_v2", "fun_base"),
        ("sel_v2_blend", "fun_base"),
        ("sel_v2_lse", "fun_base"),
        ("sel_v2_blend", "sel_v2"),
        ("sel_v2_lse", "sel_v2"),
        ("sel_v2_blend", "lock0"),
        ("sel_v2_lse", "lock0"),
    ]
    for mode, title in [("mean", "MEAN PACE (T -> 0)"), ("price", f"GOD-RUN PRICE (T = {T_GOD})")]:
        print(f"\n=== {title} ===")
        for a, b in pairs:
            if (a == "lock0" or a in names) and (b == "lock0" or b in names):
                compare(a, b, mode)

    print("\n=== 4-CORE LATENCY (2,422 choice boards) ===")
    for n in names:
        ts = sorted(times[n])
        m = sum(ts) / len(ts)
        p95 = ts[int(0.95 * len(ts))]
        mx = ts[-1]
        o250 = sum(1 for x in ts if x > 250.0)
        print(f"  {n:13}: mean={m:6.2f}ms, p95={p95:6.2f}ms, max={mx:6.2f}ms, >250ms={o250}/{len(ts)} ({100*o250/len(ts):.3f}%)")


if __name__ == "__main__":
    main()
