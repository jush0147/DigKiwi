#!/usr/bin/env python3
"""Parse all raw blind outputs in research/real_eval_absorb/results/ and compute exact delta, k_real, R, and 95% CIs."""
import glob
import math
import re
from collections import defaultdict

AUDIT = {
    "flux": {"r2": 0.5480, "sd_e": 0.4893, "within_sd": 0.3789, "rho": 0.4004, "cap": "0 B"},
    "neon_short": {"r2": 0.6840, "sd_e": 0.4180, "within_sd": 0.3607, "rho": 0.2551, "cap": "10 consts (47 lines)"},
    "neon_open16": {"r2": 0.8747, "sd_e": 0.2267, "within_sd": 0.1939, "rho": 0.2688, "cap": "16 KB (QAT MLP+tables)"},
    "small_bin": {"r2": 0.9284, "sd_e": 0.1697, "within_sd": 0.1510, "rho": 0.2086, "cap": "7.2 MB (tables only)"},
}


def parse_all():
    rows = []
    header_re = re.compile(r"^>>>\s+(\S+)\s+(.*)$")
    val_re = re.compile(
        r"width (\d+) chance (\d+) rows/lock ([0-9.]+) se ([0-9.]+) pieces/100 ([0-9.]+) se ([0-9.]+) resets (\d+) secs (\d+)"
    )
    for path in sorted(glob.glob("research/real_eval_absorb/results/*.txt")):
        cur = None
        with open(path) as f:
            for line in f:
                line = line.strip()
                m = header_re.match(line)
                if m:
                    cur = m.group(1)
                    continue
                m = val_re.search(line)
                if m and cur is not None:
                    rows.append(
                        {
                            "name": cur,
                            "w": int(m.group(1)),
                            "c": int(m.group(2)),
                            "rpl": float(m.group(3)),
                            "rpl_se": float(m.group(4)),
                            "p100": float(m.group(5)),
                            "p100_se": float(m.group(6)),
                            "resets": int(m.group(7)),
                            "secs": int(m.group(8)),
                        }
                    )
    return rows


def combine(entries):
    # Pool equal-weight batches via rows/lock mean and propagated SE, then convert to pieces/100
    n = len(entries)
    rpl = sum(e["rpl"] for e in entries) / n
    rpl_se = math.sqrt(sum(e["rpl_se"] ** 2 for e in entries)) / n
    p100 = 100.0 / rpl
    p100_se = 100.0 * rpl_se / (rpl * rpl)
    resets = sum(e["resets"] for e in entries)
    return p100, p100_se, resets


def ratio_ci(a, sa, b, sb):
    r = a / b
    se = abs(r) * math.sqrt((sa / a) ** 2 + (sb / b) ** 2)
    return r, se, r - 1.96 * se, r + 1.96 * se


def main():
    rows = parse_all()
    by_key = defaultdict(list)
    for r in rows:
        by_key[(r["name"], r["w"], r["c"])].append(r)

    configs = [(16, 0), (64, 0), (256, 0), (256, 48)]
    ref = {}
    print("=== 1. REFERENCE NET (small.bin+dense.bin, 9 MB, GAME_SEED=20261226) ===")
    for w, c in configs:
        p, se, rst = combine(by_key[("ref_net", w, c)])
        ref[(w, c)] = (p, se)
        print(f"  ref_net {w:3d}:{c:<2d} -> {p:.2f} ± {se:.2f} (resets={rst})")

    print("\n=== 2. REAL EVALUATORS VS 9 MB REF NET ===")
    rs_all = []
    for name in ["flux", "neon_short", "neon_open16", "small_bin"]:
        au = AUDIT[name]
        print(f"\n  Evaluator: {name} ({au['cap']} | R^2={au['r2']:.4f} | sd_e={au['sd_e']:.4f} | rho={au['rho']:+.4f})")
        deltas = {}
        for w, c in configs:
            p, se, rst = combine(by_key[(name, w, c)])
            rp, rse = ref[(w, c)]
            d = p - rp
            dse = math.sqrt(se**2 + rse**2)
            k_marg = d / (au["sd_e"] ** 2)
            k_within = d / (au["within_sd"] ** 2)
            deltas[(w, c)] = (d, dse)
            print(
                f"    {w:3d}:{c:<2d} p100={p:6.2f}±{se:.2f}  delta={d:+5.2f}±{dse:.2f}  "
                f"k_marg={k_marg:5.1f}  k_within={k_within:5.1f}  resets={rst}"
            )
        r_tot, r_se, lo, hi = ratio_ci(deltas[(256, 48)][0], deltas[(256, 48)][1], deltas[(16, 0)][0], deltas[(16, 0)][1])
        r_beam, rb_se, _, _ = ratio_ci(deltas[(256, 0)][0], deltas[(256, 0)][1], deltas[(16, 0)][0], deltas[(16, 0)][1])
        r_ch, rc_se, _, _ = ratio_ci(deltas[(256, 48)][0], deltas[(256, 48)][1], deltas[(256, 0)][0], deltas[(256, 0)][1])
        rs_all.append(r_tot)
        print(f"    --> R_total = delta(256:48)/delta(16:0) = {r_tot:.3f} ± {r_se:.3f}  95% CI [{lo:.3f}, {hi:.3f}]")
        print(f"    --> Beam-only delta(256:0)/delta(16:0)  = {r_beam:.3f} ± {rb_se:.3f} | Chance-only delta(256:48)/delta(256:0) = {r_ch:.3f} ± {rc_se:.3f}")
    print(f"\n=== 3. SUMMARY: Mean R_total across all 4 real evaluators = {sum(rs_all)/len(rs_all):.3f} (vs #150 indep 0.211) ===")


if __name__ == "__main__":
    main()
