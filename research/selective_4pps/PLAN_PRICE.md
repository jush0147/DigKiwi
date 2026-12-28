# Pre-Registered Plan: Zero-Extra-Cost 4-PPS Non-Clairvoyant God-Run Pricing (`sel_v2_blend` & `sel_v2_lse`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/selective-4pps-price` (from `c982537`)
- **Correctness alerts checked before freeze**: Only `#146` open (`#265` closed). Shipped `Engine::new(Strategy::WideV2)` with mandatory `--verify` assertion `shipped(7846402816084111374) == 184`.

## 1. Motivation & Hypothesis

- In **#284** (`c982537`, independently reproduced by Opus at `f3bd899b`), our strict 4-PPS `sel_v2` (2-step 16-world non-clairvoyant CRN rollout on `#246` Funnel) achieved **`+0.33% [+0.09, +0.56]`** on the 3,206-board exam with **`0 / 2,422` `>250ms`** (`mean = 107.6 ms`).
- In **#271 / #285**, Opus proved that minimizing the exponential god-run price $-\frac{1}{T}\ln\mathbb{E}[e^{-Tc}]$ ($T = 1.67$, keeping luck inside $c$) on **honest non-clairvoyant rollouts** raises `P(≤156)` by **`1.84× [1.32, 2.43]`** in real 100L without hurting average pace (`+0.64%`).
- Unlike #281 (which applied LSE to *clairvoyant* beam worlds), `sel_v2`'s 16 worlds are **honest, non-clairvoyant rollouts with luck preserved inside `(c1_w, c2_w)`**. Computing $\Delta P_{1.67} = P_{1.67}(c_2) - P_{1.67}(c_1)$ costs **0.00 ms extra CPU**.

## 2. Frozen Variants (Zero Tuning, Identical `FROZEN_V2_SPEC` & Latency)

1. **`sel_v2`** (`w = 0.0`): Baseline from #284 (`mean_diff + 0.5 * gap < 0`).
2. **`sel_v2_blend`** (`w = 0.5`): Variance-stabilized 50/50 blend (`0.5 * mean_diff + 0.5 * lse_diff + 0.5 * gap < 0`).
3. **`sel_v2_lse`** (`w = 1.0`): Pure `T = 1.67` LSE price (`lse_diff + 0.5 * gap < 0`).

## 3. Pre-Registered Metrics & Predictions (Written Before Any Run)

Evaluated on the 3,206-board exam (`main.csv`, 48 unseen futures per move), grading **both**:
1. **Mean Pace (`T → 0`)**: `mean(u - v) / 0.535` (95% whole-walk cluster bootstrap CI).
2. **God-Run Price (`T = 1.67`)**: `(P_{1.67}(u) - P_{1.67}(v)) / 0.535` on the exact 48 unseen futures (95% whole-walk cluster bootstrap CI; implied 156L multiplier $\exp(1.67 \times 140 \times \Delta \text{price})$).

- **Prediction**:
  - `sel_v2_blend` preserves `sel_v2`'s mean pace (`~ +0.30%` vs `fun_base`, within `±0.05%` of `sel_v2`) while improving `T = 1.67` god-run price over `sel_v2` by **`+0.10%` to `+0.18%`** (zero extra latency, `0%` `>250ms`).
  - Pure `sel_v2_lse` (`w = 1.0`) may have slightly higher 16-world variance than `sel_v2_blend`, potentially giving up ~`0.05%` mean pace while gaining more on `T = 1.67` price.
- **Go criterion**: `sel_v2_blend` or `sel_v2_lse` beats `sel_v2` on `T = 1.67` god-run price with 95% CI strictly `> 0` AND preserves mean pace (`>= +0.25%` vs `fun_base`, 95% CI `> 0`) with `0%` latency overhead.
