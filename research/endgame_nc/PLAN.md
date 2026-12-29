# Pre-Registered Plan: Non-Clairvoyant Endgame Search (`rem <= 14`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/endgame-nc-finish` (from `origin/main` `80c9f57a`)
- **Correctness alerts checked before freeze**: Only `#146` open. Shipped `Engine::new(Strategy::WideV2)` with mandatory `--verify` (`shipped(7846402816084111374) == 184`).

## 1. Phase 1 Diagnostic Summary (`diag_64.csv`, `N = 32` paired endgames `rem <= 14`)

Rolling out all the way to exact completion (`dug == 100`, up to 28 steps with `48/4/h8` inner player) failed both latency and strength:
- `eg_pure - eg_base`: `+0.094 ± 0.289` pcs (`5W/18T/9L`), `>250ms = 23.93%` (`max 521 ms`).
- `eg_prior - eg_base`: `+0.125 ± 0.304` pcs (`7W/15T/10L`), `>250ms = 23.53%` (`max 531 ms`).

## 2. Phase 2 Pre-Registered Blind Test (`N = 96` fresh OS-random real-100L endgames, `rem <= 14`)

Test whether extending our proven `#284 sel_v2` (**finite-horizon** 2-step 16-world CRN rollout `FROZEN_V2_SPEC`, `gap <= 250 mrow`, `mean_diff + 0.5*gap < 0`, which already tracks exact `rem_now`, `GOAL`, and `fade`) into **`rem in 4..=14`** (`eg_sel_v2`) improves `shipped` `wide_v2_48_net` in the endgame:
- **Players**: `eg_base` (shipped `Engine::new(Strategy::WideV2)`) vs `eg_sel_v2` (shipped + `endgame_nc = 3`), forked from the exact same live `Stacker` state at first entry into `rem <= 14` (`dug >= 86`).
- **Sample**: `N = 96` fresh 64-bit OS-random seeds drawn AFTER this commit; retain all 96 endgames.
- **Prediction**: Small or zero gain (`−0.05` to `+0.05` pieces), because `wide_v2_48_net` already searches `h = 12` in the endgame and all holes are visible for `rem <= 9`.
- **Go criterion**: `mean(v2eg - base) < 0` with 95% CI strictly `< 0` (`p < 0.05`), `0` topouts, and `< 1%` `>250ms` in `rem <= 14`.
