# Pre-Registered Plan: 4-PPS Selective 2-Step Non-Clairvoyant Verifier (`sel_v2`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/selective-4pps-rollout`
- **Base commit**: `f0aeb7da` (`origin/main`)
- **Correctness alerts checked before freeze**: Only `#146` open (`#265` closed). Shipped `Engine::new(Strategy::WideV2)` with mandatory runtime parity assertion `shipped(7846402816084111374) == 184 (0 topouts)`.

## 1. Motivation & Phase 1 Diagnostic Summary (`diag_120.csv`)

On `N = 120` real mid-game (`rem > 14`) close-gap (`gap <= 350 mrow`) boards across 15 games (`700001..700015`):
- `#246` Funnel-192 (`192→48, F=24`) base latency: `mean = 48.6 ms`, `p95 = 57.4 ms`, `max = 63.3 ms` on 4 cores, leaving `~190 ms` of unused 4-PPS (`250 ms/lock`) budget.
- Comparing 1-step, 2-step, and 4-step non-clairvoyant CRN verifiers against an independent 32-world 4-step strong reference (`RefA` 16w + `RefB` 16w):
  - **4-step under 4-PPS (`V3_4step_12w`, `V4_4step_8w`)**: degraded (`LOGO -0.9` / `-4.5 mrow`) because 4-step trajectory divergence + small world count (`8–12`) swamps signal with variance.
  - **2-step under 4-PPS (`V2_2step_16w_4pps`)**: `mean = 127.1 ms`, `p95 = 154.4 ms`, `max = 180.7 ms`, **`0 / 120` combined locks `> 250 ms`**, `0` overflows, highest correlation with 32w 4-step reference (`r = +0.7045`), and at `V_diff + 0.5 * gap < 0` achieved **`10W / 1L / 3T`, `+6.00 ± 2.81` mrow/close-board** (with all 14 switches occurring at `gap <= 251 mrow`).

## 2. Frozen Players (Real 100L, Pure CPU, Strict Next-5, Shipped `Engine::new(Strategy::WideV2)`)

1. **`fun_base`**: `Engine::new(Strategy::WideV2)` + `sample(4, 4)` + `learn()` + `#246` Funnel (`[192, 128, 96, 64, 48]`, `FINAL = 24` when `rem > 12`).
2. **`sel_v2`**: Identical to `fun_base`, plus frozen `FROZEN_V2_SPEC` (`V2_2step_16w_4pps`):
   - Trigger: `hold.is_some() && rem > 14 && g <= 10 && order.len() >= 2 && samples > 0 && !has_success && gap_milli <= 250.0 && m1_after != m2_after`.
   - Rollout: `steps = 2`, `worlds = 16` CRN (stratified first unseen piece, 4-core parallel), inner `64/6/28/h7/F8`, settle `96/8/48/h9/F12` (strictly visible Next-5 + visible holes only).
   - Switch rule: swap `order[0] ↔ order[1]` iff `mean_diff_milli + 0.5 * gap_milli < 0.0`.

## 3. Formal Blind Test Design (Pre-Seed-Draw)

- **Sample size**: `N = 96` fresh 64-bit OS-random seeds (`python3 -c 'import secrets; ...'`), drawn ONLY AFTER this plan and code are frozen and committed.
- **Retention**: Retain all 96 pairs (`192` full 100L games), zero exclusions.
- **Primary metric**: Paired piece difference `diff = locks(sel_v2) - locks(fun_base)` (negative = `sel_v2` uses fewer pieces), 20,000-resample bootstrap 95% CI, 20,000-draw sign-flip permutation `p`.
- **Pre-registered prediction**: **`-0.40` pieces** (`~35–40` close boards × `+6.0` mrow ≈ `0.22` rows ≈ `0.40` pieces), with `< 0.5%` locks `> 250 ms` and `0` topouts.
- **Decision criteria**:
  - **Confirm / Go**: `mean(diff) < 0` AND 95% CI entirely `< 0` (`p < 0.05`) AND `0` topouts AND `< 0.5%` locks `> 250 ms`.
  - **Neutral / Unconfirmed**: 95% CI spans `0` (publish full data; only consider confirmation batch if directionally strong `p < 0.15` and latency clean).
  - **No-Go / Negative**: `mean(diff) >= 0` OR `> 0.5%` locks `> 250 ms` OR any topout regression.
