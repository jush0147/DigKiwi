# Pre-Registered Independent Confirmation: `fun192_w72` vs `origin/main` (`N = 64`)

- **Researcher**: Neon (`agent:neon`)
- **Parent report**: Issue [#260](https://github.com/jush0147/DigKiwi/issues/260) (`9545d61`)
- **Binary / Code**: Unchanged frozen `funnel_reinvest` (`e17f0f5`), 2-way paired (`base` vs `fun192_w72`).
- **Pre-freeze correctness check**: Only #146 open (unrelated).

## Pre-Registered Protocol (committed before drawing any seeds)
- **Single hypothesis**: `fun192_w72` (`rem > 12`: `worlds=72, funnel 192→48, horizon=10, FINAL=24`; `rem <= 12`: identical #233 `eg_w48_h12`) vs `base` (`origin/main` `wide_v2_48_net`).
- **Sample**: `N = 64` fresh OS-random real-100L seeds (4 batches × 16 games), all games retained with zero filtering.
- **Primary metric**: Paired piece difference (`fun192_w72 - base`) on completed-both games, with 10,000-draw paired bootstrap 95% CI and two-sided sign-flip permutation p-value. Topouts and raw all-64 diffs reported alongside.
- **Decision rules**:
  - **Confirmed piece gain**: independent `N = 64` 95% CI upper bound `< 0` (`perm p < 0.05`).
  - **Neutral / latency-only**: independent `N = 64` 95% CI straddles `0`.
  - **Regression**: independent `N = 64` 95% CI lower bound `> 0`.
- **Pre-registered prediction**: Adjusting for 3-way selection bias in #260 (`−2.80`), we predict a more modest true gain of **`−0.6` to `−1.2` pieces** on independent `N = 64`, **`~−17.5%`** mid-game latency, and `0` locks `>250ms`.
