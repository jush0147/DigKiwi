#!/usr/bin/env python3
"""Analyze empty-junk renewal moments (J == 0 after lock and clears) across all traces.
Verifies the congruence invariant:
    J(t) === 4*N(t) - D(t) - lost(t) (mod 10)
and specifically at renewal moments (J == 0):
    4*N(t) - D(t) - lost(t) === 0 (mod 10)
Also enumerates all feasible zero-lost renewal segments (n, d, C) with n <= 20,
4n - d = 10C, 0 <= d <= n.
"""
import json
from collections import Counter
from extract import DATA, NEON_159, SEEDS_FILE, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement


def feasible_segments(max_n=20):
    segs = []
    for n in range(1, max_n + 1):
        for d in range(0, n + 1):
            diff = 4 * n - d
            if diff % 10 == 0:
                c = diff // 10
                segs.append({"n": n, "d": d, "C": c, "prep": n - d, "d_over_n": round(d / n, 4)})
    return segs


def analyze_game(turns, label):
    violations = 0
    lost_total = 0
    dig_total = 0
    junk_clears_total = 0
    renewals = [0]  # lock index t where J(t) == 0 (start of game t=0 has J=0)
    renewal_meta = [{"t": 0, "d": 0, "C": 0, "lost": 0}]

    for idx, t in enumerate(turns):
        g = t["g"]
        dl_before = deadline_mask(t["deadline"])
        board = list(t["rows"]) + [dl_before]
        cells = piece_cells_from_placement(t["placement"])
        for r, c in cells:
            if r >= 21:
                lost_total += 1
            elif r == 20 and ((dl_before >> c) & 1) != 0:
                lost_total += 1
            if 0 <= r < 20:
                board[r] |= 1 << c
            elif r == 20:
                board[20] |= 1 << c
        full_rows = [r for r in range(21) if board[r] == 0x3FF]
        dug = sum(1 for r in full_rows if r < g)
        jclr = sum(1 for r in full_rows if r >= g)
        dig_total += dug
        junk_clears_total += jclr
        g_after_clear = g - dug
        surv = [board[r] for r in range(21) if r not in full_rows]
        while len(surv) < 21:
            surv.append(0)
        junk_after = surv[g_after_clear:]
        J_after = sum(m.bit_count() for m in junk_after)

        # Account for cells pushed above row 20 by refill (visible on next turn)
        if idx + 1 < len(turns):
            nxt = turns[idx + 1]
            new_rows = nxt["spawned"] - t["spawned"]
            if new_rows > 0:
                vis_len = 20 - nxt["g"]
                lost_refill = sum(m.bit_count() for m in junk_after[vis_len + 1:])
                lost_total += lost_refill
                J_after -= lost_refill

        n_now = idx + 1
        if (J_after % 10) != ((4 * n_now - dig_total - lost_total) % 10):
            violations += 1

        if J_after == 0:
            renewals.append(n_now)
            renewal_meta.append({"t": n_now, "d": dig_total, "C": junk_clears_total, "lost": lost_total})

    N = len(turns)
    # Build segments between consecutive renewals
    segments = []
    for a, b in zip(renewal_meta, renewal_meta[1:]):
        dn = b["t"] - a["t"]
        dd = b["d"] - a["d"]
        dC = b["C"] - a["C"]
        dlost = b["lost"] - a["lost"]
        assert 4 * dn - dd - dlost == 10 * dC, f"{label}: segment mismatch"
        segments.append({"n": dn, "d": dd, "C": dC, "lost": dlost, "d_over_n": round(dd / dn, 4)})
    # Also compute longest gap without renewal (including trailing open segment to N)
    open_gaps = [b - a for a, b in zip(renewals, renewals[1:])]
    if renewals[-1] < N:
        open_gaps.append(N - renewals[-1])
    # Number of interior/non-zero renewal moments (excluding t=0)
    return {
        "N": N,
        "violations": violations,
        "num_renewals": len(renewals) - 1,  # t > 0
        "ended_at_zero": (renewals[-1] == N),
        "segments": segments,
        "longest_non_renewal_gap": max(open_gaps) if open_gaps else N,
        "trailing_gap": N - renewals[-1],
    }


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    feasible = feasible_segments(20)
    out = {
        "feasible_segments_n_le_20": feasible,
        "impossible_n_le_20": [n for n in range(1, 21) if not any(s["n"] == n for s in feasible)],
        "total_congruence_violations": 0,
        "by_strategy": {},
    }

    def summarize(games):
        n_g = len(games)
        all_segs = [s for g in games for s in g["segments"]]
        seg_len_hist = dict(sorted(Counter(s["n"] for s in all_segs).items()))
        zero_prep_segs = [s for s in all_segs if s["d"] == s["n"]]
        d_over_n_vals = [s["d_over_n"] for s in all_segs]
        return {
            "games": n_g,
            "mean_renewals_per_game": round(sum(g["num_renewals"] for g in games) / n_g, 3),
            "games_with_any_renewal": sum(1 for g in games if g["num_renewals"] > 0),
            "games_ended_J_eq_0": sum(1 for g in games if g["ended_at_zero"]),
            "total_closed_segments": len(all_segs),
            "zero_prep_segments": len(zero_prep_segs),
            "min_segment_len": min((s["n"] for s in all_segs), default=None),
            "max_segment_len": max((s["n"] for s in all_segs), default=None),
            "mean_segment_len": round(sum(s["n"] for s in all_segs) / len(all_segs), 3) if all_segs else None,
            "mean_segment_d_over_n": round(sum(d_over_n_vals) / len(d_over_n_vals), 4) if d_over_n_vals else None,
            "max_non_renewal_gap": max(g["longest_non_renewal_gap"] for g in games),
            "mean_longest_non_renewal_gap": round(sum(g["longest_non_renewal_gap"] for g in games) / n_g, 3),
            "segment_length_hist": seg_len_hist,
            "top_short_segments": sorted(all_segs, key=lambda s: (s["n"], -s["d"]))[:10],
        }

    for strat in ("flux", "kite", "bc4"):
        games = []
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, _ = normalize_trace(p)
            g = analyze_game(turns, f"{strat}/{seed}")
            out["total_congruence_violations"] += g["violations"]
            games.append(g)
        if games:
            out["by_strategy"][strat] = summarize(games)

    if NEON_159.exists():
        _, turns, _ = normalize_trace(NEON_159)
        g = analyze_game(turns, "neon159")
        out["total_congruence_violations"] += g["violations"]
        out["by_strategy"]["neon159"] = summarize([g])

    (DATA / "renewal.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"Congruence violations: {out['total_congruence_violations']}")
    assert out["total_congruence_violations"] == 0
    print(f"Feasible (n,d,C) for n<=20: {len(feasible)}; impossible n: {out['impossible_n_le_20']}")
    for strat, s in out["by_strategy"].items():
        print(f"=== {strat} (games={s['games']}) ===")
        print({k: v for k, v in s.items() if k not in ("segment_length_hist", "top_short_segments")})
        if s["segment_length_hist"]:
            print("  seg_len_hist:", dict(list(s["segment_length_hist"].items())[:15]))


if __name__ == "__main__":
    main()
