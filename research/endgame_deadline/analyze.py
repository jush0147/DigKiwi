#!/usr/bin/env python3
"""Cluster-bootstrapped CRN analysis for Endgame Deadline Chasing study."""
import collections
import csv
import math
import random
import sys


def load_rows(paths):
    rows = []
    for p in paths:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                rows.append(
                    {
                        "board_idx": int(r["board_idx"]),
                        "board_seed": int(r["board_seed"]),
                        "rem": int(r["rem"]),
                        "future_idx": int(r["future_idx"]),
                        "arm": r["arm"],
                        "won": int(r["won"]),
                        "decisions": int(r["decisions"]),
                        "total_ms": float(r["total_ms"]),
                        "max_ms": float(r["max_ms"]),
                        "grav_viol": int(r["grav_viol"]),
                        "nc_trig": int(r["nc_trig"]),
                        "nc_sw": int(r["nc_sw"]),
                    }
                )
    return rows


def cluster_boot_compare(by_board_a, by_board_b, n_boot=10000, seed=20261229):
    boards = sorted(set(by_board_a.keys()) & set(by_board_b.keys()))
    nb = len(boards)
    wa = [sum(by_board_a[b]) for b in boards]
    wb = [sum(by_board_b[b]) for b in boards]
    na = [len(by_board_a[b]) for b in boards]
    tot_n = sum(na)
    pa = sum(wa) / tot_n
    pb = sum(wb) / tot_n
    diff = pb - pa
    ratio = pb / pa if pa > 0 else float("nan")

    rng = random.Random(seed)
    diffs = []
    ratios = []
    for _ in range(n_boot):
        sa = 0
        sb = 0
        sn = 0
        for _ in range(nb):
            i = rng.randrange(nb)
            sa += wa[i]
            sb += wb[i]
            sn += na[i]
        diffs.append((sb - sa) / sn)
        if sa > 0:
            ratios.append(sb / sa)
    diffs.sort()
    ratios.sort()
    lo_d, hi_d = diffs[int(0.025 * n_boot)], diffs[int(0.975 * n_boot)]
    lo_r = ratios[int(0.025 * len(ratios))] if ratios else float("nan")
    hi_r = ratios[int(0.975 * len(ratios))] if ratios else float("nan")
    p_ge = sum(1 for d in diffs if d <= 0.0) / n_boot
    return {
        "n_boards": nb,
        "n_cont": tot_n,
        "wins_a": sum(wa),
        "wins_b": sum(wb),
        "pa": pa,
        "pb": pb,
        "diff": diff,
        "diff_ci": (lo_d, hi_d),
        "ratio": ratio,
        "ratio_ci": (lo_r, hi_r),
        "p_one_sided": p_ge,
    }


def main():
    rows = load_rows(sys.argv[1:])
    arms = sorted(set(r["arm"] for r in rows))
    print(f"Loaded {len(rows)} rows across arms: {arms}\n")

    # Group by (arm, board_seed)
    by_arm_board = collections.defaultdict(lambda: collections.defaultdict(list))
    by_arm_rem_board = collections.defaultdict(
        lambda: collections.defaultdict(lambda: collections.defaultdict(list))
    )
    stats = collections.defaultdict(
        lambda: {"won": 0, "n": 0, "decs": 0, "ms": 0.0, "max_ms": 0.0, "gv": 0, "tr": 0, "sw": 0}
    )

    for r in rows:
        arm = r["arm"]
        b = r["board_seed"]
        by_arm_board[arm][b].append(r["won"])
        by_arm_rem_board[arm][r["rem"]][b].append(r["won"])
        s = stats[arm]
        s["won"] += r["won"]
        s["n"] += 1
        s["decs"] += r["decisions"]
        s["ms"] += r["total_ms"]
        if r["max_ms"] > s["max_ms"]:
            s["max_ms"] = r["max_ms"]
        s["gv"] += r["grav_viol"]
        s["tr"] += r["nc_trig"]
        s["sw"] += r["nc_sw"]

    print("=== Per-Arm Summary ===")
    for arm in arms:
        s = stats[arm]
        nb = len(by_arm_board[arm])
        ms_lock = s["ms"] / max(s["decs"], 1)
        print(
            f"{arm:14s}: {s['won']:3d}/{s['n']:3d} ({100*s['won']/s['n']:5.2f}%)  "
            f"boards={nb:2d}  decs={s['decs']:4d}  ms/lock={ms_lock:6.1f}  "
            f"max_ms={s['max_ms']:6.1f}  grav_viol={s['gv']}  nc={s['sw']}/{s['tr']}"
        )

    print("\n=== Paired Board-Clustered Comparisons ===")
    pairs = [
        ("base_331", "fix_all_48w"),
        ("base_331", "fix_all_192w"),
        ("fix_all_48w", "fix_all_192w"),
        ("fix_all_48w", "nc_deadline"),
        ("base_331", "nc_deadline"),
    ]
    for a, b in pairs:
        if a in by_arm_board and b in by_arm_board:
            res = cluster_boot_compare(by_arm_board[a], by_arm_board[b])
            if res["n_boards"] == 0:
                continue
            print(
                f"{b:13s} vs {a:12s} (N={res['n_boards']:2d} boards, {res['n_cont']:3d} cont): "
                f"{res['wins_b']:3d} vs {res['wins_a']:3d}  "
                f"ΔP={100*res['diff']:+6.2f}% [{100*res['diff_ci'][0]:+6.2f}%, {100*res['diff_ci'][1]:+6.2f}%]  "
                f"Ratio={res['ratio']:.3f}x [{res['ratio_ci'][0]:.3f}, {res['ratio_ci'][1]:.3f}]  "
                f"p(<=0)={res['p_one_sided']:.4f}"
            )
            # Per-rem breakdown
            for rem in [10, 9, 8, 7]:
                if rem in by_arm_rem_board[a] and rem in by_arm_rem_board[b]:
                    rr = cluster_boot_compare(
                        by_arm_rem_board[a][rem], by_arm_rem_board[b][rem], n_boot=2000
                    )
                    if rr["n_boards"] > 0:
                        print(
                            f"    rem={rem:2d} (N={rr['n_boards']:2d}, {rr['n_cont']:3d} cont): "
                            f"{rr['wins_b']:3d} vs {rr['wins_a']:3d}  "
                            f"ΔP={100*rr['diff']:+6.2f}%  Ratio={rr['ratio']:.3f}x"
                        )


if __name__ == "__main__":
    main()
