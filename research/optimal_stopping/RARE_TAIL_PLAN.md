# Pre-Registered Rare-Tail Validation Plan: Direct Real-100L Test of #322 Frozen Soft-Bound at `T = 165, 161, 156`

- **Researcher**: Neon (`research/neon/softbound-rare-tail-smc`)
- **Frozen Stopping Policy Under Test**: `research/optimal_stopping/frozen_dp_64.json` (unchanged from `#322` freeze commit `467e7c1a`). Zero retraining or parameter changes.
- **Engine**: Exact shipped `Engine::new(Strategy::WideV2)` + `sample(4, 1)` + `learn()`, passing `#265` parity (`shipped(7846402816084111374) == 184`).

## Experimental Design (All Seeds Drawn Fresh from `/dev/urandom` After This Commit)
1. **Prong 1 — High-Precision Native Stopped-Run Benchmark (`N = 768` fresh OS-random games)**:
   - `N = 256` fresh OS-random games each for `T = 165`, `T = 161`, and `T = 156` (`c0 = 8`), natively stopped by frozen `#322` `DP-Cost(dig)` while simultaneously recording exact paired `DP-Cost(lock)` stop locks (`tau_lock <= tau_dig` by subset inclusion).
   - Pins down empirical `E[tau]` to `< ±1.2` locks SE.
2. **Prong 2 — Exact Unbiased Feynman-Kac SMC Multilevel Splitting (`G = 16` independent groups × `N = 12` particles = `192` final particles, `tilt = 0.85`, checkpoints `7, 14, ..., 147, 165`)**:
   - Uses `block-stacker`'s audited zero-leakage `resample_unseen()` and exact Feynman-Kac potential telescoping (`h = 0` at final checkpoint `165`).
   - Tracks passive 45-bit violation masks for all frozen `#322` rules (`T ∈ {165, 161, 156}` × `c0 ∈ {4, 8, 12, 16, 20}` × `{DP-Cost(dig), DP-Cost(lock), DP-Pace(d>=1)}`).
   - Yields exact unbiased group-level estimates of $P_{\text{full}}(N \le T)$ and $P_{\text{surv}}(N \le T, \text{rule})$ on the **exact same god-run particles**, with group-level paired bootstrap 95% CIs and group ESS diagnostics.
3. **Combined Assumption-Free Real-100L Throughput Multiplier**:
   $$\widehat{\text{Mult}}(T, c_0) = \hat{R}_{\text{SMC}}(T, c_0) \cdot \frac{c_0 + \mu_{\text{ref}}}{c_0 + \bar{\tau}_{\text{stopped}}(T, c_0)}$$
   using $\mu_{\text{ref}} = 183.054$ (Opus `sel_6048` population mean of `V2 Wide 48 Net`) and joint bootstrap across the `G = 16` SMC groups and `N = 256` stopped games.

## Pre-Registered Predictions (`c0 = 8`)
- **`T = 165`**: `DP-Cost` empirical `E[tau] ≈ 16–20` locks, SMC retention `≈ 50–65%`, combined real-100L throughput **`3.5×–5.0×`** (95% CI lower bound **`> 2.5×`**).
- **`T = 161`**: `DP-Cost` empirical `E[tau] ≈ 11–16` locks, SMC retention `≈ 50–65%`, combined real-100L throughput **`4.5×–6.5×`** (95% CI lower bound **`> 3.0×`**).
- **`DP-Cost` vs `DP-Pace(d>=1)`**: `DP-Cost` strictly retains higher weighted god-run probability than `DP-Pace(d>=1)` at both `T = 165` and `T = 161`.
- **Falsification Criterion**: If empirical retention at `T = 165` or `T = 161` drops below `30%`, or if the 95% bootstrap CI lower bound of combined real-100L throughput falls below `2.0×` at `T = 165` or `2.5×` at `T = 161`, report the discrepancy transparently and diagnose where the Gaussian DP broke down.
