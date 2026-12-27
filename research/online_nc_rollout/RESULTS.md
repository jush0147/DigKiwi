# Online Non-Clairvoyant Fast-Policy Rollout Reranker (ONCR) — Results

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/online-nc-rollout`
- **Baseline**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Frozen Pre-Blind Commit**: `4b4f0d173b33597376a86d383e3c66adb28f6810`

## 1. Non-Clairvoyant Policy Ladder (32 Calibration Games, Infinite-Garbage 100L)
| Policy | Overflows | Pieces/100L | μs/step | Observation |
|---|---:|---:|---:|---|
| `L4_w32_flux_only` (strict `h4`) | 0/32 | 224.75 | 224.3 | Pure flux, strict 4 holes |
| `L4_w32_leaf_h4` (strict `h4`) | 0/32 | 216.62 | 396.1 | Best fast strict-`h4` rollout policy |
| `L4_w32_net16_h4` (strict `h4`) | 0/32 | 221.84 | 794.2 | Calling `net.bin` on `h4` hurts `+5.22` pieces (OOD `NONE` hole penalty) |
| `L6_w128_net32_h4` (strict `h4`) | 0/32 | 201.81 | 2983.7 | Strict `h4` loses `+13.90` pieces vs `h10` |
| `L6_w128_net32_h10` (oracle `h10`) | 0/32 | 187.91 | 3022.4 | Reproduces #188 baseline (`188.16`) |

## 2. Offline Close-Move Diagnostic Audit (`N = 100` Close Decisions, `diag_100.jsonl`)
- Disjoint CRN future sets: Eval Oracle (`K = 48`, `T = 16`, split 24+24) vs Online Rollout (`K = 32..48`, `T = 8..12`).
- **Key finding**: Pure model-free `dd` (`D_8`, lines dug in 8 legal non-clairvoyant steps) correlates much more strongly with the strong `H10+net` Eval Oracle than terminal-`net`-settled `dv`:
  - `R5_d4w32_T8_K32` (`56.5 ms` 4-core): `r(dd, H10) = +0.3526` vs `r(dv, H10) = +0.2651` (Oracle split-half `r = +0.2543`).
  - `R6_d5w32_T8_K32` (`74.7 ms` 4-core): `r(dd, H10) = +0.3710`, 5-fold OOF gain **`+0.0138 [+0.0023, +0.0267]`** rows/dec.
  - On `R5` (`dd > 0.15`), gains hold on **both** `same_dug` (`n = 51`: **`+0.0174 [+0.0019, +0.0367]`**) and `diff_dug` (`n = 49`: `+0.0087`), ruling out a naive "dig now" bias.
  - Smooth plateau for `R5` at `max_gap = 100`, `th_dd ∈ [0.05, 0.20]`: `+0.0125` to `+0.0142` rows/dec on `H10+net` (`+0.0229` to `+0.0271` on strict `H4+leaf`), predicting `~ -1.2` pieces/100L.

## 3. Frozen 48-Game Paired 100L Blind Benchmark (`blind_48.jsonl`)
- **Specification**: `oncr_r5` (`KITE_ONCR=1`: `rem > 18`, `gap_milli < 100`, `K = 32` stratified CRN futures, `T = 8` steps, `d=4, w=32` pure `leaf` strict `h4`, flip iff `mean_d1 - mean_d0 > 0.15`) vs exact `origin/main` `wide_v2_48_net` (`stock`), on 48 fresh OS-random seeds (`blind_seeds_48.txt`). All 48 pairs finished (`0` topouts).

| Metric | `stock` (`wide_v2_48_net`) | `oncr_r5` | Delta (`oncr_r5 - stock`) |
|---|---:|---:|---:|
| **Mean pieces / 100L** | **183.146** | **181.938** | **`-1.208 ± 0.806`** |
| **95% Bootstrap CI** | — | — | **`[-2.812, +0.292]`** (`perm p = 0.1500`) |
| **Median / Min / Max** | 183 / 174 / 194 | 182 / 172 / 193 | `-1` median |
| **W / T / L** | — | — | **20W / 12T / 16L** (55.6% non-tie wins) |
| **Games `<= 175` / `<= 180`** | 3 / 13 | 6 / 19 | `+3` / `+6` |
| **Mid-game mean latency** | 86.22 ms | 99.42 ms | `+13.20 ms/lock` |
| **Full-game mean latency** | 93.03 ms | 104.52 ms | `+11.49 ms/lock` |
| **Mid-game `>250ms` spikes** | **0 / 7,796 (0.000%)** | **0 / 7,730 (0.000%)** | **0** (`max_mid = 248.3 ms`) |
| **ONCR triggers / flips** | — | 37.1 / 5.8 per game | 23.1% mid-locks / 3.21% all locks |

## 4. Conclusion & Next Step
- **Status**: Strong **directional positive evidence** (`-1.208 ± 0.806`, matching the pre-blind `-1.2` prediction) with **zero mid-game 4-PPS violations (`0 / 7,730 >250ms`)**, but **underpowered at `N = 48`** (`95% CI [-2.812, +0.292]` straddles 0).
- Combined with #233 (`eg_w48_h12`, `-8.62 ms/lock` and `0.000%` endgame `>250ms`), `eg_w48_h12 + oncr_r5` is projected to run at `~96 ms/lock` with **`0.000%` full-game `>250ms`**.
- **Recommended next verification**: A dedicated `N = 192` paired blind confirmation run (expected `SE ≈ ±0.40` pieces) to decisively confirm or refute the `-1.2` piece gain.
