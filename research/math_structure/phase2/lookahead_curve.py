#!/usr/bin/env python3
"""Research 2B: k-step lookahead decay curve R(k) with built-in hidden-hole negative control,
plus structural audit of the historical Neon 159-piece game against the 64-seed panel and
JstrisRounded theoretical expectations.
"""
import csv
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement

OUT_CURVE = BASE / "phase2" / "data" / "lookahead_curve.json"
OUT_NEON = BASE / "phase2" / "data" / "neon159_audit.json"

KERNEL = json.loads((DATA / "kernel_stats.json").read_text())["jstris_rounded"]
PI_F = [float(Fraction(x)) for x in KERNEL["pi_exact"]]
Q_F = [Fraction(x) for x in KERNEL["q_exact"]]


def build_K_powers(max_k=8):
    K1 = [
        [0.0 if j == i else float(Q_F[j] / (1 - Q_F[i])) for j in range(10)]
        for i in range(10)
    ]
    powers = {1: K1}
    cur = K1
    for k in range(2, max_k + 1):
        nxt = [[0.0] * 10 for _ in range(10)]
        for i in range(10):
            for m in range(10):
                w = cur[i][m]
                if w == 0.0:
                    continue
                row_m = K1[m]
                for j in range(10):
                    nxt[i][j] += w * row_m[j]
        powers[k] = nxt
        cur = nxt
    return powers


def extract_dig_events(turns, holes_str):
    """Return list of dicts for each dig d in 0..99: {d, g_before, h, S_prime}."""
    events = []
    d = 0
    for idx, t in enumerate(turns):
        g = t["g"]
        rows = t["rows"]
        dl = deadline_mask(t["deadline"])
        board = list(rows) + [dl]
        h = hole_of_row(rows[g - 1])
        cells = piece_cells_from_placement(t["placement"])
        tmp = list(board)
        for r, c in cells:
            if 0 <= r < 20:
                tmp[r] |= 1 << c
            elif r == 20:
                tmp[20] |= 1 << c
        dug = any(r < g and tmp[r] == 0x3FF for r in range(g))
        if dug:
            if idx + 1 < len(turns):
                nxt = turns[idx + 1]
                gn = nxt["g"]
                dln = deadline_mask(nxt["deadline"])
                Sp = nxt["rows"][gn] if gn < 20 else dln
                assert h == int(holes_str[d]), f"hole mismatch at d={d}"
                events.append({"d": d, "g_before": g, "h": h, "S_prime": Sp})
            d += 1
    return events


def agg_stat(pairs):
    n = len(pairs)
    if n == 0:
        return {"n": 0}
    pred = sum(p for p, _ in pairs)
    obs = sum(o for _, o in pairs)
    var = sum(p * (1.0 - p) for p, _ in pairs)
    z = (obs - pred) / math.sqrt(var) if var > 0 else 0.0
    return {
        "n": n,
        "pred_rate": round(pred / n, 5),
        "obs_rate": round(obs / n, 5),
        "R": round(obs / pred, 4) if pred > 0 else None,
        "z": round(z, 2),
        "pred_total": round(pred, 2),
        "obs_total": obs,
    }


def hole_stats(holes_str):
    hs = [int(c) for c in holes_str]
    n = len(hs)
    aba = sum(1 for i in range(n - 2) if hs[i] == hs[i + 2])
    adj1 = sum(1 for i in range(n - 1) if abs(hs[i + 1] - hs[i]) == 1)
    edge = sum(1 for h in hs if h in (0, 9))
    mean_d = sum(abs(hs[i + 1] - hs[i]) for i in range(n - 1)) / (n - 1)
    parity_flips = sum(1 for i in range(n - 1) if (hs[i + 1] - hs[i]) % 2 != 0)
    # Count exact adjacent repeats (should always be 0)
    adj0 = sum(1 for i in range(n - 1) if hs[i + 1] == hs[i])
    assert adj0 == 0
    return {
        "aba": aba,
        "adj1": adj1,
        "edge": edge,
        "mean_abs_delta": mean_d,
        "parity_flips": parity_flips,
    }


def main():
    max_k = 8
    Kp = build_K_powers(max_k)
    streams = json.loads((DATA / "streams.json").read_text())
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]

    # Collect per-strategy events
    curve_out = {"max_k": max_k, "by_strategy": {}}
    neon_dig_events = None
    for strat in ("flux", "kite", "bc4", "neon159"):
        buckets = {k: {"visible": [], "hidden": [], "all": []} for k in range(1, max_k + 1)}
        games = 0
        if strat == "neon159":
            if not NEON_159.exists():
                continue
            _, turns, _ = normalize_trace(NEON_159)
            evs = extract_dig_events(turns, streams["neon_159"]["holes"])
            neon_dig_events = evs
            hs = [int(c) for c in streams["neon_159"]["holes"]]
            game_list = [(evs, hs)]
            games = 1
        else:
            game_list = []
            for seed in seeds:
                p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
                if not p.exists():
                    continue
                _, turns, _ = normalize_trace(p)
                hs_str = streams["games"][seed]["holes"]
                evs = extract_dig_events(turns, hs_str)
                game_list.append((evs, [int(c) for c in hs_str]))
                games += 1

        for evs, hs in game_list:
            for e in evs:
                d, g, h, Sp = e["d"], e["g_before"], e["h"], e["S_prime"]
                for k in range(1, max_k + 1):
                    if d + k >= 100:
                        continue
                    row = Kp[k][h]
                    pk = sum(row[c] for c in range(10) if (Sp >> c) & 1)
                    ok = int(((Sp >> hs[d + k]) & 1) != 0)
                    buckets[k]["all"].append((pk, ok))
                    if g >= k + 1:
                        buckets[k]["visible"].append((pk, ok))
                    else:
                        buckets[k]["hidden"].append((pk, ok))

        curve_out["by_strategy"][strat] = {
            "games": games,
            "by_k": {
                str(k): {
                    "visible": agg_stat(buckets[k]["visible"]),
                    "hidden": agg_stat(buckets[k]["hidden"]),
                    "all": agg_stat(buckets[k]["all"]),
                }
                for k in range(1, max_k + 1)
            },
        }

    # Hard check on hidden-hole negative control (for flux and kite where n is large)
    hidden_flags = []
    for strat in ("flux", "kite", "bc4"):
        if strat not in curve_out["by_strategy"]:
            continue
        for k in range(1, max_k + 1):
            hid = curve_out["by_strategy"][strat]["by_k"][str(k)]["hidden"]
            if hid["n"] >= 30 and abs(hid["z"]) > 3.5:
                hidden_flags.append((strat, k, hid))

    curve_out["hidden_negative_control_flags"] = hidden_flags
    OUT_CURVE.parent.mkdir(parents=True, exist_ok=True)
    OUT_CURVE.write_text(json.dumps(curve_out, indent=2) + "\n")

    # Theoretical expectations for 100-hole JstrisRounded stream
    # E[ABA] = 98 * sum_i pi[i] * K^2[i][i]
    p_aba = sum(PI_F[i] * Kp[2][i][i] for i in range(10))
    theo = {
        "E_aba_per_100": round(98 * p_aba, 3),
        "p_aba": round(p_aba, 5),
        "E_adj1_per_100": round(99 * float(Fraction(KERNEL["p_abs_delta_eq_1_exact"])), 3),
        "E_edge_per_100": round(100 * float(Fraction(KERNEL["edge_prob_exact"])), 3),
        "E_mean_abs_delta": round(KERNEL["mean_abs_delta"], 4),
        "E_parity_flips_per_100": round(99 * float(Fraction(KERNEL["p_parity_flip_exact"])), 3),
    }

    # Compare neon159 vs 64-seed panel
    panel_hs = [hole_stats(streams["games"][s]["holes"]) for s in seeds]
    neon_hs = hole_stats(streams["neon_159"]["holes"])

    w1_rows = list(csv.DictReader((DATA / "w1_bounds.csv").open()))
    w1_64 = [r for r in w1_rows if not r["seed"].startswith("neon159_")]
    w1_neon = [r for r in w1_rows if r["seed"].startswith("neon159_")][0]

    def dist_stats(vals):
        n = len(vals)
        mu = sum(vals) / n
        sd = math.sqrt(sum((v - mu) ** 2 for v in vals) / (n - 1)) if n > 1 else 0.0
        sv = sorted(vals)
        return {
            "mean": round(mu, 3),
            "sd": round(sd, 3),
            "min": sv[0],
            "p10": sv[int(0.1 * (n - 1))],
            "median": sv[n // 2],
            "p90": sv[int(0.9 * (n - 1))],
            "max": sv[-1],
        }

    # Percentile rank of neon159 inside 64-seed panel
    def pct_rank(val, vals):
        return round(sum(1 for x in vals if x <= val) / len(vals), 4)

    neon_audit = {
        "neon_seed": streams["neon_159"]["seed"],
        "neon_source": streams["neon_159"]["source"],
        "neon_note": "neon159 uses uniform first-bag source (not Jstris S/Z reject), historical single game",
        "theoretical_jstris_rounded": theo,
        "hole_stream_comparison": {
            k: {
                "neon159": round(neon_hs[k], 4),
                "panel64": dist_stats([h[k] for h in panel_hs]),
                "neon_pct_in_panel64": pct_rank(neon_hs[k], [h[k] for h in panel_hs]),
            }
            for k in ("aba", "adj1", "edge", "mean_abs_delta", "parity_flips")
        },
        "bounds_comparison": {
            "LB0": {
                "neon159": int(w1_neon["LB0"]),
                "panel64": dist_stats([int(r["LB0"]) for r in w1_64]),
            },
            "forced_O": {
                "neon159": int(w1_neon["LB0"]) - 100,
                "panel64": dist_stats([int(r["LB0"]) - 100 for r in w1_64]),
            },
            "LB1": {
                "neon159": int(w1_neon["LB1"]),
                "panel64": dist_stats([int(r["LB1"]) for r in w1_64]),
            },
            "gap_LB1_minus_LB0": {
                "neon159": int(w1_neon["gap"]),
                "panel64": dist_stats([int(r["gap"]) for r in w1_64]),
            },
        },
        "neon159_R_1_to_3": {
            str(k): curve_out["by_strategy"]["neon159"]["by_k"][str(k)]
            for k in (1, 2, 3)
        },
    }
    OUT_NEON.write_text(json.dumps(neon_audit, indent=2) + "\n")

    print("=== Lookahead Decay R(k) ===")
    for strat in ("flux", "kite", "bc4", "neon159"):
        if strat not in curve_out["by_strategy"]:
            continue
        print(f"--- {strat} (g={curve_out['by_strategy'][strat]['games']}) ---")
        for k in range(1, max_k + 1):
            d = curve_out["by_strategy"][strat]["by_k"][str(k)]
            v, h = d["visible"], d["hidden"]
            vs = f"R={v['R']} (z={v['z']}, n={v['n']})" if v["n"] else "n=0"
            hs_ = f"R={h['R']} (z={h['z']}, n={h['n']})" if h["n"] else "n=0"
            print(f"  k={k}: VIS {vs:32s} | HID {hs_}")
    print("Hidden negative-control flags:", hidden_flags)
    print("\n=== Neon 159 Audit ===")
    print(json.dumps(neon_audit["hole_stream_comparison"], indent=2))
    print(json.dumps(neon_audit["bounds_comparison"], indent=2))


if __name__ == "__main__":
    main()
