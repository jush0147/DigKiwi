# Pre-Registered Plan: Two-Stage Monte Carlo Variance-Optimal Allocation (`mc24_2step` & `mc16_3step`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/selective-4pps-mcopt` (from `#284` `c982537`)
- **Correctness alerts checked before freeze**: Only `#146` open (`#265` closed). Shipped `Engine::new(Strategy::WideV2)` with mandatory `--verify` assertion `shipped(7846402816084111374) == 184`.

## 1. First-Principles Hypothesis (Two-Stage MC Variance Minimization)

In `#284 sel_v2`, total variance is $\text{Var}(\hat{\Delta}) = \frac{1}{W}(\sigma_{\text{out}}^2 + \sigma_{\text{set}}^2 / M)$ with $W = 16$ outer CRN worlds and $M = 8$ inner settle worlds. Because $\sigma_{\text{out}}^2 \gg \sigma_{\text{set}}^2$ (and `settle` uses shared CRN seeds across `m1`/`m2`), the Cauchy-Schwarz variance-optimal inner settle count is $M^* \approx 3\text{–}4$, not $8$.

Halving `settle_worlds` (`8 → 4`) frees ~30% of verifier latency while keeping total terminal settles comparable, allowing two strict `<250ms` 4-PPS reinvestments (with identical `gap <= 250`, `rem > 14`, `mean_diff + 0.5 * gap < 0` rule):
1. **`mc24_2step`**: `steps = 2`, **`worlds = 24`** (+50% outer CRN worlds), `settle_worlds = 4`.
2. **`mc16_3step`**: **`steps = 3`** (+1 extra non-clairvoyant step), `worlds = 16`, `settle_worlds = 4`.

## 2. Pre-Registered Predictions & Criteria (Written Before Any Graded Exam Run)

Evaluated on the 3,206-board published exam (`main.csv`, 48 unseen futures, 95% whole-walk cluster bootstrap CI):
- **Prediction**:
  - `mc24_2step` reduces outer CRN Monte Carlo variance by 33% (`16 → 24` worlds), improving over `sel_v2` (`+0.33%`) to **`~+0.40%`** (`+0.07%` head-to-head) at matched `<250ms` latency (`<0.5% >250ms`).
  - `mc16_3step` tests whether a 3rd non-clairvoyant step breaks additional clairvoyance without 4-step's variance blowup (`~+0.35–0.42%`).
- **Go criterion**: Beats `fun_base` AND `lock-0` with 95% CI strictly `> 0`, improves point estimate over `sel_v2` (`+0.33%`) with positive head-to-head gain, AND stays `< 0.5%` `>250ms` on 4 cores.
