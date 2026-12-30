#!/usr/bin/env python3
"""Board-clustered bootstrap analysis of follower mismatch vs horizon/net.bin Goodharting."""
import collections
import csv
import math
import random
import sys


def main():
    by_b = collections.defaultdict(list)
    for p in sys.argv[1:]:
        with open(p, newline="") as f:
            for r in csv.DictReader(f):
                by_b[int(r["seed"])].append(
                    {
                        "d12_4": float(r["m12_h4"]) - float(r["s12_h4"]),
                        "d48_4": float(r["m48_h4"]) - float(r["s48_h4"]),
                        "d48_8": float(r["m48_h8"]) - float(r["s48_h8"]),
                        "d48_12": float(r["m48_h12"]) - float(r["s48_h12"]),
                        "d48_20": float(r["m48_h20"]) - float(r["s48_h20"]),
                        "dug_20": float(r["m48_dug20"]) - float(r["s48_dug20"]),
                    }
                )

    keys = sorted(by_b.keys())
    nb = len(keys)
    tot_f = sum(len(by_b[k]) for k in keys)
    print(f"=== Exam-to-Full-Game Transfer Diagnosis (N={nb} disagreement boards, {tot_f} paired CRN futures) ===\n")

    cols = [
        ("12w (128,44) H=4  [internal]", "d12_4"),
        ("48w shipped  H=4  [exact 48w]", "d48_4"),
        ("48w shipped  H=8  [exam H=8]", "d48_8"),
        ("48w shipped  H=12 [post-mix]", "d48_12"),
        ("48w shipped  H=20 [ground-tr]", "d48_20"),
        ("48w raw dug  H=20 [0 net.bin]", "dug_20"),
    ]

    board_means = {k: {c: sum(r[c] for r in by_b[k]) / len(by_b[k]) for _, c in cols} for k in keys}
    rng = random.Random(20261230)

    def summarize(vals):
        mu = sum(vals) / nb
        se = math.sqrt(sum((x - mu) ** 2 for x in vals) / (nb * (nb - 1))) if nb > 1 else 0.0
        bs = sorted(sum(vals[rng.randrange(nb)] for _ in range(nb)) / nb for _ in range(10000))
        p_le0 = sum(1 for x in bs if x <= 0.0) / len(bs)
        return mu, se, bs[250], bs[9750], p_le0

    print(f"{'Metric (mp108_g25 - shipped)':32s} {'Δ rows':>9s} {'95% CI (rows)':>22s} {'% of 1 lock':>12s} {'p(<=0)':>8s}")
    for label, c in cols:
        vals = [board_means[k][c] for k in keys]
        mu, se, lo, hi, p0 = summarize(vals)
        print(f"{label:32s} {mu:+9.4f} [{lo:+8.4f}, {hi:+8.4f}] {100*mu/0.535:+11.2f}% {p0:8.4f}")

    print("\n=== Direct Paired Decomposition (Same Disagreement Boards & Futures) ===")
    decomp = [
        ("Follower Mismatch: 12w(H=4) - 48w(H=4)", lambda m: m["d12_4"] - m["d48_4"]),
        ("Horizon Decay:     48w(H=4) - 48w(H=20)", lambda m: m["d48_4"] - m["d48_20"]),
        ("Total Collapse:    12w(H=4) - 48w(H=20)", lambda m: m["d12_4"] - m["d48_20"]),
        ("Exam-to-Truth:     48w(H=8) - 48w(H=20)", lambda m: m["d48_8"] - m["d48_20"]),
    ]
    for label, fn in decomp:
        vals = [fn(board_means[k]) for k in keys]
        mu, se, lo, hi, p0 = summarize(vals)
        print(f"{label:42s} {mu:+8.4f} rows [{lo:+8.4f}, {hi:+8.4f}]  p(<=0)={p0:.4f}")


if __name__ == "__main__":
    main()
