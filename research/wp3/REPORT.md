# WP3 Completion Report — #3: Current-DigKiwi Pipeline Setup-Action Loss Diagnostic

**Date:** 2026-12-07  
**Status:** Diagnostic completed — **STOP / DEFER root-proposal / prescreen rewrite (#3 falsified)**; advance to **WP4B (#6: Representation & Input-Aliasing Audit)** focused on Top-3 final-evaluator ranking errors (`O-piece` and `Open-h1 DS==0` setups).

---

## 1. Hypothesis Tested & Closest Previous Experiment

- **Hypothesis:** Valuable zero-DS setup actions are lost at a specific pre-PIMC filtering stage in current DigKiwi (Stage-1 `beam_width=80, max_per_root=16` or Stage-2 `root_pimc_margin=500`), rather than merely being misranked by the final PIMC evaluator.
- **Closest previous experiment:** Blockfish S24/S25 (`ROOT_SEARCH_REPORT.md`: 32 paired games, `196.22` baseline vs `199.16` full-root scout/halving) and 195-game expert audit (`SO-ISMCTS` top-10 recall `98.01%` overall, `95.70%` zero-DS). Those did not measure the exact current DigKiwi Stage-1 → Stage-2 → Stage-3 PIMC pipeline.

## 2. Exact Source / Model / Configuration Identities

- **Frozen control:** DigKiwi `22c5b7696ab1fdfb134e9d421eb37961bf095b59`, `models/spatial_bc4.txt` (`V5 64x32`, `has_mlp=true`). Zero modifications to `main` or `beam.rs`.
- **Diagnostic harness:** `blockfish-engine/examples/wp3_cand_loss.rs`.
- **Pipeline stages instrumented:**
  - Stage 0: `FastPlaceGen` legal Guideline 90° SRS root enumeration.
  - Stage 1: Exact `beam_width=80, max_per_root=16, bag_det_extend=true, simulate_cheese_spawn=true` survival (`last_top_candidates` top-10).
  - Stage 2: Exact `s1_sc - best_s1 <= 500` margin filter.
  - Stage 3: Full pinned DigKiwi PIMC (`w=16, h=8, b=28, cvar=25`) Top-3 and Top-1 ranking.

## 3. Diagnostic Results

### 3.1 Cohort A: External World-Record Bot Games (Legal Jstris Rules: `out_1` 162 pcs & `out_2` 167 pcs)

#### Full 328 Guideline-Reachable Moves (Stage 1 & Stage 2 Survival)

| Stratum | `n` | Stage-1 Top-10 Survival | Stage-2 `margin=500` Survival |
|---|---:|---:|---:|
| **ALL MOVES** | **328** | **99.4% (326)** | **99.4% (326)** |
| `DS > 0` (downstack) | 199 | 100.0% (199) | 100.0% (199) |
| `DS == 0` (setup) | 129 | 98.4% (127) | 98.4% (127) |
| `Open-h1 DS==0` setup | 82 | 97.6% (80) | 97.6% (80) |
| `O-piece` placement | 47 | 100.0% (47) | 100.0% (47) |
| `Blocked h1` (`bo > 0`) | 49 | 100.0% (49) | 100.0% (49) |
| Late-game (`rem_g <= 10`) | 28 | 96.4% (27) | 96.4% (27) |

- Only **2 / 328** moves dropped outside Stage-1 top-10 (`out_2 step=45` and `out_2 step=159`); **0 / 328** moves were dropped by the Stage-2 `margin=500` filter.

#### Stage-3 Full PIMC Ranking Audit (`out_1` 162-piece external WR bot game, `stride=3`, `n=54`, `278.3s`)

| Stratum | `n` | S1 Top-10 | S2 `margin=500` | **S3 PIMC Top-3** | **S3 PIMC Top-1** |
|---|---:|---:|---:|---:|---:|
| **ALL MOVES** | **54** | 100.0% (54) | 100.0% (54) | **100.0% (54)** | **85.2% (46)** |
| `DS > 0` (downstack) | 34 | 100.0% (34) | 100.0% (34) | 100.0% (34) | 85.3% (29) |
| `DS == 0` (setup) | 20 | 100.0% (20) | 100.0% (20) | 100.0% (20) | 85.0% (17) |
| **`Open-h1 DS==0` setup** | **11** | 100.0% (11) | 100.0% (11) | **100.0% (11)** | **72.7% (8)** |
| **`O-piece` placement** | **6** | 100.0% (6) | 100.0% (6) | **100.0% (6)** | **50.0% (3)** |
| `Blocked h1` (`bo > 0`) | 9 | 100.0% (9) | 100.0% (9) | 100.0% (9) | 100.0% (9) |
| Late-game (`rem_g <= 10`) | 5 | 100.0% (5) | 100.0% (5) | 100.0% (5) | 80.0% (4) |

Every single disagreement (`8 / 54`) between DigKiwi and the 162-piece external WR bot was already inside **PIMC Top-3** (`100.0%` Top-3 recall), with the sharpest Top-1 drop on **`O-piece` placements (`50.0%`)** and **`Open-h1 DS==0` setups (`72.7%`)**.

### 3.2 Cohort B: Naturally Occurring Untouched BC-4 States (`rem_g = 10`, Paired `M=32` CRN Legal Continuations)

Across `14` evaluated natural BC-4 states (`seeds 250002–250029`, two runs):
- **Stage-2 SURVIVED alternatives** (already inside PIMC, not ranked #1) beat the PIMC winner by `> 0.5` pieces in **7 / 14 states (50.0%)**, with mean improvement **`-4.23` pieces** (up to `-16.53` pieces on `seed=250012` and `-9.94` on `seed=250015`).
- **Stage-1 DROPPED alternatives** beat the best Stage-2 survived candidate in only **2 / 14 states (14.3%)** (`seed=250013` and `seed=250029`).

## 4. Decision & Selection of WP4B (#6)

- **STOP / DEFER #3 (root-proposal / prescreen rewrite):** Pre-PIMC proposal loss is negligible (`99.4%` Stage-1/2 survival; `100%` Top-3 PIMC survival on external WR bot moves; `0` margin drops).
- **Advance to WP4B (#6: Missing Input / Representation & Deployment-Site Audit):** The dominant error is **final evaluator / PIMC ranking within Top-3 surviving candidates**, sharply concentrated in `O-piece` placements (`50%` Top-1) and `Open-h1 DS==0` setups (`72.7%` Top-1). Next, audit whether BC-4's `extract_spatial_features_ex` drops legally visible deeper garbage holes (`h3..h9`) and whether input aliasing explains these Top-3 ranking errors.
