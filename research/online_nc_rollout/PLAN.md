# Online Non-Clairvoyant Fast-Policy Rollout Reranker (ONCR) — Frozen Plan

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/online-nc-rollout`
- **Baseline Commit**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Pre-freeze `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Motivation & Hypothesis
Opus (#212) and Neon (#216) proved that `wide_v2_48_net`'s close-move errors are dominated by **clairvoyance (Wait-and-See / Strategy Fusion)** in `depth = shared+1..=10`. Prior attempts to remove clairvoyance failed either by truncating lookahead depth (#230 `NC-0`) or by replanning with another clairvoyant sub-search (#177/#180/#187 `KITE_REPLAN`).

Meanwhile, #233 showed that stock `wide_v2_48_net` has `0.000%` mid-game `>250ms` spikes (`mean ≈ 85 ms/lock`), leaving ~160 ms of 4-PPS headroom on close mid-game moves.

**Hypothesis**: On close mid-game decisions (`rem > 18`, top-2 `wide_v2_48_net` gap `< 100` milli-rows), running a **strictly non-clairvoyant fast bitboard policy** (`d=4, w=32`, pure `leaf`, strictly observing only current Next-5 and visible 4 garbage holes) across `K = 32` stratified CRN futures for `T = 8` steps and scoring by **pure model-free lines dug (`D_8`)** detects clairvoyance-inflated `m0` moves and improves 100L piece count while staying within 4-PPS latency.

## 2. Offline Calibration & Diagnostic Evidence (Non-Blind)
1. **Policy Ladder (`nc_rollout_ladder`, 32 calibration games)**:
   - `L6_w128_net32_h10` reproduces #188's `187.91` pieces/100L (`3.02 ms/step`).
   - Strict 4-hole observability (`h4`) degrades `L6_w128_net32_h4` by `+13.90` pieces (`201.81`) because `net.bin` penalizes unknown `NONE` holes (`dd >= 1`), echoing Opus's #219 observation.
   - Pure `leaf` + strict `h4` (`L4_w32_leaf_h4`) runs in `396 μs/step` (`216.62` pieces/100L, `0/32` overflows).
2. **Close-Move Audit (`nc_rollout_audit`, `N = 100` close decisions from 2 calibration games, disjoint Eval `K=48` vs Online `K=48` futures, `diag_100.jsonl`)**:
   - Pure model-free `dd` (`D_8`) correlates far more strongly with the strong `H10+net` Eval Oracle (`r = +0.3526` for `R5`, `+0.3710` for `R6`) than terminal-`net`-settled `dv` (`r = +0.2651`).
   - On `R5_d4w32_T8_K32` (`56.5 ms` 4-core), flipping when `gap < 100` milli-rows and `dd > 0.15` yields **`+0.0125` rows/dec** on `H10+net` (`+0.0271` on strict `H4+leaf`), across a smooth plateau (`th_dd ∈ [0.05, 0.20]` gives `+0.0125` to `+0.0142`).
   - Wins persist on same-root-dig pairs (`n = 51`: `+0.0174 [+0.0019, +0.0367]`), ruling out a naive "dig now" artifact.

## 3. Frozen Blind Evaluation Specification (`oncr_r5`)
- **Control (`stock`)**: Exact `origin/main` `wide_v2_48_net` (`KITE_ONCR=0`, 4 threads).
- **Treatment (`oncr_r5`)**: Exact `wide_v2_48_net` + `KITE_ONCR=1`:
  - Trigger: `rem > 18`, `!has_success`, top-2 legal placements differ in post-move `(cap, hand, dug)`, and `gap_milli < 100.0`.
  - Rollout: `K = 32` stratified CRN futures (deterministic from visible state only), `T = 8` steps, `FastPolicy(d=4, w=32, leaf, strict h4, no net)`.
  - Flip rule: Swap `m1` ahead of `m0` iff `mean_d1 - mean_d0 > 0.15` (`sum_d1 - sum_d0 >= 5` lines across 32 worlds).
- **Sample Size**: `N = 48` paired 100L games on fresh OS-random seeds (`blind_seeds_48.txt`). Retain all 48 pairs unconditionally.

## 4. Falsification / Go-No-Go Criteria
- **Positive**: Paired mean delta `(oncr_r5 - stock) < 0` pieces/100L with 95% bootstrap CI excluding 0 (or strong directional evidence with acceptable 4-PPS latency).
- **Negative (Falsified)**: Paired mean delta `>= 0` (or CI straddling 0 with negligible point estimate `> -0.3` pieces) OR mid-game `>250ms` rate rising materially above 1%. Either outcome will be published in full.
