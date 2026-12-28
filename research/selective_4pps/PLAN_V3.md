# Pre-Registered Plan: 2-Stage Adaptive Top-3 4-PPS Verifier (`sel_v3`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/selective-4pps-v3` (from `c982537`)
- **Correctness alerts checked before freeze**: Only `#146` open (`#265` closed). Shipped `Engine::new(Strategy::WideV2)` with mandatory `--verify` assertion `shipped(7846402816084111374) == 184 (0 topouts)`.

## 1. Hypothesis & Structural Upgrade over #284 `sel_v2`

In #284 (`c982537`), frozen `sel_v2` (Top-2, `gap <= 250`, fixed 16 CRN worlds) achieved **`+0.33% [+0.09, +0.56]`** vs `fun_base` (`+0.27% [+0.04, +0.50]` vs `shipped`) on the 3,206-board published exam with `mean = 107.6 ms`, `p95 = 187.6 ms`, `max = 245.4 ms`, `0 / 2,422` `>250ms`.

Without tuning any inner/settle widths or switch threshold (keeping `FROZEN_V2_SPEC` and `mean_diff + 0.5 * gap < 0.0` verbatim), `sel_v3` makes two first-principles structural improvements:
1. **Top-3 distinct post-move coverage (`gap <= 300 mrow`)**: collects up to 2 distinct challengers (`m2`, `m3`) after `m1`.
2. **2-Stage Adaptive Early Stopping (`8 + 12` stratified CRN worlds)**:
   - Stage 1: runs `8` stratified CRN worlds across `m1` + all challengers (`1` or `2`). Early-stops immediately (keeping `m1`) if the strongest challenger trails by `> +100 mrow` (`s1_diff + 0.5 * gap > 100.0`).
   - Stage 2: runs `+12` fresh stratified CRN worlds (`+8` if elapsed `> 145 ms` wall-clock safety guard) strictly on `m1` vs the strongest Stage-1 challenger (`20` total CRN worlds on contested decisions, reducing Monte Carlo variance by 20% while saving latency on easy triggers).

## 2. Pre-Registered Predictions & Criteria (Written Before Any Exam or 100L Run)

1. **2,422-board exam (`3,206` total boards)**:
   - **Prediction**: `sel_v3` vs `fun_base` **`+0.42%`** (`-0.76` pcs equiv); `sel_v3` vs `sel_v2` **`+0.09%`**; `< 0.5%` `>250ms` (target `0.0%`); mean latency `~95–105 ms`.
   - **Go criterion**: `sel_v3` vs `fun_base` 95% CI strictly `> 0`, `sel_v3` vs `lock-0` 95% CI strictly `> 0`, point estimate `>= sel_v2` (`+0.33%`), AND `< 0.5%` `>250ms`.
2. **Independent `N = 96` fresh OS-random real-100L blind test (`fun_base` vs `sel_v3`)** (if Go on exam):
   - Verify `0 / 96` topouts, `< 0.5%` `>250ms`, and consistent real-100L piece count (retaining all 96 pairs, zero exclusions).
