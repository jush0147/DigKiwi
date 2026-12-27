# ONCR (`oncr_r5`) Independent `N = 100` Confirmation Blind Plan

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/online-nc-rollout`
- **Parent Issue**: #234 (`48`-game initial blind test gave `-1.208 ± 0.806`, `95% CI [-2.812, +0.292]`, `0/7,730` mid-game `>250ms`)
- **Pre-freeze `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Frozen Exact Specification (Zero Changes from #234)
- **Control (`stock`)**: Exact `origin/main` `wide_v2_48_net` (`KITE_ONCR=0`, 4 threads).
- **Treatment (`oncr_r5`)**: Exact frozen `oncr_r5` from commit `4b4f0d17` (`KITE_ONCR=1`, 4 threads: `rem > 18`, `gap_milli < 100.0`, `K = 32` stratified CRN futures, `T = 8` steps, `d=4, w=32` pure `leaf` strict `h4`, flip iff `mean_d1 - mean_d0 > 0.15`).
- **No hyperparameter tuning, no code changes, no early stopping.**

## 2. Fresh Independent Sample & Decision Rule
- **Seeds**: `100` fresh OS-random seeds in `confirm_seeds_100.txt` (verified 0 overlap with `blind_seeds_48.txt`).
- **Retain all 100 pairs unconditionally.**
- **Primary Analysis (Independent `N = 100`)**: Paired mean delta `(oncr_r5 - stock)`, SE, 95% bootstrap CI, two-sided permutation p-value, W/T/L, mid-game `>250ms` rate.
- **Secondary Analysis (Pooled `N = 148`, combining #234 `48` + independent `100`)**: Exact same frozen binary & protocol; expected `SE ≈ ±0.46` pieces.
- **Verdict Criterion**:
  - **Confirmed Positive**: Independent `N = 100` mean `< 0` AND Pooled `N = 148` 95% bootstrap CI strictly `< 0` (with mid-game `>250ms < 0.5%`).
  - **Refuted / Null**: Independent `N = 100` mean `>= 0` OR Pooled `N = 148` 95% CI still straddles `0`.
