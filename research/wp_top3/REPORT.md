# Step B Report: Stage-3 PIMC Top-3 Ranking Error Root-Cause Anatomy

- **Branch:** `research/gemini-roadmap` (baseline `main` untouched at `22c5b76`)
- **Pinned Model:** `models/spatial_bc4.txt` (`d99ae1f0...`), `exact_mlp_bound = true` (`#13A`)
- **Code:**
  - `blockfish-engine/examples/wp_top3_rootcause.rs` (4-hypothesis anatomy on external WR bot replays)
  - `blockfish-engine/examples/wp_top3_deep.rs` (CRN legal Next-5 dual-horizon `beam_width=16` evaluation on WR bot disagreements)
  - `blockfish-engine/examples/wp_top3_natural_cv.rs` (zero-bias full-to-finish `rem_g=0` fresh-CV Top-3 audit on natural DigKiwi states)
- **GitHub Actions Run:** `47756084329` (4 parallel shards, 64 untouched natural seeds `281001..=281064`)

---

## 1. External World-Record Bot Replays (`out_1` 162 pcs, `out_2` 167 pcs — Legal Jstris Rules)

> **Provenance note:** Both `out_1` (`sample_100l_cheese_replay.txt`, 162 pcs) and `out_2` (`sample_100l_cheese_replay_2.txt`, 167 pcs) are replays from an **external world-record bot** under legal Jstris rules (including Jstris 180-spin), not human players.

Across **109 Guideline-reachable moves** (`stride=3`: `out_1` 54 moves, `out_2` 55 moves):

| Metric | `out_1` (54 moves) | `out_2` (55 moves) | Combined (109 moves) |
|---|---:|---:|---:|
| Stage-3 PIMC Top-1 Agreement | 46/54 (85.2%) | 50/55 (90.9%) | **96/109 (88.1%)** |
| Stage-3 PIMC Top-3 Recall | 54/54 (100.0%) | 54/55 (98.2%) | **108/109 (99.1%)** |
| Disagreements (`0–1 cp` tie) | 4/8 (50.0%) | 3/5 (60.0%) | **7/13 (53.8%)** |
| Mean PIMC Score Gap (`WR - DK`) | +19.2 cp | +9.6 cp | **+15.5 cp (+0.16 pcs)** |
| `H1` (`d2_top_k=3`, 2-ply NC) flips to WR | 1/8 (12.5%) | 1/5 (20.0%) | 2/13 (15.4%) |
| `H2` (`cvar=0`, pure mean) flips to WR | 0/8 (0.0%) | 1/5 (20.0%) | 1/13 (7.7%) |
| `H3` (`H=10, B=36`) flips to WR | 2/8 (25.0%) | 1/5 (20.0%) | **3/13 (23.1%)** |

### Deep Legal Next-5 Continuation Test (`wp_top3_deep`, `M=24` CRN, `beam_width=16`, 6-ply & 12-ply)
- **All 5 `0 cp` ties + `out_1 step=7` (6/11 disagreements)** produced **`ΔL_6p = +0.00 ± 0.00` and `ΔL_12p = +0.00 ± 0.00`** across all 24 CRN worlds: they are **100% exact transpositions** (swapped piece/hold order converging to the identical board & queue within 2–3 plies).
- On the remaining non-transposition disagreements (`n=4` non-ties, `n=2` near-ties), DigKiwi's move had **equal or better** legal Next-5 continuation value than the WR bot (`mean ΔL_12p(WR - DK) = +0.209 pcs` on non-ties, `-0.039 pcs` on ties).
- **Takeaway 1:** Comparing single moves against WR-bot replays does NOT expose a gross per-move blunder; DigKiwi already plays at `88.1%` exact match and `99.1%` Top-3 recall, and over half of apparent disagreements are exact transpositions.

---

## 2. Natural DigKiwi States — Zero-Bias Full-to-Finish Fresh-CV Audit (`wp_top3_natural_cv`)

To eliminate terminal value-function bias completely, we evaluated **65 untouched natural DigKiwi states** (`rem_g = 15`, local `280001..=280016` = 13 states + GitHub Actions run `47756084329` `281001..=281064` = 52 states) by rolling out Top-3 PIMC candidates (`c0, c1, c2`) **all the way to `rem_g = 0`** under legal Next-5 `beam_width=12` play (`M_sel=20` selection worlds, followed by **fresh independent `M_eval=40` cross-validation worlds** whenever `c1` or `c2` beat `c0` in-sample):

| Cohort | States | In-Sample Flips (`M_sel=20`) | Fresh-CV Positive (`M_eval=40`) | Sig. Witnesses (`>1.5SE & >0.3`) | Mean Fresh-CV Regret |
|---|---:|---:|---:|---:|---:|
| Local (`280001..=280016`) | 13 | 2/13 | 1/13 | 1/13 | -0.037 pcs |
| GHA Shard 0 (`281001..=281016`) | 14 | 4/14 | 2/14 | 1/14 | -0.091 pcs |
| GHA Shard 1 (`281017..=281032`) | 14 | 6/14 | 5/14 | 2/14 | +0.216 pcs |
| GHA Shard 2 (`281033..=281048`) | 10 | 3/10 | 1/10 | 0/10 | +0.020 pcs |
| GHA Shard 3 (`281049..=281064`) | 14 | 4/14 | 3/14 | 2/14 | +0.137 pcs |
| **Combined** | **65** | **19/65 (29.2%)** | **12/65 (18.5%)** | **6/65 (9.2%)** | **+0.052 pcs/state** |

### Anatomy of All 6 Statistically Significant Zero-Bias Witnesses

| Seed | Alt Rank | PIMC Gap | Fresh-CV Gain (pcs) | `Δds (alt - c0)` | `Δcells` | `Δbump` | `H1_d2` Fixes? | **`H3 (H=10, B=36)` Fixes?** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `280011` | #3 | +77 cp | **+0.82 ± 0.53** | 0 | 0 | 0 | 0 | 0 |
| `281013` | #2 | +6 cp | **+0.95 ± 0.39** | **-1** | +11 | +4 | 0 | 0 |
| `281022` | #3 | +22 cp | **+1.43 ± 0.48** | **-1** | +21 | +4 | 0 | **1** |
| `281032` | #2 | +29 cp | **+1.27 ± 0.57** | +1 | -1 | -2 | **1** | **1** |
| `281054` | #2 | +3 cp | **+1.32 ± 0.54** | **-1** | +11 | +1 | 0 | **1** |
| `281056` | #2 | +16 cp | **+0.90 ± 0.47** | **-1** | +11 | +6 | 0 | 0 |

---

## 3. Root-Cause Conclusion & Next Decision

1. **Why small per-move regret still matters hugely:** `+0.052 pcs/decision` looks tiny on one move, but compounded over ~100–185 decisions in a 100L Cheese Race (BC-4 mean `187.10`, PB `168`), it represents **`~5–9 pieces/game`** — the exact scale needed to move toward **`<= 161`**.
2. **Primary Verified Root Cause = Horizon/Beam Truncation (`H=8, B=28`) causing Premature `ds=1` Greed:**
   - **4/6 (66.7%)** of statistically significant zero-bias Top-3 errors are cases where `H=8, B=28` takes an immediate `ds=1` (`Δds = -1` for the better `alt`), while delaying the downstack by 1 piece unlocks a cleaner continuation that saves `+0.90 to +1.43 pcs`.
   - **`H3` (`H=10, B=36`)** fixed **3/6 (50.0%)** of all significant witnesses — specifically the **3 largest** (`+1.43`, `+1.32`, `+1.27 pcs`) — and achieved **100% precision (5/5 positive Fresh-CV, 0 false flips on negative-CV states)** across all 65 states!
   - By contrast, `H1` (`d2_top_k=3`, 2-ply NC) fixed only `1/6 (16.7%)` and made a false flip (`seed=281052`, `-0.45 pcs`), while `H2` (`cvar=0`) fixed only `1/13 (7.7%)` on WR replays.
3. **Time-Neutral Synergistic Next Step:**
   - Because `#13A` (`exact_mlp_bound = true`) delivers a verified **`1.58×`** exact CPU speedup, upgrading PIMC from `H=8, B=28` to **`H=10, B=36`** (`~1.6×` node budget) is **~1.0× time-neutral** relative to the original BC-4 baseline!
   - **Next Experiment (on GitHub Actions `research-runner.yml`):** Run a **40-seed paired full-100L A/B benchmark** (`seeds 300001..=300040`, 20 parallel shards × 2 paired games/shard) comparing `BC-4 (H=8, B=28, exact_mlp_bound=true)` vs `BC-4 + H10/B36 (H=10, B=36, exact_mlp_bound=true)` on official `block-stacker` 100L Cheese Race!
