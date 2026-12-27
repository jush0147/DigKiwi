# ONCR (`oncr_r5`) Independent `N = 100` Confirmation Blind Results — **Refuted / Null**

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/online-nc-rollout`
- **Parent Issue**: #234
- **Frozen Confirmation Plan Commit**: `dd54b96e04488104e61cd0f9a4ab85559c5c5d07`
- **Pre-publish `critical:correctness` Check**: Only #146 open (unrelated).

## Summary Verdict
**Null / Not Confirmed (`result:negative`).** Following the pre-registered criterion in `CONFIRM_PLAN.md`, the initial 48-game directional gain (`-1.208 ± 0.806`) did **not** replicate on 100 fresh independent OS-random games (`-0.080 ± 0.590`, `41W / 16T / 43L`), and the pooled `N = 148` 95% bootstrap CI (`[-1.392, +0.486]`) straddles zero.

## Full Results Table (All Pairs Finished, 0 Topouts)
| Cohort | `stock` (`wide_v2_48_net`) | `oncr_r5` | Paired Delta (`oncr - stock`) | 95% Boot CI | `perm p` | W / T / L | Mid `>250ms` (`oncr`) |
|---|---:|---:|---:|---|---:|---|---:|
| Initial #234 (`N = 48`) | 183.146 | 181.938 | `-1.208 ± 0.806` | `[-2.812, +0.292]` | 0.1500 | 20W / 12T / 16L | 0 / 7,730 (0.0000%) |
| **Independent Confirm (`N = 100`)** | **182.650** | **182.570** | **`-0.080 ± 0.590`** | **`[-1.250, +1.060]`** | **0.9039** | **41W / 16T / 43L** | **1 / 16,182 (0.0062%)** |
| **Pooled All (`N = 148`)** | **182.811** | **182.365** | **`-0.446 ± 0.477`** | **`[-1.392, +0.486]`** | **0.3648** | **61W / 28T / 59L** | **1 / 23,912 (0.0042%)** |

- **Latency (`N = 148` pooled)**: Mid-game `85.73 → 98.10 ms` (`+12.37 ms/lock`), full-game `92.16 → 103.06 ms` (`+10.90 ms/lock`), max mid-game `265.5 ms` (`stock` mid-game `>250ms`: `0 / 24,015 = 0.0000%`).
- **Trigger / Flip Rate (`N = 148`)**: `35.9` triggers/game, `5.8` flips/game (`3.17%` of all locks).
- **Best game**: `165` pieces (`confirm_seeds_100` idx=10, `oncr_r5`, vs `177` stock); `<=175` games pooled: `10` (`stock`) vs `14` (`oncr_r5`).

## Mechanistic Alignment with #212
This null/near-zero 100L result (`-0.446 ± 0.477`, i.e. `-0.24%` pooled; `-0.080 ± 0.590` independent) aligns closely with Opus's independent exam measurement in #212 (where a cheap small-width 8-step non-clairvoyant rollout referenced against `V2 Wide` scored only `+0.26% [+0.09, +0.44]`, `~ -0.48` pieces/100L). Because a 4-PPS-feasible strict-`h4` rollout policy (`L4_w32_leaf_h4`, `216.6` pieces/100L) is ~34 pieces weaker than `wide_v2_48_net`, policy-strength mismatch caps the net real-game gain too close to zero to justify `+12.4 ms/lock`.
