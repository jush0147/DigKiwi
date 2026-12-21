#!/usr/bin/env python3
"""Research 3A: Two-zone mass flux conservation theorem, L2 carryover sculpting test,
and exact 3-way decomposition of sealed-episode slack (actual - m_min_queue).

Conservation identities (verified with 0 violations on all 133 games / 24,909 locks):
  (1) A_1 + Phi_{2->1} = 10 * C_1 + |L_1_final|
  (2) A_{>=2}          = 10 * C_{>=2} + Phi_{2->1} + |L_{>=2}_final| + lost

Wait: be crystal clear about how a single lock's cells and clears split across zones:
  Before each lock (at garbage height g), the board has Layer 1 = row g, Layer 2+ = rows g+1..20.
  - A_1    = # cells placed directly in row g (split into dig / nodig).
  - A_{>=2}= # cells placed directly in rows g+1..20+ (split into dig / nodig; includes r>=21 lost).
  - C_1    = 1 if row g is cleared by this lock, else 0.
  - C_{>=2}= # rows r > g cleared by this lock.
  - Phi_{2->1} (for this lock): whenever C_1 == 1, the FIRST non-full row from (g+1..20)
    shifts down to become the new Layer 1' (after removing any cleared rows r > g).
    Its popcount is added to Phi_{2->1}! (And notice: if a lock clears rows g and g+1,
    row g+2 shifts into Layer 1', so C_{>=2} increments by 1 AND Phi_{2->1} = |row g+2|!)
  Double-check algebraic conservation for each lock (with lost == 0):
    Delta(|L_1|) + Delta(|L_{>=2}|)
      = (A_1 + Phi_{2->1} - 10*C_1) + (A_{>=2} - 10*C_{>=2} - Phi_{2->1})
      = A_1 + A_{>=2} - 10*(C_1 + C_{>=2})!
    And specifically:
      |L_1'| - |L_1| = A_1 - 10*C_1 + Phi_{2->1}  (EXACT!)
      |L_{>=2}'| - |L_{>=2}| = A_{>=2} - 10*C_{>=2} - Phi_{2->1} - lost  (EXACT!)
  NOTE: At the moment garbage row g-1 is dug, rows g..20 shift down by 1 while g decreases by 1,
  so relative layers (1, 2+) are completely unchanged (Lemma 3)!
  And at the end of the game (g_final = 0), |L_1_final| = |surv[0]| and |L_{>=2}_final| = sum_{r>=1} |surv[r]|.
"""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from extract import DATA, NEON_159, SEEDS_FILE, hole_of_row, normalize_trace
from lemma_check import deadline_mask, piece_cells_from_placement
from phase2.run_cover_check import m_min_geo, m_min_queue

OUT_JSON = BASE / "phase3" / "data" / "carryover_flux.json"
OUT_CSV = BASE / "phase3" / "data" / "sealed_slack.csv"

KERNEL = json.loads((DATA / "kernel_stats.json").read_text())["jstris_rounded"]
Q_FLOAT = [eval(x) for x in KERNEL["q_exact"]]


def K_prob(h: int, c: int) -> float:
    if c == h:
        return 0.0
    return Q_FLOAT[c] / (1.0 - Q_FLOAT[h])


def analyze_game(turns, strat, seed):
    A1_dig = A1_nodig = 0
    A2_dig = A2_nodig = 0
    C1 = C2 = 0
    Phi = 0
    lost = 0
    violations = 0
    slack_violations = 0

    carry_hist = [0] * 10
    clear_kinds = {"dig_and_l1": 0, "nodig_l1": 0, "high_only": 0, "multi_junk": 0}

    # L2 sculpting stats on every L1 clear (except when remaining == 0 after lock)
    sculpt_events = []

    # Sealed episode slack tracking
    in_sealed = False
    ep = None
    ep_list = []

    for idx, t in enumerate(turns):
        g = t["g"]
        rows = t["rows"]
        dl_before = deadline_mask(t["deadline"])
        board = list(rows) + [dl_before]
        h = hole_of_row(rows[g - 1])
        l1_before = board[g]
        l1_pop_before = l1_before.bit_count()

        # Check start of a new sealed episode
        if not in_sealed and ((l1_before >> h) & 1) != 0:
            in_sealed = True
            m_g, k_r, _ = m_min_geo(l1_before)
            m_q = m_min_queue(l1_before, t["cur"], t["hold"], t["next"])
            ep = {
                "strategy": strat,
                "seed": seed,
                "start_turn": t["turn"],
                "l1_pop_start": l1_pop_before,
                "m_geo": m_g,
                "m_queue": m_q,
                "locks_total": 0,
                "first_l1_clear_lock": None,  # 1-indexed lock number within episode
                "unsealed_at_lock": None,     # first lock count after which L1[h] == 0
                "n_l1_clears": 0,
                "resealed_after_first_clear": False,
            }

        cells = piece_cells_from_placement(t["placement"])
        tmp = list(board)
        a1_this = 0
        a2_this = 0
        lost_this = 0
        for r, c in cells:
            if r == g:
                a1_this += 1
            elif r > g:
                a2_this += 1
            if r >= 21:
                lost_this += 1
            elif r == 20 and ((dl_before >> c) & 1) != 0:
                lost_this += 1
            if 0 <= r < 20:
                tmp[r] |= 1 << c
            elif r == 20:
                tmp[20] |= 1 << c

        full_rows = [r for r in range(21) if tmp[r] == 0x3FF]
        dug = sum(1 for r in full_rows if r < g)
        cl1 = 1 if (g in full_rows) else 0
        cl2 = sum(1 for r in full_rows if r > g)

        # Surviving rows padded to 21
        surv = [tmp[r] for r in range(21) if r not in full_rows]
        while len(surv) < 21:
            surv.append(0)
        g_after = g - dug
        l1_after = surv[g_after]
        l1_pop_after = l1_after.bit_count()

        # Check exact lock-level zone conservation
        if cl1 == 1:
            phi_this = l1_pop_after
            Phi += phi_this
            carry_hist[phi_this] += 1
            # Verify |L_1_after| - |L_1_before| == a1_this - 10 + phi_this
            if l1_pop_after - l1_pop_before != a1_this - 10 + phi_this:
                violations += 1
        else:
            phi_this = 0
            if l1_pop_after - l1_pop_before != a1_this:
                violations += 1

        # Verify L2+ conservation on this lock (before any refill)
        l2_pop_before = sum(board[r].bit_count() for r in range(g + 1, 21))
        l2_pop_after = sum(surv[r].bit_count() for r in range(g_after + 1, 21))
        if l2_pop_after - l2_pop_before != a2_this - 10 * cl2 - phi_this - lost_this:
            violations += 1

        if dug:
            A1_dig += a1_this
            A2_dig += a2_this
        else:
            A1_nodig += a1_this
            A2_nodig += a2_this
        C1 += cl1
        C2 += cl2
        lost += lost_this

        # Clear type histogram
        junk_cleared = cl1 + cl2
        if junk_cleared >= 2:
            clear_kinds["multi_junk"] += 1
        if cl1 and dug:
            clear_kinds["dig_and_l1"] += 1
        elif cl1 and not dug:
            clear_kinds["nodig_l1"] += 1
        elif cl2 and not cl1:
            clear_kinds["high_only"] += 1

        # L2 sculpting check on L1 clears (when remaining garbage > 0)
        rem_after = t["remaining"] - dug
        if cl1 == 1 and rem_after > 0 and idx + 1 < len(turns):
            nxt = turns[idx + 1]
            h_after = hole_of_row(nxt["rows"][nxt["g"] - 1])
            h_next = hole_of_row(nxt["rows"][nxt["g"] - 2]) if nxt["g"] >= 2 else None
            # Baselines given m = l1_pop_after:
            # Uniform over 10 cols: m / 10
            # Kernel-weighted given previous hole (for h_after: if dug==0, h_after==h, so K doesn't apply;
            # compare against uniform m/10 for h_after when dug==0, and K(h, c) when dug==1!)
            p_unif = l1_pop_after / 10.0
            p_kern_after = (
                sum(K_prob(h, c) for c in range(10) if (l1_after >> c) & 1)
                if dug == 1 else p_unif
            )
            p_kern_next = (
                sum(K_prob(h_after, c) for c in range(10) if (l1_after >> c) & 1)
                if h_next is not None else None
            )
            sculpt_events.append({
                "dug": dug,
                "m": l1_pop_after,
                "seals_after": int(((l1_after >> h_after) & 1) != 0),
                "p_unif": p_unif,
                "p_kern_after": p_kern_after,
                "has_next": h_next is not None,
                "seals_next": int(((l1_after >> h_next) & 1) != 0) if h_next is not None else 0,
                "p_kern_next": p_kern_next if p_kern_next is not None else 0.0,
            })

        # Update sealed episode tracker
        if in_sealed:
            if dug:
                # Episode ends!
                assert ep["unsealed_at_lock"] is not None
                actual = ep["locks_total"]
                pre_slack = ep["first_l1_clear_lock"] - ep["m_queue"]
                reseal_extra = ep["unsealed_at_lock"] - ep["first_l1_clear_lock"]
                post_vol = actual - ep["unsealed_at_lock"]
                if pre_slack + reseal_extra + post_vol != actual - ep["m_queue"]:
                    slack_violations += 1
                if pre_slack < 0 or reseal_extra < 0 or post_vol < 0:
                    slack_violations += 1
                ep["actual"] = actual
                ep["pre_clear_slack"] = pre_slack
                ep["reseal_extra_locks"] = reseal_extra
                ep["post_unseal_voluntary"] = post_vol
                ep_list.append(ep)
                in_sealed = False
                ep = None
            else:
                ep["locks_total"] += 1
                if cl1 == 1:
                    ep["n_l1_clears"] += 1
                    if ep["first_l1_clear_lock"] is None:
                        ep["first_l1_clear_lock"] = ep["locks_total"]
                        if ((l1_after >> h) & 1) != 0:
                            ep["resealed_after_first_clear"] = True
                # First time L1[h] becomes 0 (must follow an L1 clear)
                if ep["unsealed_at_lock"] is None and ((l1_after >> h) & 1) == 0:
                    assert ep["first_l1_clear_lock"] is not None
                    ep["unsealed_at_lock"] = ep["locks_total"]

        # Account for any cells pushed above row 20 by refill (must match 0 in our dataset)
        if idx + 1 < len(turns):
            nxt = turns[idx + 1]
            new_rows = nxt["spawned"] - t["spawned"]
            if new_rows > 0:
                vis_len = 20 - nxt["g"]
                lost_refill = sum(m.bit_count() for m in surv[g_after + vis_len + 1:])
                lost += lost_refill

    assert not in_sealed, f"{strat}/{seed} ended inside sealed episode"
    # Final game-level conservation identities
    l1_final = l1_pop_after
    l2_final = sum(surv[r].bit_count() for r in range(g_after + 1, 21))
    if (A1_dig + A1_nodig) + Phi != 10 * C1 + l1_final:
        violations += 1
    if (A2_dig + A2_nodig) != 10 * C2 + Phi + l2_final + lost:
        violations += 1

    return {
        "N": len(turns),
        "A1_dig": A1_dig,
        "A1_nodig": A1_nodig,
        "A2_dig": A2_dig,
        "A2_nodig": A2_nodig,
        "C1": C1,
        "C2": C2,
        "Phi": Phi,
        "l1_final": l1_final,
        "l2_final": l2_final,
        "lost": lost,
        "violations": violations,
        "slack_violations": slack_violations,
        "carry_hist": carry_hist,
        "clear_kinds": clear_kinds,
        "sculpt_events": sculpt_events,
        "episodes": ep_list,
    }


def summarize_sculpt(evs):
    n = len(evs)
    if n == 0:
        return {"n": 0}
    def stat(sub, key_obs, key_pred):
        m = len(sub)
        if m == 0:
            return {"n": 0}
        obs = sum(e[key_obs] for e in sub)
        pred = sum(e[key_pred] for e in sub)
        var = sum(e[key_pred] * (1.0 - e[key_pred]) for e in sub)
        z = (obs - pred) / math.sqrt(var) if var > 0 else 0.0
        return {
            "n": m,
            "obs_rate": round(obs / m, 5),
            "pred_rate": round(pred / m, 5),
            "R": round(obs / pred, 4) if pred > 0 else None,
            "z": round(z, 2),
        }

    nodig_ev = [e for e in evs if e["dug"] == 0]
    dig_ev = [e for e in evs if e["dug"] == 1]
    next_ev = [e for e in evs if e["has_next"]]
    return {
        "n_all_l1_clears": n,
        "nodig_L1_reseal_vs_unif": stat(nodig_ev, "seals_after", "p_unif"),
        "dig_L1_seal_h_after_vs_kern": stat(dig_ev, "seals_after", "p_kern_after"),
        "all_L1_seal_h_next_vs_kern": stat(next_ev, "seals_next", "p_kern_next"),
        "dig_L1_seal_h_next_vs_kern": stat([e for e in dig_ev if e["has_next"]], "seals_next", "p_kern_next"),
        "nodig_L1_seal_h_next_vs_kern": stat([e for e in nodig_ev if e["has_next"]], "seals_next", "p_kern_next"),
    }


def main():
    seeds = [s.strip() for s in SEEDS_FILE.read_text().splitlines() if s.strip()]
    out = {
        "total_games": 0,
        "total_conservation_violations": 0,
        "total_slack_decomp_violations": 0,
        "by_strategy": {},
    }
    all_eps = []

    for strat in ("flux", "kite", "bc4", "neon159"):
        games = []
        if strat == "neon159":
            if not NEON_159.exists():
                continue
            meta, turns, _ = normalize_trace(NEON_159)
            games.append(analyze_game(turns, strat, str(meta["seed"])))
        else:
            for seed in seeds:
                p = DATA / "traces" / strat / f"{seed}.jsonl.gz"
                if not p.exists():
                    continue
                _, turns, _ = normalize_trace(p)
                games.append(analyze_game(turns, strat, seed))
        if not games:
            continue

        ng = len(games)
        out["total_games"] += ng
        out["total_conservation_violations"] += sum(g["violations"] for g in games)
        out["total_slack_decomp_violations"] += sum(g["slack_violations"] for g in games)

        mean = lambda k: round(sum(g[k] for g in games) / ng, 3)
        tot_C1 = sum(g["C1"] for g in games)
        tot_Phi = sum(g["Phi"] for g in games)
        carry_hist = [sum(g["carry_hist"][i] for g in games) for i in range(10)]
        ck = {k: sum(g["clear_kinds"][k] for g in games) for k in ("dig_and_l1", "nodig_l1", "high_only", "multi_junk")}
        sculpt = summarize_sculpt([e for g in games for e in g["sculpt_events"]])

        eps = [e for g in games for e in g["episodes"]]
        all_eps.extend(eps)
        ne = len(eps)
        tot_slack = sum(e["actual"] - e["m_queue"] for e in eps)
        tot_pre = sum(e["pre_clear_slack"] for e in eps)
        tot_res = sum(e["reseal_extra_locks"] for e in eps)
        tot_post = sum(e["post_unseal_voluntary"] for e in eps)
        assert tot_pre + tot_res + tot_post == tot_slack
        n_clears_hist = dict(sorted(Counter(e["n_l1_clears"] for e in eps).items()))
        resealed_cnt = sum(1 for e in eps if e["resealed_after_first_clear"])

        out["by_strategy"][strat] = {
            "games": ng,
            "mean_N": mean("N"),
            "mean_A1_dig": mean("A1_dig"),
            "mean_A1_nodig": mean("A1_nodig"),
            "mean_A2_dig": mean("A2_dig"),
            "mean_A2_nodig": mean("A2_nodig"),
            "mean_A1_total": round((sum(g["A1_dig"] + g["A1_nodig"] for g in games)) / ng, 3),
            "mean_A2_total": round((sum(g["A2_dig"] + g["A2_nodig"] for g in games)) / ng, 3),
            "share_A1_of_4N": round(sum(g["A1_dig"] + g["A1_nodig"] for g in games) / sum(4 * g["N"] for g in games), 4),
            "mean_C1": mean("C1"),
            "mean_C2": mean("C2"),
            "share_C1_of_C": round(tot_C1 / (tot_C1 + sum(g["C2"] for g in games)), 4),
            "mean_Phi": mean("Phi"),
            "m_carry_mean": round(tot_Phi / tot_C1, 4) if tot_C1 else 0.0,
            "carry_hist": carry_hist,
            "clear_kinds_total": ck,
            "clear_kinds_per_game": {k: round(v / ng, 3) for k, v in ck.items()},
            "sculpting": sculpt,
            "sealed_slack_decomp": {
                "n_episodes": ne,
                "mean_actual": round(sum(e["actual"] for e in eps) / ne, 4),
                "mean_m_queue": round(sum(e["m_queue"] for e in eps) / ne, 4),
                "mean_total_slack": round(tot_slack / ne, 4),
                "mean_pre_clear_slack": round(tot_pre / ne, 4),
                "mean_reseal_extra_locks": round(tot_res / ne, 4),
                "mean_post_unseal_voluntary": round(tot_post / ne, 4),
                "shares_of_slack": {
                    "pre_clear": round(tot_pre / tot_slack, 4) if tot_slack else 0.0,
                    "reseal": round(tot_res / tot_slack, 4) if tot_slack else 0.0,
                    "post_unseal": round(tot_post / tot_slack, 4) if tot_slack else 0.0,
                },
                "resealed_after_first_clear_count": resealed_cnt,
                "resealed_after_first_clear_rate": round(resealed_cnt / ne, 4),
                "n_l1_clears_hist": n_clears_hist,
            },
        }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    with OUT_CSV.open("w", newline="") as f:
        fields = [
            "strategy", "seed", "start_turn", "l1_pop_start", "m_geo", "m_queue",
            "actual", "first_l1_clear_lock", "unsealed_at_lock", "n_l1_clears",
            "resealed_after_first_clear", "pre_clear_slack", "reseal_extra_locks", "post_unseal_voluntary",
        ]
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(all_eps)

    print(f"Games={out['total_games']}  conservation_violations={out['total_conservation_violations']}  slack_violations={out['total_slack_decomp_violations']}")
    assert out["total_conservation_violations"] == 0
    assert out["total_slack_decomp_violations"] == 0
    for s, d in out["by_strategy"].items():
        print(f"\n=== {s} (g={d['games']}) ===")
        print(f"  A1={d['mean_A1_total']} (dig={d['mean_A1_dig']}, nodig={d['mean_A1_nodig']})  A2={d['mean_A2_total']} (dig={d['mean_A2_dig']}, nodig={d['mean_A2_nodig']})  share_A1={d['share_A1_of_4N']}")
        print(f"  C1={d['mean_C1']}  C2={d['mean_C2']}  share_C1={d['share_C1_of_C']}  Phi={d['mean_Phi']}  m_carry={d['m_carry_mean']}")
        print(f"  clear_kinds/g={d['clear_kinds_per_game']}  carry_hist={d['carry_hist']}")
        print(f"  sculpt={d['sculpting']}")
        print(f"  slack={d['sealed_slack_decomp']}")


if __name__ == "__main__":
    main()
