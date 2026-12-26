#!/usr/bin/env python3
"""Parse all results in research/verify_178/results/ and compute exact % dig rate, Q ratios, and 95% CIs."""
import glob
import math
import re

DIG_RATE = {16: 0.5071, 64: 0.5199}


def parse_all():
    rows = []
    pat = re.compile(
        r"walker=(\S+) player=(\d+):(\d+) N=(\d+) mistake=([+-]?[0-9.]+) se=([0-9.]+) "
        r"disagree=([0-9.]+) cond_mistake=([+-]?[0-9.]+) cells=([0-9.]+) gaps=([0-9.]+) max_h=([0-9.]+) secs=(\d+)"
    )
    for path in sorted(glob.glob("research/verify_178/results/*.txt")):
        with open(path) as f:
            for line in f:
                m = pat.search(line)
                if m:
                    pw = int(m.group(2))
                    mistake = float(m.group(5))
                    se = float(m.group(6))
                    rate = DIG_RATE[pw]
                    rows.append(
                        {
                            "walker": m.group(1),
                            "pw": pw,
                            "N": int(m.group(4)),
                            "m": mistake,
                            "se": se,
                            "pct": 100.0 * mistake / rate,
                            "pct_se": 100.0 * se / rate,
                            "dis": float(m.group(7)),
                            "cond": float(m.group(8)),
                            "cells": float(m.group(9)),
                            "gaps": float(m.group(10)),
                            "max_h": float(m.group(11)),
                        }
                    )
    return rows


def ratio_ci(a, sa, b, sb):
    q = a / b
    se = abs(q) * math.sqrt((sa / a) ** 2 + (sb / b) ** 2)
    return q, se, q - 1.96 * se, q + 1.96 * se


def main():
    rows = parse_all()
    by_key = {(r["pw"], r["walker"]): r for r in rows}
    print("=== INDEPENDENT MISTAKE AUDIT RESULTS (32 paired futures x 16-lock rollout, ref=replan_128_32) ===")
    for r in rows:
        print(
            f"  player={r['pw']:2d}:0  walker={r['walker']:8s}  N={r['N']:4d}  "
            f"mistake={r['m']:+.5f}±{r['se']:.5f} ({r['pct']:.2f}%±{r['pct_se']:.2f}%)  "
            f"dis={r['dis']:.3f}  cond={r['cond']:+.4f}  cells={r['cells']:.2f}  gaps={r['gaps']:.3f}"
        )

    print("\n=== RATIOS Q = mistake(good_walker) / mistake(own_walker) ===")
    for pw, own_w, good_w, label in [
        (16, "16:0:0", "256:48:0", "w16: good_256_48 / own_16"),
        (16, "16:0:0", "256:48:1", "w16: good_replan / own_16 (PRIMARY)"),
        (64, "64:0:0", "256:48:1", "w64: good_replan / own_64"),
    ]:
        a = by_key[(pw, good_w)]
        b = by_key[(pw, own_w)]
        q, qse, lo, hi = ratio_ci(a["m"], a["se"], b["m"], b["se"])
        diff = a["pct"] - b["pct"]
        dse = math.sqrt(a["pct_se"] ** 2 + b["pct_se"] ** 2)
        z = diff / dse
        print(f"  {label:38s}: Q={q:.3f}±{qse:.3f} 95% CI [{lo:.3f}, {hi:.3f}] | diff={diff:+.2f}±{dse:.2f} pp (z={z:+.2f})")


if __name__ == "__main__":
    main()
