#!/usr/bin/env python3
"""Classify every non-dig lock across all traces:
  - (O)      piece locked is O
  - (S)      sealed: L1 bit at current hole h is occupied (forced non-dig)
  - (T)      covered above: L1[h] is empty, but some layer >= 2 in column h is occupied (tuck/spin needed)
  - (V)      open sky: column h is completely empty from L1 to deadline
      - (V-fit)   at least one available piece (cur + hold, or cur + next[0] if hold empty)
                  has a dig-residual orientation that fits geometrically in empty cells (no path check)
      - (V-nofit) none of the available pieces' dig orientations fit geometrically

Also logs per-game C, J, mean L1 popcount before dig, and time-series (by 20-line bucket) of C, J, and categories.
"""
import csv
import json
from pathlib import Path
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement

SHAPES = json.loads((DATA / "shapes.json").read_text())


def dig_fits_geometrically(piece, board21, g, h):
    """Return True if any orientation in piece's dig residual catalog fits with no overlap
    inside [0..9] columns and [0..20] rows (no path/spawn reachability check)."""
    if piece == "O":
        return False
    for entry in SHAPES[piece]["dig_entries"]:
        ok = True
        for dr, dc in entry["cells_rel"]:
            r = (g - 1) + dr
            c = h + dc
            if c < 0 or c >= 10 or r < 0:
                ok = False
                break
            if r < 21 and ((board21[r] >> c) & 1) != 0:
                ok = False
                break
        if ok:
            return True
    return False


def analyze_game(turns, summary, strat, seed):
    counts = {"O": 0, "S": 0, "T": 0, "V_fit": 0, "V_nofit": 0, "DIG": 0}
    # 5 buckets of remaining garbage: [100..81], [80..61], [60..41], [40..21], [20..1]
    buckets = [{"O": 0, "S": 0, "T": 0, "V_fit": 0, "V_nofit": 0, "DIG": 0, "junk_sum": 0, "n": 0, "l1_dig_sum": 0} for _ in range(5)]
    l1_before_dig = []
    l1_before_sealed = []
    # Also track how many turns after a non-dig lock a dig happens, and L1 popcount distribution
    # Also check: on V_fit non-dig locks, was the piece actually a non-O piece that could dig?
    v_fit_cur_could_dig = 0
    v_fit_hold_could_dig = 0
    # Track exact garbage-clear vs junk-clear counts
    total_C = 0

    for idx, t in enumerate(turns):
        g = t["g"]
        rows = t["rows"]
        dl = deadline_mask(t["deadline"])
        board = list(rows) + [dl]
        h = hole_of_row(rows[g - 1])
        l1 = board[g]
        l1_pop = l1.bit_count()

        # Check if this lock digs
        cells = piece_cells_from_placement(t["placement"])
        tmp = list(board)
        for r, c in cells:
            if 0 <= r < 20:
                tmp[r] |= 1 << c
            elif r == 20:
                tmp[20] |= 1 << c
        full_rows = [r for r in range(21) if tmp[r] == 0x3FF]
        dug = any(r < g for r in full_rows)
        total_C += sum(1 for r in full_rows if r >= g)

        # Junk count before lock
        junk_now = sum(board[r].bit_count() for r in range(g, 21))
        rem = t["remaining"]
        b_idx = min(4, (100 - rem) // 20)
        b = buckets[b_idx]
        b["junk_sum"] += junk_now
        b["n"] += 1

        if dug:
            counts["DIG"] += 1
            b["DIG"] += 1
            l1_before_dig.append(l1_pop)
            b["l1_dig_sum"] += l1_pop
            continue

        piece = t["piece"]
        if piece == "O":
            cat = "O"
        elif (l1 >> h) & 1:
            cat = "S"
            l1_before_sealed.append(l1_pop)
        elif any((board[r] >> h) & 1 for r in range(g + 1, 21)):
            cat = "T"
        else:
            # Open sky column h
            avail = [t["cur"]] + ([t["hold"]] if t["hold"] is not None else [t["next"][0]])
            fits = [dig_fits_geometrically(ap, board, g, h) for ap in avail]
            if any(fits):
                cat = "V_fit"
                if fits[0]:
                    v_fit_cur_could_dig += 1
                if len(fits) > 1 and fits[1]:
                    v_fit_hold_could_dig += 1
            else:
                cat = "V_nofit"
        counts[cat] += 1
        b[cat] += 1

    # Final J after last lock
    t_last = turns[-1]
    dl = deadline_mask(t_last["deadline"])
    board = list(t_last["rows"]) + [dl]
    for r, c in piece_cells_from_placement(t_last["placement"]):
        if 0 <= r < 20:
            board[r] |= 1 << c
        elif r == 20:
            board[20] |= 1 << c
    surv = [board[r] for r in range(21) if board[r] != 0x3FF]
    final_J = sum(m.bit_count() for m in surv)

    N = len(turns)
    assert sum(counts.values()) == N
    assert counts["DIG"] == 100
    non_o_prep = counts["S"] + counts["T"] + counts["V_fit"] + counts["V_nofit"]

    row = {
        "strategy": strat,
        "seed": seed,
        "N": N,
        "O": counts["O"],
        "non_o_prep": non_o_prep,
        "S": counts["S"],
        "T": counts["T"],
        "V_fit": counts["V_fit"],
        "V_nofit": counts["V_nofit"],
        "C": total_C,
        "J": final_J,
        "mean_l1_before_dig": round(sum(l1_before_dig) / len(l1_before_dig), 3),
        "mean_l1_before_sealed": round(sum(l1_before_sealed) / len(l1_before_sealed), 3) if l1_before_sealed else 0.0,
        "v_fit_cur_fits": v_fit_cur_could_dig,
        "v_fit_alt_fits": v_fit_hold_could_dig,
    }
    return row, buckets, l1_before_dig


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    rows = []
    agg_buckets = {
        s: [{"O": 0, "S": 0, "T": 0, "V_fit": 0, "V_nofit": 0, "DIG": 0, "junk_sum": 0, "n": 0, "l1_dig_sum": 0} for _ in range(5)]
        for s in ("flux", "kite", "bc4", "neon159")
    }
    l1_hist = {s: [0] * 10 for s in ("flux", "kite", "bc4", "neon159")}

    for strat in ("flux", "kite", "bc4"):
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, summary = normalize_trace(p)
            row, buckets, l1_dig = analyze_game(turns, summary, strat, seed)
            rows.append(row)
            for i in range(5):
                for k in agg_buckets[strat][i]:
                    agg_buckets[strat][i][k] += buckets[i][k]
            for v in l1_dig:
                l1_hist[strat][v] += 1

    if NEON_159.exists():
        meta, turns, summary = normalize_trace(NEON_159)
        row, buckets, l1_dig = analyze_game(turns, summary, "neon159", str(meta["seed"]))
        rows.append(row)
        for i in range(5):
            for k in agg_buckets["neon159"][i]:
                agg_buckets["neon159"][i][k] += buckets[i][k]
        for v in l1_dig:
            l1_hist["neon159"][v] += 1

    csv_path = DATA / "taxonomy.csv"
    fields = list(rows[0].keys())
    with csv_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    summary_out = {}
    for strat in ("flux", "kite", "bc4", "neon159"):
        sub = [r for r in rows if r["strategy"] == strat]
        if not sub:
            continue
        n = len(sub)
        mean = lambda k: round(sum(r[k] for r in sub) / n, 3)
        tot_prep = sum(r["non_o_prep"] for r in sub)
        summary_out[strat] = {
            "games": n,
            "mean_N": mean("N"),
            "mean_O": mean("O"),
            "mean_non_o_prep": mean("non_o_prep"),
            "mean_S": mean("S"),
            "mean_T": mean("T"),
            "mean_V_fit": mean("V_fit"),
            "mean_V_nofit": mean("V_nofit"),
            "share_of_prep": {
                k: round(sum(r[k] for r in sub) / tot_prep, 4) if tot_prep else 0.0
                for k in ("S", "T", "V_fit", "V_nofit")
            },
            "mean_C": mean("C"),
            "mean_J": mean("J"),
            "mean_l1_before_dig": mean("mean_l1_before_dig"),
            "mean_l1_before_sealed": mean("mean_l1_before_sealed"),
            "l1_before_dig_hist": l1_hist[strat],
            "buckets_by_dug_20": [
                {
                    "range": f"{i*20}..{i*20+19}",
                    "mean_junk": round(b["junk_sum"] / b["n"], 2) if b["n"] else 0.0,
                    "mean_l1_dig": round(b["l1_dig_sum"] / b["DIG"], 2) if b["DIG"] else 0.0,
                    "O": b["O"], "S": b["S"], "T": b["T"], "V_fit": b["V_fit"], "V_nofit": b["V_nofit"], "DIG": b["DIG"],
                }
                for i, b in enumerate(agg_buckets[strat])
            ],
        }

    (DATA / "taxonomy_summary.json").write_text(json.dumps(summary_out, indent=2) + "\n")
    print(json.dumps(summary_out, indent=2))


if __name__ == "__main__":
    main()
