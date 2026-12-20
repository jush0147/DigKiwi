#!/usr/bin/env python3
"""Seal-probability model & visible-hole lookahead usage across all traces.
After each dig (except the 100th dig), let h be the just-dug hole, S' be the post-dig
Layer-1 occupancy mask (observed on the next turn at rows[g_next]), and h_next be the
new top garbage hole. Under the blind hypothesis (no lookahead to h_next), the probability
that h_next is immediately sealed by S' is:
    p = sum_{c in S'} K(h, c)
where K is the JstrisRounded reject-duplicate transition kernel.
Compares E[sealed] = sum p against:
  1) actual immediate seals: (S' >> h_next) & 1 == 1
  2) S-class (sealed) non-dig locks occurring before the next dig
Also breaks down predicted vs actual immediate seal rate by |S'| in 0..9.
"""
import json
import math
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement

KERNEL = json.loads((DATA / "kernel_stats.json").read_text())["jstris_rounded"]
Q_FLOAT = [eval(x) for x in KERNEL["q_exact"]]  # exact rational strings like "1/18", "1/9"


def K_prob(h, c):
    if c == h:
        return 0.0
    return Q_FLOAT[c] / (1.0 - Q_FLOAT[h])


def analyze_game(turns, strat):
    events = []
    # Track S-class locks strictly between consecutive digs
    waiting_dig = False
    pending_event = None
    s_locks_since_dig = 0

    for idx, t in enumerate(turns):
        g = t["g"]
        rows = t["rows"]
        dl = deadline_mask(t["deadline"])
        board = list(rows) + [dl]
        h = hole_of_row(rows[g - 1])
        l1 = board[g]

        cells = piece_cells_from_placement(t["placement"])
        tmp = list(board)
        for r, c in cells:
            if 0 <= r < 20:
                tmp[r] |= 1 << c
            elif r == 20:
                tmp[20] |= 1 << c
        full_rows = [r for r in range(21) if tmp[r] == 0x3FF]
        dug = any(r < g for r in full_rows)

        if waiting_dig:
            if dug:
                pending_event["s_locks_before_next_dig"] = s_locks_since_dig
                events.append(pending_event)
                waiting_dig = False
                pending_event = None
                s_locks_since_dig = 0
            else:
                if t["piece"] != "O" and ((l1 >> h) & 1) != 0:
                    s_locks_since_dig += 1

        if dug and idx + 1 < len(turns):
            nxt = turns[idx + 1]
            g_next = nxt["g"]
            dl_next = deadline_mask(nxt["deadline"])
            S_prime = nxt["rows"][g_next] if g_next < 20 else dl_next
            h_next = hole_of_row(nxt["rows"][g_next - 1])
            p_blind = sum(K_prob(h, c) for c in range(10) if (S_prime >> c) & 1)
            sealed_now = int(((S_prime >> h_next) & 1) != 0)
            # Also track whether the bot knew h_next BEFORE this dig (visible lookahead: g >= 2!)
            knew_next = (g >= 2)
            waiting_dig = True
            s_locks_since_dig = 0
            pending_event = {
                "l1_pop": S_prime.bit_count(),
                "p_blind": p_blind,
                "sealed_now": sealed_now,
                "knew_next": knew_next,
                "g_before": g,
                "s_locks_before_next_dig": 0,
            }

    if pending_event is not None:
        pending_event["s_locks_before_next_dig"] = s_locks_since_dig
        events.append(pending_event)
    return events


def summarize(events):
    n = len(events)
    pred_sum = sum(e["p_blind"] for e in events)
    obs_sum = sum(e["sealed_now"] for e in events)
    var_sum = sum(e["p_blind"] * (1.0 - e["p_blind"]) for e in events)
    z_score = (obs_sum - pred_sum) / math.sqrt(var_sum) if var_sum > 0 else 0.0
    s_lock_sum = sum(e["s_locks_before_next_dig"] for e in events)

    # Split by whether next hole was visible before the dig (g >= 2 vs g == 1)
    vis = [e for e in events if e["knew_next"]]
    hid = [e for e in events if not e["knew_next"]]

    def sub_stat(evs):
        if not evs:
            return {"n": 0}
        ps = sum(e["p_blind"] for e in evs)
        os_ = sum(e["sealed_now"] for e in evs)
        vs = sum(e["p_blind"] * (1.0 - e["p_blind"]) for e in evs)
        return {
            "n": len(evs),
            "pred_rate": round(ps / len(evs), 5),
            "obs_rate": round(os_ / len(evs), 5),
            "ratio_obs_over_pred": round(os_ / ps, 4) if ps > 0 else None,
            "z_score": round((os_ - ps) / math.sqrt(vs), 2) if vs > 0 else 0.0,
        }

    by_pop = {}
    for k in range(10):
        evs = [e for e in events if e["l1_pop"] == k]
        by_pop[str(k)] = sub_stat(evs)

    return {
        "n_events": n,
        "pred_total": round(pred_sum, 2),
        "obs_immediate_seals": obs_sum,
        "pred_rate": round(pred_sum / n, 5) if n else 0.0,
        "obs_rate": round(obs_sum / n, 5) if n else 0.0,
        "ratio_obs_over_pred": round(obs_sum / pred_sum, 4) if pred_sum > 0 else None,
        "z_score": round(z_score, 2),
        "total_S_locks_after_dig": s_lock_sum,
        "S_locks_per_event": round(s_lock_sum / n, 4) if n else 0.0,
        "visible_next_hole_g_ge_2": sub_stat(vis),
        "hidden_next_hole_g_eq_1": sub_stat(hid),
        "by_l1_pop": by_pop,
    }


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    out = {}
    for strat in ("flux", "kite", "bc4"):
        evs = []
        games = 0
        for seed in seeds:
            p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
            if not p.exists():
                continue
            _, turns, _ = normalize_trace(p)
            evs.extend(analyze_game(turns, strat))
            games += 1
        if games:
            s = summarize(evs)
            s["games"] = games
            out[strat] = s

    if NEON_159.exists():
        _, turns, _ = normalize_trace(NEON_159)
        s = summarize(analyze_game(turns, "neon159"))
        s["games"] = 1
        out["neon159"] = s

    (DATA / "seal_model.json").write_text(json.dumps(out, indent=2) + "\n")
    for strat, s in out.items():
        print(
            f"{strat:7s} (g={s['games']:2d}, ev={s['n_events']:4d}): "
            f"pred={s['pred_rate']:.4f} ({s['pred_total']:.1f})  "
            f"obs={s['obs_rate']:.4f} ({s['obs_immediate_seals']})  "
            f"ratio={s['ratio_obs_over_pred']}  z={s['z_score']}  "
            f"S_locks/ev={s['S_locks_per_event']}"
        )
        print(f"   g>=2: {s['visible_next_hole_g_ge_2']}")
        print(f"   g==1: {s['hidden_next_hole_g_eq_1']}")


if __name__ == "__main__":
    main()
