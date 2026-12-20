#!/usr/bin/env python3
"""Verify Lemmas 1, 3, and 4 on every lock of every extracted trace:
  - Lemma 1 (Sealed-hole): at most 1 garbage row cleared per lock; O never digs;
    if Layer 1 bit h is occupied before lock, then lock cannot dig AND cannot clear
    garbage without clearing Layer 1? Wait: if (1, h) is occupied, digging (0, h)
    is strictly impossible (0 cells of the locked piece can reach (0, h) with
    unique upward neighbor at (1, h)).
  - Lemma 3 (Relative-layer invariance): clearing garbage rows and refilling garbage
    rows at the bottom preserve the exact relative junk layer masks rows[g:20];
    digging row g-1 leaves (1, h_prev) occupied by the digging piece, and since
    adjacent holes differ, (1, h_next) is NOT directly created by that dig cell.
  - Lemma 4 (Conservation identity & column parity invariant):
      For each column c: sum_locks cells_c = D_c + C + J_c + lost_c
      Total: 4N = 100 + 10C + J + lost
      Parity: sum_locks delta_p = sum_d s(h_d) + (J_even - J_odd) + (lost_even - lost_odd)
"""
import json
from pathlib import Path
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace

BASE = Path(__file__).resolve().parent
SHAPES = json.loads((DATA / "shapes.json").read_text())


def deadline_mask(dl):
    m = 0
    for c, v in enumerate(dl):
        if v != " ":
            m |= 1 << c
    return m


def piece_cells_from_placement(placement):
    """Return absolute (row, col) cells for placement [piece, row, col, rot]
    matching blockfish's lower-left normalized bounding box convention."""
    p, r0, c0, rot = placement
    entry = None
    for o in SHAPES[p]["orientations"]:
        if o["rot"] == rot:
            entry = o
            break
    if entry is None:
        # Symmetric orientation (e.g. I rot 2 -> 0, S/Z rot 2/3 -> 0/1, O any -> 0)
        # Map via guideline.json directly
        spec = json.loads((BASE.parents[1] / "support" / "guideline.json").read_text())["minos"][p]
        w = spec["width"]
        raw = []
        for x, y in spec["coords"]:
            for _ in range(rot % 4):
                x, y = w - y - 1, x
            raw.append((x, y))
        mr = min(r for r, _ in raw)
        mc = min(c for _, c in raw)
        cells = [(r0 + r - mr, c0 + c - mc) for r, c in raw]
    else:
        cells = [(r0 + r, c0 + c) for r, c in entry["cells"]]
    return cells


def check_game(turns, summary, label):
    violations = {
        "lemma1_multi_dig": 0,
        "lemma1_o_dig": 0,
        "lemma1_sealed_dig": 0,
        "lemma1_dig_not_hanging": 0,
        "lemma3_junk_shift": 0,
        "lemma3_adj_same_hole": 0,
        "lemma4_col_conservation": 0,
        "lemma4_total_identity": 0,
        "lemma4_parity": 0,
    }

    col_placed = [0] * 10
    col_digs = [0] * 10
    col_lost = [0] * 10
    junk_clears = 0
    parity_placed_sum = 0
    parity_dig_sum = 0
    max_z_above_top = 0
    dig_steps = 0
    nodig_steps = 0
    l1_clear_steps = 0
    o_locks = 0
    non_o_nodig = 0

    for idx, t in enumerate(turns):
        g = t["g"]
        rows = t["rows"]
        dl_before = deadline_mask(t["deadline"])
        h = hole_of_row(rows[g - 1])
        l1_before = rows[g] if g < 20 else dl_before

        # Board before lock as 21 rows (0..19 visible, 20 deadline)
        board = list(rows) + [dl_before]
        cells = piece_cells_from_placement(t["placement"])
        piece = t["piece"]
        if piece == "O":
            o_locks += 1

        # Verify no overlap with existing board
        for r, c in cells:
            assert 0 <= c < 10
            if 0 <= r < 21:
                assert ((board[r] >> c) & 1) == 0, f"{label} t={idx}: overlap at ({r},{c})"

        # Record placement in per-column count and parity
        for r, c in cells:
            col_placed[c] += 1
            parity_placed_sum += 1 if c % 2 == 0 else -1
            if r >= 21:
                col_lost[c] += 1
                max_z_above_top = max(max_z_above_top, r - 19)
            elif r == 20 and ((dl_before >> c) & 1) != 0:
                col_lost[c] += 1

        # Apply piece to 21-row board (no-overwrite on row 20)
        for r, c in cells:
            if 0 <= r < 20:
                board[r] |= 1 << c
            elif r == 20:
                board[20] |= 1 << c

        # Sift full rows
        full_rows = [r for r in range(21) if board[r] == 0x3FF]
        dug = sum(1 for r in full_rows if r < g)
        jclr = sum(1 for r in full_rows if r >= g)
        if g in full_rows:
            l1_clear_steps += 1
        junk_clears += jclr

        if dug > 1:
            violations["lemma1_multi_dig"] += 1
        if dug == 1:
            dig_steps += 1
            col_digs[h] += 1
            parity_dig_sum += 1 if h % 2 == 0 else -1
            if piece == "O":
                violations["lemma1_o_dig"] += 1
            if (l1_before >> h) & 1:
                violations["lemma1_sealed_dig"] += 1
            # Verify hanging-cell characterization: exactly one cell at r == g-1, at c == h,
            # and its unique orthogonal neighbor in the piece is (g, h).
            below = [(r, c) for r, c in cells if r < g]
            cset = set(cells)
            nbrs = [n for n in [(g - 1, h - 1), (g - 1, h + 1), (g - 2, h), (g, h)] if n in cset]
            if below != [(g - 1, h)] or nbrs != [(g, h)]:
                violations["lemma1_dig_not_hanging"] += 1
        else:
            nodig_steps += 1
            if piece != "O":
                non_o_nodig += 1

        # Verify relative-layer invariance on next turn (if present)
        if idx + 1 < len(turns):
            nxt = turns[idx + 1]
            # Check exact match of dug against remaining delta
            assert nxt["remaining"] == t["remaining"] - dug, (
                f"{label} t={idx}: dug={dug} vs rem {t['remaining']}->{nxt['remaining']}"
            )
            # Surviving board after sifting
            surv = [board[r] for r in range(21) if r not in full_rows]
            while len(surv) < 21:
                surv.append(0)
            g_after_clear = g - dug
            dl_after_sim = surv[20]
            new_rows = nxt["spawned"] - t["spawned"]
            assert nxt["g"] == g_after_clear + new_rows
            # Check relative junk layers (rows g..20 before refill == rows nxt["g"]..20 after refill,
            # accounting for any rows pushed into deadline/lost!)
            expected_junk = surv[g_after_clear:]
            # After inserting new_rows at bottom, row i moves to i + new_rows.
            # Visible rows 0..19 keep expected_junk[0 .. 20 - nxt["g"]];
            # deadline row 20 gets expected_junk[20 - nxt["g"]] if new_rows > 0 else dl_after_sim.
            vis_len = 20 - nxt["g"]
            for k in range(vis_len):
                if nxt["rows"][nxt["g"] + k] != expected_junk[k]:
                    violations["lemma3_junk_shift"] += 1
                    break
            # Account for any cells pushed above row 20 by garbage refill!
            if new_rows > 0:
                # Cells shifted from row 20..20+new_rows-1 to >= 21 are lost
                for r_idx in range(vis_len + 1, len(expected_junk)):
                    m = expected_junk[r_idx]
                    if m:
                        for c in range(10):
                            if (m >> c) & 1:
                                col_lost[c] += 1
            # Check observed deadline matches simulation
            if new_rows > 0 and vis_len < len(expected_junk):
                exp_dl = expected_junk[vis_len]
                # Any pre-existing deadline cells overwritten? In stacker.rs:
                # if cheese.count > prev_count && lines.len() > 20 { self.deadline = lines[20] }
                obs_dl = deadline_mask(nxt["deadline"])
                assert obs_dl == exp_dl, f"{label} t={idx}: deadline mismatch after refill"
            else:
                obs_dl = deadline_mask(nxt["deadline"])
                assert obs_dl == dl_after_sim, f"{label} t={idx}: deadline mismatch"
            # Check adjacent holes differ on dig
            if dug == 1 and nxt["g"] >= 1:
                h_next = hole_of_row(nxt["rows"][nxt["g"] - 1])
                if h_next == h:
                    violations["lemma3_adj_same_hole"] += 1
        else:
            # Final lock: must finish with 100 cleared
            assert t["remaining"] - dug == 0, f"{label}: last lock did not finish"
            surv = [board[r] for r in range(21) if r not in full_rows]
            # Final junk count J_c
            col_junk = [0] * 10
            for m in surv:
                for c in range(10):
                    if (m >> c) & 1:
                        col_junk[c] += 1

    N = len(turns)
    assert N == summary["pieces"]
    assert dig_steps == 100

    # Lemma 4: per-column conservation
    for c in range(10):
        lhs = col_placed[c]
        rhs = col_digs[c] + junk_clears + col_junk[c] + col_lost[c]
        if lhs != rhs:
            violations["lemma4_col_conservation"] += 1

    J_total = sum(col_junk)
    lost_total = sum(col_lost)
    if 4 * N != 100 + 10 * junk_clears + J_total + lost_total:
        violations["lemma4_total_identity"] += 1

    J_par = sum((1 if c % 2 == 0 else -1) * col_junk[c] for c in range(10))
    lost_par = sum((1 if c % 2 == 0 else -1) * col_lost[c] for c in range(10))
    if parity_placed_sum != parity_dig_sum + J_par + lost_par:
        violations["lemma4_parity"] += 1

    return {
        "N": N,
        "digs": dig_steps,
        "nodigs": nodig_steps,
        "o_locks": o_locks,
        "non_o_nodig": non_o_nodig,
        "C": junk_clears,
        "J": J_total,
        "lost": lost_total,
        "l1_clears": l1_clear_steps,
        "parity_placed": parity_placed_sum,
        "parity_digs": parity_dig_sum,
        "parity_J": J_par,
        "parity_lost": lost_par,
        "violations": violations,
    }


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    totals = {}
    game_stats = []
    total_locks = 0
    total_lost = 0
    games_with_lost = 0
    games_checked = 0

    for strat in ("flux", "kite", "bc4"):
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, summary = normalize_trace(p)
            res = check_game(turns, summary, f"{strat}/{seed}")
            games_checked += 1
            total_locks += res["N"]
            total_lost += res["lost"]
            if res["lost"] > 0:
                games_with_lost += 1
            for k, v in res["violations"].items():
                totals[k] = totals.get(k, 0) + v
            game_stats.append({"strategy": strat, "seed": seed, **{k: v for k, v in res.items() if k != "violations"}})

    # Also check Neon 159-piece game
    neon_res = None
    if NEON_159.exists():
        _, turns, summary = normalize_trace(NEON_159)
        neon_res = check_game(turns, summary, "neon159")
        games_checked += 1
        total_locks += neon_res["N"]
        total_lost += neon_res["lost"]
        if neon_res["lost"] > 0:
            games_with_lost += 1
        for k, v in neon_res["violations"].items():
            totals[k] = totals.get(k, 0) + v

    out = {
        "games_checked": games_checked,
        "total_locks_checked": total_locks,
        "total_cells_lost": total_lost,
        "games_with_lost_cells": games_with_lost,
        "violation_totals": totals,
        "neon_159": neon_res,
        "summary_by_strategy": {},
    }
    for strat in ("flux", "kite", "bc4"):
        rows = [g for g in game_stats if g["strategy"] == strat]
        if rows:
            n = len(rows)
            out["summary_by_strategy"][strat] = {
                "games": n,
                "mean_N": round(sum(r["N"] for r in rows) / n, 3),
                "mean_C": round(sum(r["C"] for r in rows) / n, 3),
                "mean_J": round(sum(r["J"] for r in rows) / n, 3),
                "mean_o_locks": round(sum(r["o_locks"] for r in rows) / n, 3),
                "mean_non_o_nodig": round(sum(r["non_o_nodig"] for r in rows) / n, 3),
                "mean_l1_clears": round(sum(r["l1_clears"] for r in rows) / n, 3),
                "mean_lost": round(sum(r["lost"] for r in rows) / n, 3),
            }

    (DATA / "lemma_checks.json").write_text(json.dumps(out, indent=2) + "\n")
    print(f"Checked {games_checked} games, {total_locks} locks, lost_cells={total_lost} ({games_with_lost} games)")
    print("Violations:", totals)
    assert all(v == 0 for v in totals.values()), f"LEMMA VIOLATIONS DETECTED: {totals}"
    print("By strategy:", json.dumps(out["summary_by_strategy"], indent=2))
    if neon_res:
        print("Neon 159:", {k: v for k, v in neon_res.items() if k != "violations"})


if __name__ == "__main__":
    main()
