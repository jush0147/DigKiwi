#!/usr/bin/env python3
"""
Rigorous statistical analysis of the 256-seed fresh paired blind evaluation
(wide_v2 vs pace_v2) + out-of-sample empirical validation of Renewal-Optimal Early Restart.
"""
import csv, math, random, statistics
from renewal_dp import solve_block_renewal_dp

CKPTS = [18, 36, 54, 72, 90, 108, 126, 144]

def load_csv(path):
    rows = []
    with open(path) as f:
        for r in csv.DictReader(f):
            rows.append({
                "seed": int(r["seed"]),
                "pieces": int(r["pieces"]),
                "d159": int(r["digs_159"]),
                "d161": int(r["digs_161"]),
                "ckpts": [int(r[f"d{c}"]) for c in CKPTS],
                "cpu_s": float(r["cpu_ms"]) / 1000.0,
                "fb": int(r["fallbacks"]),
                "to": int(r["topout"]),
            })
    return rows

def mcnemar_exact(b_only, a_only):
    n = b_only + a_only
    if n == 0:
        return 1.0
    k = min(b_only, a_only)
    p = sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n) * 2.0
    return min(1.0, p)

def bootstrap_ci(diffs, n_boot=10000, seed=42):
    rng = random.Random(seed)
    n = len(diffs)
    means = []
    for _ in range(n_boot):
        s = sum(diffs[rng.randrange(n)] for _ in range(n))
        means.append(s / n)
    means.sort()
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]

def eval_stopping_empirical(rows, boundary_by_ckpt, target_fn, dt_piece, t_setup, max_pieces=159):
    """
    Evaluate an early-stopping rule on actual out-of-sample game trajectories.
    boundary_by_ckpt: dict {18: d_min, 36: d_min, ...}
    """
    hits = 0
    total_hits_uncond = sum(1 for r in rows if target_fn(r))
    total_time = 0.0
    stop_pieces = []
    for r in rows:
        stopped_at = None
        for idx, cp in enumerate(CKPTS):
            if cp >= max_pieces:
                break
            if r["pieces"] <= cp:
                stopped_at = r["pieces"]
                break
            if cp in boundary_by_ckpt and r["ckpts"][idx] < boundary_by_ckpt[cp]:
                stopped_at = cp
                break
        if stopped_at is None:
            # Continued past all checkpoints
            dur_p = min(r["pieces"], max_pieces)
            total_time += t_setup + dur_p * dt_piece
            stop_pieces.append(dur_p)
            if target_fn(r):
                hits += 1
        else:
            total_time += t_setup + stopped_at * dt_piece
            stop_pieces.append(stopped_at)
            if r["pieces"] <= stopped_at and target_fn(r):
                hits += 1
    avg_time = total_time / len(rows)
    hits_per_hr = (hits / total_time) * 3600.0
    retention = (hits / total_hits_uncond) if total_hits_uncond > 0 else 1.0
    return {
        "hits": hits,
        "total_uncond": total_hits_uncond,
        "retention": retention,
        "avg_pieces": statistics.mean(stop_pieces),
        "avg_time_s": avg_time,
        "hits_per_hr": hits_per_hr,
    }

def main():
    wide = load_csv("research/first_principles/blind/wide_v2_blind256.csv")
    pace = load_csv("research/first_principles/blind/pace_v2_blindA.csv") + \
           load_csv("research/first_principles/blind/pace_v2_blindB.csv")
    assert len(wide) == 256 and len(pace) == 256
    assert [r["seed"] for r in wide] == [r["seed"] for r in pace], "Seed mismatch!"

    print("=== 1. Unconditional Paired Blind Evaluation (n=256 fresh OS-random seeds) ===")
    for name, data in [("wide_v2", wide), ("pace_v2", pace)]:
        ps = sorted(r["pieces"] for r in data)
        m = statistics.mean(ps)
        sd = statistics.stdev(ps)
        d159 = statistics.mean(r["d159"] for r in data)
        cpu = statistics.mean(r["cpu_s"] for r in data)
        le175 = sum(1 for x in ps if x <= 175)
        le170 = sum(1 for x in ps if x <= 170)
        g90 = sum(1 for r in data if r["d159"] >= 90)
        g92 = sum(1 for r in data if r["d159"] >= 92)
        print(
            f"  {name:8s}: mean={m:.3f} ± {sd:.3f} | P05={ps[12]} P50={ps[128]} P95={ps[243]} best={ps[0]} max={ps[-1]} | "
            f"<=175:{le175} <=170:{le170} d159={d159:.2f} (>=90:{g90}, >=92:{g92}) | cpu={cpu:.2f}s/g"
        )

    diffs_p = [b["pieces"] - a["pieces"] for a, b in zip(wide, pace)]
    diffs_d = [b["d159"] - a["d159"] for a, b in zip(wide, pace)]
    md_p = statistics.mean(diffs_p)
    se_p = statistics.stdev(diffs_p) / math.sqrt(len(diffs_p))
    t_p = md_p / se_p
    ci_p = bootstrap_ci(diffs_p)
    wins = sum(1 for x in diffs_p if x < 0)
    ties = sum(1 for x in diffs_p if x == 0)
    losses = sum(1 for x in diffs_p if x > 0)
    print(f"\n  Paired (pace_v2 - wide_v2) pieces: {md_p:+.3f}, 95% Boot CI [{ci_p[0]:+.3f}, {ci_p[1]:+.3f}], t={t_p:+.2f} | W/T/L={wins}/{ties}/{losses}")

    md_d = statistics.mean(diffs_d)
    ci_d = bootstrap_ci(diffs_d)
    print(f"  Paired (pace_v2 - wide_v2) d159:   {md_d:+.3f}, 95% Boot CI [{ci_d[0]:+.3f}, {ci_d[1]:+.3f}]")

    for label, fn in [("pieces <= 175", lambda r: r["pieces"] <= 175), ("d159 >= 90", lambda r: r["d159"] >= 90)]:
        b_only = sum(1 for a, b in zip(wide, pace) if fn(b) and not fn(a))
        a_only = sum(1 for a, b in zip(wide, pace) if fn(a) and not fn(b))
        both = sum(1 for a, b in zip(wide, pace) if fn(a) and fn(b))
        p_mc = mcnemar_exact(b_only, a_only)
        print(f"  McNemar {label:14s}: pace_only={b_only}, wide_only={a_only}, both={both}, exact p={p_mc:.4f}")

    # 2. Out-of-sample Renewal-Optimal Early Restart validation on blind_256 (wide_v2)!
    # Use the EXACT historical 5,000-game calibrated 6-piece block probabilities (NO fitting to blind_256!)
    probs_hist = [0.0, 0.0, 0.0394, 0.7086, 0.2520]
    dt_piece = 1.0 / 3.70
    print("\n=== 2. Out-of-Sample Renewal-Optimal Early Restart Validation (blind_256, wide_v2, 3.70 PPS) ===")

    # (a) Proxy target: d159 >= 90 (top ~5-7% tail — observable on n=256!)
    # Solve DP for 27 blocks (162p), target=91 digs (~equivalent to d159 >= 90)
    for t_setup in [2.0, 5.0, 10.0]:
        dp_proxy = solve_block_renewal_dp(27, 91, probs_hist, dt_piece * 6, t_setup)
        b_opt = {cp: dp_proxy["boundary"][cp // 6] for cp in CKPTS}
        # Mathematical Gate for d159 >= 90: stop iff d + (159 - cp) < 90 => d < cp - 69
        b_gate = {cp: max(0, cp - 69) for cp in CKPTS}
        res_full = eval_stopping_empirical(wide, {}, lambda r: r["d159"] >= 90, dt_piece, t_setup, 159)
        res_gate = eval_stopping_empirical(wide, b_gate, lambda r: r["d159"] >= 90, dt_piece, t_setup, 159)
        res_opt = eval_stopping_empirical(wide, b_opt, lambda r: r["d159"] >= 90, dt_piece, t_setup, 159)
        print(f"  [Proxy d159>=90, T_setup={t_setup:4.1f}s]")
        print(f"    Full Play:   hits={res_full['hits']:2d}/{res_full['total_uncond']} (100.0%) | avg_p={res_full['avg_pieces']:5.1f} | avg_T={res_full['avg_time_s']:5.1f}s | {res_full['hits_per_hr']:.2f} hits/hr")
        print(f"    Math Gate:   hits={res_gate['hits']:2d}/{res_gate['total_uncond']} ({res_gate['retention']*100:5.1f}%) | avg_p={res_gate['avg_pieces']:5.1f} | avg_T={res_gate['avg_time_s']:5.1f}s | {res_gate['hits_per_hr']:.2f} hits/hr ({res_gate['hits_per_hr']/res_full['hits_per_hr']:.2f}x)")
        print(f"    Renewal Opt: hits={res_opt['hits']:2d}/{res_opt['total_uncond']} ({res_opt['retention']*100:5.1f}%) | avg_p={res_opt['avg_pieces']:5.1f} | avg_T={res_opt['avg_time_s']:5.1f}s | {res_opt['hits_per_hr']:.2f} hits/hr ({res_opt['hits_per_hr']/res_full['hits_per_hr']:.2f}x vs full, {res_opt['hits_per_hr']/res_gate['hits_per_hr']:.2f}x vs Gate)")

    # (b) Sub-159 / Sub-162 boundary time compression check on blind_256!
    print("\n  [Sub-162 Target Boundary Out-of-Sample Time Compression on blind_256]")
    for t_setup in [2.0, 5.0, 10.0]:
        dp_162 = solve_block_renewal_dp(27, 100, probs_hist, dt_piece * 6, t_setup)
        b_162 = {cp: dp_162["boundary"][cp // 6] for cp in CKPTS}
        b_gate_159 = {cp: max(0, cp - 59) for cp in CKPTS}
        r_gate = eval_stopping_empirical(wide, b_gate_159, lambda r: r["pieces"] <= 159, dt_piece, t_setup, 159)
        r_opt = eval_stopping_empirical(wide, b_162, lambda r: r["pieces"] <= 159, dt_piece, t_setup, 159)
        print(
            f"    T_setup={t_setup:4.1f}s | Gate: avg_p={r_gate['avg_pieces']:5.1f}, avg_T={r_gate['avg_time_s']:5.1f}s | "
            f"Renewal Opt: avg_p={r_opt['avg_pieces']:5.1f}, avg_T={r_opt['avg_time_s']:5.1f}s "
            f"(throughput {r_gate['avg_time_s']/r_opt['avg_time_s']:.2f}x vs Gate, DP theoretical retention {dp_162['retention']*100:.1f}%)"
        )

if __name__ == "__main__":
    main()
