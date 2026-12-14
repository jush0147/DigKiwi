#!/usr/bin/env python3
"""
Independent analyzer for Neon Direction B raw per-turn PIMC matrix JSONL.
Strictly separates:
  - exact_root_match (exact root_idx identity)
  - zero_regret_tie_swap (different root_idx with 0 CVaR score difference)
  - pos_regret_change (different root_idx with positive 16-world CVaR regret)
  - chosen_fallback_diff (whether actual engine chosen move differed from argmin agg_sc)
And computes §3.6 per-cell cost correlation (w_nodes & w_cpu_us for kept vs skipped cells).
"""
import json
import math
import sys

def cvar25_score(scores):
    w = len(scores)
    if w == 0:
        return 0
    s = sum(scores)
    # Rust integer division truncates toward zero
    mean_sc = int(s / w) if s >= 0 else -int((-s) / w)
    if w >= 4:
        tail_k = (w + 3) // 4
        srt = sorted(scores, reverse=True)
        ts = sum(srt[:tail_k])
        tail_sc = int(ts / tail_k) if ts >= 0 else -int((-ts) / tail_k)
        num = 75 * mean_sc + 25 * tail_sc
        return int(num / 100) if num >= 0 else -int((-num) / 100)
    return mean_sc

def eval_policy(pimc_turns, name, mode, p1=0.0, p2=0.0):
    exact_match = 0
    tie_swap = 0
    pos_reg = 0
    regrets = []

    kept_cells = skipped_cells = 0
    kept_nodes = skipped_nodes = 0
    kept_us = skipped_us = 0

    for t in pimc_turns:
        roots = t["roots"]
        k = len(roots)
        full_sc = [cvar25_score(r["w_scores"][:16]) for r in roots]
        best_full = min(range(k), key=lambda i: (full_sc[i], roots[i]["root_idx"]))
        best_full_sc = full_sc[best_full]

        if mode == "uniform":
            u_w = int(p1)
            for ai in range(k):
                for w in range(16):
                    if w < u_w:
                        kept_cells += 1
                        kept_nodes += roots[ai]["w_nodes"][w]
                        kept_us += roots[ai]["w_cpu_us"][w]
                    else:
                        skipped_cells += 1
                        skipped_nodes += roots[ai]["w_nodes"][w]
                        skipped_us += roots[ai]["w_cpu_us"][w]
            u_sc = [cvar25_score(r["w_scores"][:u_w]) for r in roots]
            chosen = min(range(k), key=lambda i: (u_sc[i], roots[i]["root_idx"]))
        else:
            alive = [True] * k
            eval_done = [0] * k
            for w in range(16):
                for ai in range(k):
                    if alive[ai]:
                        eval_done[ai] = w + 1
                        kept_cells += 1
                        kept_nodes += roots[ai]["w_nodes"][w]
                        kept_us += roots[ai]["w_cpu_us"][w]
                    else:
                        skipped_cells += 1
                        skipped_nodes += roots[ai]["w_nodes"][w]
                        skipped_us += roots[ai]["w_cpu_us"][w]
                w_done = w + 1
                if w_done in (4, 8):
                    param = p1 if w_done == 4 else p2
                    alive_idxs = [ai for ai in range(k) if alive[ai]]
                    if len(alive_idxs) > 1:
                        cur = {ai: cvar25_score(roots[ai]["w_scores"][:w_done]) for ai in alive_idxs}
                        leader = min(alive_idxs, key=lambda ai: (cur[ai], ai))
                        leader_sc = cur[leader]
                        if mode == "crn_m":
                            for ai in alive_idxs:
                                if ai != leader and (cur[ai] - leader_sc) > param:
                                    alive[ai] = False
                        elif mode == "crn_se":
                            for ai in alive_idxs:
                                if ai == leader:
                                    continue
                                diffs = [roots[ai]["w_scores"][j] - roots[leader]["w_scores"][j] for j in range(w_done)]
                                mean_d = sum(diffs) / w_done
                                var_d = sum((d - mean_d) ** 2 for d in diffs)
                                se = max(1.0, math.sqrt(var_d / (w_done * (w_done - 1))))
                                if mean_d > param * se and cur[ai] > leader_sc:
                                    alive[ai] = False
                        if sum(alive) <= 1:
                            for rw in range(w + 1, 16):
                                for ai in range(k):
                                    skipped_cells += 1
                                    skipped_nodes += roots[ai]["w_nodes"][rw]
                                    skipped_us += roots[ai]["w_cpu_us"][rw]
                            break
            surv = [ai for ai in range(k) if alive[ai]]
            chosen = min(surv, key=lambda ai: (cvar25_score(roots[ai]["w_scores"][:eval_done[ai]]), roots[ai]["root_idx"]))

        reg = full_sc[chosen] - best_full_sc
        if chosen == best_full:
            exact_match += 1
        elif reg == 0:
            tie_swap += 1
        else:
            pos_reg += 1
        regrets.append(reg)

    n = max(1, len(pimc_turns))
    tot_cells = max(1, kept_cells + skipped_cells)
    tot_nodes = max(1, kept_nodes + skipped_nodes)
    tot_us = max(1, kept_us + skipped_us)
    regrets.sort()
    p95 = regrets[min(len(regrets) - 1, int(len(regrets) * 0.95))]
    print(
        f"{name:18} | cells_sav={100*skipped_cells/tot_cells:5.1f}% | nodes_sav={100*skipped_nodes/tot_nodes:5.1f}% | cpu_us_sav={100*skipped_us/tot_us:5.1f}% "
        f"| exact={exact_match:3}/{n} ({100*exact_match/n:5.2f}%) tie_swap={tie_swap:2} pos_reg={pos_reg:2} "
        f"| reg: mean={sum(regrets)/n:5.2f} p95={p95:3} max={regrets[-1]:4} "
        f"| nodes/cell: kept={kept_nodes/max(1,kept_cells):6.1f} skip={skipped_nodes/max(1,skipped_cells):6.1f} "
        f"| us/cell: kept={kept_us/max(1,kept_cells):7.1f} skip={skipped_us/max(1,skipped_cells):7.1f}"
    )

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "research/dir_crn_bai/raw_matrix_verify.jsonl"
    turns = [json.loads(line) for line in open(path)]
    branches = {}
    pimc_turns = []
    fallback_diffs = 0
    tot_s1_nodes = 0
    tot_pimc_nodes = 0
    for t in turns:
        b = t["branch"]
        branches[b] = branches.get(b, 0) + 1
        tot_s1_nodes += t["s1_nodes"]
        tot_pimc_nodes += t["pimc_nodes"]
        if b == "s1_plus_pimc" and len(t["roots"]) >= 2 and t["roots"][0]["w_eval_cnt"] == 16:
            pimc_turns.append(t)
            # Check whether engine's actual chosen move equals argmin(agg_sc, root_idx)
            best_r = min(t["roots"], key=lambda r: (r["agg_sc"], r["root_idx"]))
            ch = t["chosen"]
            if (best_r["piece"], best_r["i"], best_r["j"], best_r["rot"], best_r["hold"]) != (
                ch["piece"], ch["i"], ch["j"], ch["rot"], ch["hold"]
            ):
                fallback_diffs += 1

    print(f"Raw JSONL: {path}")
    print(f"Total turns: {len(turns)} | Branches: {branches}")
    print(f"PIMC turns (k>=2, w=16): {len(pimc_turns)} | Engine build_inputs fallback diffs: {fallback_diffs}")
    print(f"Node share: S1={tot_s1_nodes} ({100*tot_s1_nodes/(tot_s1_nodes+tot_pimc_nodes):.2f}%), PIMC={tot_pimc_nodes} ({100*tot_pimc_nodes/(tot_s1_nodes+tot_pimc_nodes):.2f}%)")
    print("-" * 175)
    eval_policy(pimc_turns, "CRN_M_4_8_120_60", "crn_m", 120, 60)
    eval_policy(pimc_turns, "CRN_M_4_8_200_100", "crn_m", 200, 100)
    eval_policy(pimc_turns, "CRN_SE_4_8_t1.5_1.2", "crn_se", 1.5, 1.2)
    eval_policy(pimc_turns, "Uniform_8", "uniform", 8)
    eval_policy(pimc_turns, "Uniform_6", "uniform", 6)

if __name__ == "__main__":
    main()
