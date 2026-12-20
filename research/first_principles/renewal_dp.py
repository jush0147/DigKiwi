#!/usr/bin/env python3
"""
Exact Renewal-Reward Optimal Stopping DP for 100L Cheese Race sub-160 hunting.
Calibrates the incremental dig process from the 5,000-game blind wide_v2 dataset
and solves the exact Bellman equation for maximizing sub-160 hits per unit time.
"""
import csv, gzip, io, math, statistics, subprocess

def load_wide_v2_5000():
    raw = subprocess.check_output(
        ["git", "show", "origin/research/convert-v2-paired-eval-5000:research/convert_paired_eval/results/games_15000.csv.gz"]
    )
    rows = []
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
        reader = csv.DictReader(io.TextIOWrapper(gz))
        for r in reader:
            if r["strategy"] == "wide_v2":
                rows.append({
                    "seed": int(r["seed"]),
                    "pieces": int(r["pieces"]),
                    "d100": int(r["digs_at_100"]),
                    "d140": int(r["digs_at_140"]),
                    "d161": int(r["digs_at_161"]),
                })
    return rows

def solve_block_renewal_dp(T_blocks, target_digs, probs_block, dt_block, t_setup):
    P = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
    P[T_blocks][target_digs] = 1.0
    for t in range(T_blocks - 1, -1, -1):
        P[t][target_digs] = 1.0
        for d in range(target_digs):
            s = 0.0
            for k, pk in enumerate(probs_block):
                if pk > 0:
                    s += pk * P[t + 1][min(target_digs, d + k)]
            P[t][d] = s
    p0 = P[0][0]

    E_no_stop = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
    for t in range(T_blocks - 1, -1, -1):
        for d in range(target_digs):
            s = dt_block
            for k, pk in enumerate(probs_block):
                if pk > 0:
                    s += pk * E_no_stop[t + 1][min(target_digs, d + k)]
            E_no_stop[t][d] = s
    t_full = t_setup + E_no_stop[0][0]

    E_gate = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
    for t in range(T_blocks - 1, -1, -1):
        for d in range(target_digs):
            if P[t][d] == 0.0:
                E_gate[t][d] = 0.0
            else:
                s = dt_block
                for k, pk in enumerate(probs_block):
                    if pk > 0:
                        s += pk * E_gate[t + 1][min(target_digs, d + k)]
                E_gate[t][d] = s
    t_gate = t_setup + E_gate[0][0]

    lam = p0 / t_gate
    boundary = [0] * T_blocks
    for _ in range(50):
        V = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
        V[T_blocks][target_digs] = 1.0
        cont = [[False] * target_digs for _ in range(T_blocks)]
        for t in range(T_blocks - 1, -1, -1):
            V[t][target_digs] = 1.0
            for d in range(target_digs):
                ev = -lam * dt_block
                for k, pk in enumerate(probs_block):
                    if pk > 0:
                        ev += pk * V[t + 1][min(target_digs, d + k)]
                if ev > 0.0:
                    V[t][d] = ev
                    cont[t][d] = True
                else:
                    V[t][d] = 0.0
        P_pol = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
        E_pol = [[0.0] * (target_digs + 1) for _ in range(T_blocks + 1)]
        P_pol[T_blocks][target_digs] = 1.0
        for t in range(T_blocks - 1, -1, -1):
            P_pol[t][target_digs] = 1.0
            for d in range(target_digs):
                if cont[t][d]:
                    sp = 0.0
                    se = dt_block
                    for k, pk in enumerate(probs_block):
                        if pk > 0:
                            nd = min(target_digs, d + k)
                            sp += pk * P_pol[t + 1][nd]
                            se += pk * E_pol[t + 1][nd]
                    P_pol[t][d] = sp
                    E_pol[t][d] = se
        new_lam = P_pol[0][0] / (t_setup + E_pol[0][0])
        if abs(new_lam - lam) <= 1e-15 * max(1.0, lam):
            for t in range(T_blocks):
                ok = [d for d in range(target_digs) if cont[t][d]]
                boundary[t] = ok[0] if ok else target_digs
            return {
                "p_uncond": p0,
                "p_opt": P_pol[0][0],
                "retention": P_pol[0][0] / p0 if p0 > 0 else 0.0,
                "t_full": t_full,
                "t_gate": t_gate,
                "t_opt": t_setup + E_pol[0][0],
                "gain_vs_full": new_lam / (p0 / t_full) if p0 > 0 else 0.0,
                "gain_vs_gate": new_lam / (p0 / t_gate) if p0 > 0 else 0.0,
                "boundary": boundary,
            }
        lam = new_lam
    raise RuntimeError("Dinkelbach did not converge")

def main():
    rows = load_wide_v2_5000()
    d100 = [r["d100"] for r in rows]
    d140 = [r["d140"] for r in rows]
    d161 = [r["d161"] for r in rows]
    pieces = [r["pieces"] for r in rows]

    print(f"Loaded {len(rows)} blind wide_v2 games:")
    print(f"  pieces: mean={statistics.mean(pieces):.3f}, sd={statistics.stdev(pieces):.3f}")
    for name, arr, L in [("d100", d100, 100), ("d140", d140, 140), ("d161", d161, 161)]:
        m = statistics.mean(arr)
        v = statistics.variance(arr)
        print(f"  {name}:   mean={m:.3f} (rate={m/L:.5f}), var={v:.3f} (var/piece={v/L:.5f})")

    mu = statistics.mean(d161) / 161.0
    var1 = statistics.variance(d161) / 161.0
    B = 6
    mB = B * mu
    vB = B * var1
    a = mB - 3.0
    b = vB + a * a
    p4 = (b + a) / 2.0
    p2 = (b - a) / 2.0
    p3 = 1.0 - b
    probs = [0.0, 0.0, p2, p3, p4]
    print(f"\nExact 6-piece block calibration (mean={mB:.4f}, var={vB:.4f}):")
    print(f"  P(2 digs)={p2:.4f}, P(3 digs)={p3:.4f}, P(4 digs)={p4:.4f}")

    dt_piece = 1.0 / 3.70
    for name, T_blocks, tgt in [
        ("Proxy: d162 >= 94 (~top 0.3%)", 27, 94),
        ("Sub-162 (100 digs in 162p)", 27, 100),
        ("Sub-156 (100 digs in 156p)", 26, 100),
    ]:
        print(f"\n=== {name} (3.70 PPS, dt={dt_piece*B:.2f}s/block) ===")
        for t_setup in [2.0, 5.0, 10.0]:
            res = solve_block_renewal_dp(T_blocks, tgt, probs, dt_piece * B, t_setup)
            print(
                f"  T_setup={t_setup:4.1f}s | p_uncond={res['p_uncond']:.3e} | retention={res['retention']*100:5.1f}% | "
                f"E[T]: full={res['t_full']:5.1f}s -> gate={res['t_gate']:5.1f}s -> opt={res['t_opt']:5.1f}s | "
                f"RATE GAIN: {res['gain_vs_full']:.2f}x vs full, {res['gain_vs_gate']:.2f}x vs Gate"
            )
            if t_setup == 5.0 and tgt == 100 and T_blocks == 27:
                b_str = ", ".join(f"p{t*B}:{res['boundary'][t]}" for t in range(3, T_blocks, 3))
                print(f"    Optimal restart boundary (min digs to continue): {b_str}")

    print("\n=== Empirical check on 5,000 blind wide_v2 games ===")
    for tgt_name, fn in [
        ("pieces <= 175", lambda r: r["pieces"] <= 175),
        ("pieces <= 170", lambda r: r["pieces"] <= 170),
        ("d161 >= 94", lambda r: r["d161"] >= 94),
    ]:
        sub = [r for r in rows if fn(r)]
        s100 = sorted(r["d100"] for r in sub)
        s140 = sorted(r["d140"] for r in sub)
        print(f"  {tgt_name:15s} (n={len(sub):3d}): min(d100)={s100[0]}, med(d100)={s100[len(s100)//2]}, min(d140)={s140[0]}")

if __name__ == "__main__":
    main()
