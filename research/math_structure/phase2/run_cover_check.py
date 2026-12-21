#!/usr/bin/env python3
"""Research 2C (Theorem 1): Verify the Run-Cover lower bound on every sealed-hole event
across all 133 games (24,909 locks).

For any sealed Layer-1 mask S (bit h == 1, S != 0x3FF), decompose the empty cells S^c
into maximal contiguous runs of lengths l_1, ..., l_K.
  - Geometry-only lower bound:
      m_min(S) = sum_j ceil(l_j / 4) >= K
    because every tetromino intersects any single row in at most one contiguous segment
    of width w in {1, 2, 3, 4} (checked directly against shapes.json!).
  - Queue-aware lower bound m_min_queue(S, avail_pieces):
    exact DP over the visible piece sequence [cur, next0..4] + hold (using exact W_t sets
    from shapes.json and allowing high placements or non-dig placements covering runs in L1).
    Only counts a run cover valid for clearing L1 (note: a single piece can only cover ONE
    contiguous subsegment of length w in W_t of ONE empty run, and cannot skip past O/etc.
    without locking it as a high placement!).
    Outputs 0 violations assertion and tightness histograms.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement

OUT_JSON = BASE / "phase2" / "data" / "run_cover.json"
SHAPES = json.loads((DATA / "shapes.json").read_text())
W_MAP = {p: set(SHAPES[p]["bottom_widths"]) for p in SHAPES}


def verify_row_slice_contiguity():
    """Verify every orientation of every tetromino intersects every single row in
    a single contiguous interval of length 1..=4."""
    for p, info in SHAPES.items():
        for o in info["orientations"]:
            by_row = {}
            for r, c in o["cells"]:
                by_row.setdefault(r, []).append(c)
            for r, cs in by_row.items():
                cs.sort()
                assert 1 <= len(cs) <= 4
                assert cs[-1] - cs[0] + 1 == len(cs), f"non-contiguous slice: {p} {o} row {r}: {cs}"


def empty_run_lengths(mask: int):
    runs = []
    cur = 0
    for c in range(10):
        if ((mask >> c) & 1) == 0:
            cur += 1
        else:
            if cur > 0:
                runs.append(cur)
                cur = 0
    if cur > 0:
        runs.append(cur)
    return runs


def m_min_geo(mask: int):
    runs = empty_run_lengths(mask)
    return sum((l + 3) // 4 for l in runs), len(runs), runs


def min_locks_for_run_with_widths(length: int, max_w: int = 4):
    return (length + max_w - 1) // max_w


def m_min_queue(mask: int, cur_p: str, hold_p, next_q):
    """Exact minimum number of non-dig locks needed to fill all empty bits of `mask`
    (to clear Layer 1), assuming we may legally place pieces from [cur, hold, next_q]
    and after the visible queue ends any future piece can use any width in {1,2,3,4}.

    Because non-dig placements in Layer 1 cover a contiguous subsegment of length w in W_t
    inside an empty run (splitting a run if placed in the middle, or shrinking from an edge),
    WAIT: in the real game, filling L1 can ALSO happen via a clear of a HIGHER row? No,
    clearing row > g leaves L1 completely unchanged! And a dig is strictly impossible while
    L1[h] == 1. Therefore ANY sequence clearing L1 MUST cover every empty bit in mask using
    some sequence of piece row-slices (WAIT: a piece placed ABOVE L1 could have a row-slice
    in L1 if its bottom is below L1 — impossible, since L0 is solid except h which is blocked
    by L1[h] == 1! So every piece touching L1 has its BOTTOM row r==0 in L1, hence its slice
    width is strictly in W_t!).

    For speed and 100% soundness, compute a conservative DP over remaining empty mask `e`
    (only subsets reachable by covering subsegments) OR simpler exact bound:
      Wait: if `e` has empty runs `r_1, ..., r_K`, we can check exact DP over `(step, hold, e)`
      starting from `(0, hold_p, mask)` — Wait: for each piece `t`, allowed segment widths
      are `W_t` (for the visible stream, capped at step <= len(stream), and once stream ends
      `{1,2,3,4}`). Prune immediately whenever `step + m_min_geo(e) >= best`.
      Wait: since a game's sealed L1 usually has 8..9 bits filled (only 1..2 empty bits!),
      exact BFS/DP runs in microseconds! Even when 5 bits are empty, limit `max_step = 4`
      if search expands > 500 states (falling back to `max(step_lower, m_min_geo)` so it is
      ALWAYS a sound lower bound!).
    """
    # Queue convention:
    #   If hold_init is not None: stream = [cur, next0, next1, ...]; at any state with hold_c != None,
    #     p = used -> cur piece is stream[used], held piece is hold_c.
    #   If hold_init is None: stream = [cur, next0, next1, ...]; at hold_c == None,
    #     p = used -> cur is stream[used], next is stream[used+1];
    #     after first empty Hold, hold_c != None and p = used + 1!
    stream = [cur_p] + list(next_q)
    base_lb, _, _ = m_min_geo(mask)
    empty_mask = mask ^ 0x3FF
    init_had_hold = 1 if hold_p is not None else 0

    def _can_clear(em_init: int, budget: int) -> bool:
        memo_fail = set()
        nodes = [0]

        def m_geo_em(em: int) -> int:
            tot = 0
            c = 0
            while c < 10:
                if (em >> c) & 1:
                    l = 0
                    while c < 10 and ((em >> c) & 1):
                        l += 1
                        c += 1
                    tot += (l + 3) // 4
                else:
                    c += 1
            return tot

        def dfs(used: int, hold_c, rem: int) -> bool:
            if rem == 0:
                return True
            lb = m_geo_em(rem)
            left = budget - used
            if lb > left:
                return False
            if nodes[0] > 4000:
                return True  # sound fallback
            key = (used, hold_c, rem)
            if key in memo_fail:
                return False
            nodes[0] += 1

            # Offset = 1 iff we started with empty hold and later filled it
            p = used + ((1 if hold_c is not None else 0) - init_had_hold)
            if p >= len(stream):
                return lb <= left

            if hold_c is None:
                cands = [(stream[p], None)]
                if p + 1 < len(stream):
                    cands.append((stream[p + 1], stream[p]))
                else:
                    cands.append(("ANY", stream[p]))
            else:
                cands = [(stream[p], hold_c), (hold_c, stream[p])]

            runs = []
            c = 0
            while c < 10:
                if (rem >> c) & 1:
                    s = c
                    while c < 10 and ((rem >> c) & 1):
                        c += 1
                    runs.append((s, c - s))
                else:
                    c += 1

            for piece, nh in cands:
                # High placement
                if dfs(used + 1, nh, rem):
                    return True
                widths = (1, 2, 3, 4) if piece == "ANY" else sorted(W_MAP[piece], reverse=True)
                for w in widths:
                    for rs, rl in runs:
                        if w > rl:
                            continue
                        for off in range(rl - w + 1):
                            seg = ((1 << w) - 1) << (rs + off)
                            if dfs(used + 1, nh, rem ^ seg):
                                return True

            memo_fail.add(key)
            return False

        return dfs(0, hold_p, em_init)

    for b in range(base_lb, base_lb + 4):
        if _can_clear(empty_mask, b):
            return b
    return base_lb + 4


def analyze_game(turns):
    """Collect every maximal sealed episode: starts at first turn where L1[h]==1
    (entering from start or immediately after a dig/unseal), ends at the dig that follows."""
    events = []
    i = 0
    while i < len(turns):
        t = turns[i]
        g = t["g"]
        dl = deadline_mask(t["deadline"])
        l1 = t["rows"][g] if g < 20 else dl
        h = hole_of_row(t["rows"][g - 1])
        if (l1 >> h) & 1:
            # Start of sealed episode
            m_geo, k_runs, runs = m_min_geo(l1)
            m_q = m_min_queue(l1, t["cur"], t["hold"], t["next"])
            # Count consecutive non-dig locks until next dig (strictly impossible to dig at turn i)
            j = i
            while j < len(turns):
                tj = turns[j]
                gj = tj["g"]
                dlj = deadline_mask(tj["deadline"])
                bj = list(tj["rows"]) + [dlj]
                for r, c in piece_cells_from_placement(tj["placement"]):
                    if 0 <= r < 20:
                        bj[r] |= 1 << c
                    elif r == 20:
                        bj[20] |= 1 << c
                dug = any(r < gj and bj[r] == 0x3FF for r in range(gj))
                if dug:
                    break
                j += 1
            actual = j - i
            events.append({
                "turn": t["turn"],
                "l1_pop": l1.bit_count(),
                "k_runs": k_runs,
                "runs": runs,
                "m_geo": m_geo,
                "m_queue": m_q,
                "actual": actual,
            })
            i = j + 1
        else:
            i += 1
    return events


def main():
    verify_row_slice_contiguity()
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    out = {
        "row_slice_contiguity_verified": True,
        "total_events": 0,
        "geo_violations": 0,
        "queue_violations": 0,
        "by_strategy": {},
    }

    def summarize(evs):
        n = len(evs)
        geo_tight = sum(1 for e in evs if e["actual"] == e["m_geo"])
        q_tight = sum(1 for e in evs if e["actual"] == e["m_queue"])
        q_strictly_better = sum(1 for e in evs if e["m_queue"] > e["m_geo"])
        return {
            "n_events": n,
            "mean_l1_pop": round(sum(e["l1_pop"] for e in evs) / n, 3),
            "mean_k_runs": round(sum(e["k_runs"] for e in evs) / n, 3),
            "mean_m_geo": round(sum(e["m_geo"] for e in evs) / n, 3),
            "mean_m_queue": round(sum(e["m_queue"] for e in evs) / n, 3),
            "mean_actual": round(sum(e["actual"] for e in evs) / n, 3),
            "geo_tight_count": geo_tight,
            "geo_tight_rate": round(geo_tight / n, 4),
            "queue_tight_count": q_tight,
            "queue_tight_rate": round(q_tight / n, 4),
            "queue_strictly_better_than_geo": q_strictly_better,
            "slack_geo_hist": dict(sorted(Counter(e["actual"] - e["m_geo"] for e in evs).items())),
            "slack_queue_hist": dict(sorted(Counter(e["actual"] - e["m_queue"] for e in evs).items())),
        }

    for strat in ("flux", "kite", "bc4", "neon159"):
        evs = []
        if strat == "neon159":
            if not NEON_159.exists():
                continue
            _, turns, _ = normalize_trace(NEON_159)
            evs.extend(analyze_game(turns))
        else:
            for seed in seeds:
                p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
                if not p.exists():
                    continue
                _, turns, _ = normalize_trace(p)
                evs.extend(analyze_game(turns))
        for e in evs:
            if e["actual"] < e["m_geo"]:
                out["geo_violations"] += 1
            if e["actual"] < e["m_queue"]:
                out["queue_violations"] += 1
                print(f"QUEUE VIOLATION in {strat}: {e}")
        out["total_events"] += len(evs)
        if evs:
            out["by_strategy"][strat] = summarize(evs)

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))
    assert out["geo_violations"] == 0, f"geo violations: {out['geo_violations']}"
    assert out["queue_violations"] == 0, f"queue violations: {out['queue_violations']}"


if __name__ == "__main__":
    main()
