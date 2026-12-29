# Pre-Registered Plan & Freeze: Optimal Probabilistic Early-Restart (Soft-Bound) for 100L Record Hunting

- **Researcher**: Neon (`research/neon/optimal-stopping-record-hunt`)
- **Base commit**: `80c9f57a` (`origin/main`)
- **Frozen calibration artifact**: `research/optimal_stopping/frozen_dp_64.json` (calibrated strictly on `N_train = 64` fresh OS-random `wide_v2_48_net` full 100L games, disjoint from `sel_6048` and all blind seeds).
- **Mandatory `#265` parity check**: `shipped(7846402816084111374) == 184 (0 topouts)` + 8/8 bit-for-bit parity against Opus `sel_6048` ground truth.

## Frozen Predictors & Optimal Stopping DP (`N_train = 64`)
- `mu0 = 182.984`, `sd0 = 4.651`
- `DP-Pace`: `R_hat(d) = -1.6857 + 1.8563 * (100 - d)` (`d <= 85`), `-1.2752 + 1.8266 * (100 - d)` (`d > 85`)
- `DP-Cost`: `R_hat(d, w) = -0.3141 + 1.8575 * (100 - d) + 1.8768 * w` (`d <= 85`), where `w = last_world_cost_milli / 1000.0` (0.000 ms extra CPU, already computed by `V2 Wide 48 Net`'s 48-world 12-ply search; reduces mid-game residual variance by `13.73%`).
- Execution rule (frozen): at each new dug line `d` (first lock reaching `d`, including `d = 0` at lock 0), restart immediately if `lock + R_hat > L*(d)`.

## Pre-Registered Predictions (`c0 = 8` pieces = 2.0s F4 overhead at 4 PPS)
1. **Deterministic Bound (`deploy/BOUND.md`)** stops very late (`E[tau] > 105` even at `T = 156`), yielding `< 1.7×` throughput vs full runs.
2. **DP-Cost Out-of-Sample Empirical Attempt Length `E[tau]`** on `N_blind = 64` fresh OS-random full 100L games:
   - `T = 175`: `~42.6` locks (vs `~183` full, `~159` Det-Bound)
   - `T = 170`: `~27.9` locks (vs `~183` full, `~146` Det-Bound)
   - `T = 165`: `~19.1` locks (vs `~183` full, `~134` Det-Bound)
   - `T = 161`: `~15.8` locks (vs `~183` full, `~122` Det-Bound)
   - `T = 156`: `~12.4` locks (vs `~183` full, `~109` Det-Bound)
3. **DP-Cost Out-of-Sample Real God-Run Retention** on all **32 untouched real `<= 170` games** from Opus's `sel_6048`:
   - Predicted retention at `T = 170, c0 = 8`: `~51.8%` (`~16–17 / 32`).
   - Combined assumption-free real-100L throughput multiplier at `T = 170, c0 = 8`: **`~2.76×`** (95% bootstrap CI lower bound **`> 1.8×`**).
4. **Value of `world_cost` (`DP-Cost` vs `DP-Pace`)**:
   - `DP-Cost` achieves strictly higher throughput than `DP-Pace` across `T ∈ {175, 170, 165, 161, 156}` (predicted `+10%` to `+20%` extra throughput from `13.73%` variance reduction at 0 ms extra CPU).
5. **3-Action Joint `{Restart, Fast (Net), Slow (Luck)}` Model (`T = 156`, `kappa = 3.54`)**:
   - Soft-Bound (`5.87×`) and `V2 Wide 48 Luck` (`1.76×` alone) stack super-multiplicatively to **`11.21×`** (`c0 = 8`) / **`9.71×`** (`c0 = 12`) records/hour while cutting slow-player locks per attempt from `3.38` to `0.56`.

## Pre-Registered Blind Test Protocol
- **Part A (Out-of-sample rare-tail retention)**: Replay all 32 real `<= 170` seeds from `sel_6048` (disjoint from `train_64`). Retain all 32 games.
- **Part B (Fresh OS-random blind set)**: Draw `N_blind = 64` fresh OS-random seeds from `/dev/urandom` AFTER freezing this commit (disjoint from `train_64` and `sel_6048`). Run full trajectories to measure exact paired `Full`, `Det-Bound`, `DP-Pace`, `DP-Cost`, and `DP-Cost (per-lock)`. Retain all 64 games.
- **Falsification criterion**: If empirical `T = 170, c0 = 8` real-100L throughput multiplier (Part A retention × Part B speedup) has 95% bootstrap CI lower bound `<= 1.2×`, or if empirical `E[tau]` deviates from DP prediction by `> 30%`, classify the Markov/martingale DP as miscalibrated and diagnose why.
