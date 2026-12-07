# WP2 Completion Report — #4: Bounded Exact Endgame Certification

**Date:** 2026-12-07  
**Status:** Mechanism gate completed — **STOP / DEFER performance branch** (DigKiwi's current `solve_endgame_ds` is already **98.25% exact-optimal** on certified BC-4 endgames; only `0.024 pcs/game` residual). Retain exact IDA* certifier as a reusable verification/labeling tool.

---

## 1. Hypothesis Tested & Closest Previous Experiment

- **Hypothesis:** Heuristic endgame pruning in DigKiwi's current `solve_endgame_ds` misses executable lower-lock finishes often enough to matter for breaking `<= 161`, and a bounded exact solver can recover them at acceptable CPU cost.
- **Closest previous experiment:** Blockfish `e40fc7f3` `research/S37_REPORT.md` & `S38_REPORT.md` (terminal-priority B* increased finishing roots `93→100` on 64 states, but solved states stayed `29/64` and every shortest found path was unchanged; S38 regressed `+1.531` on 32 fresh pairs).

## 2. Exact Source / Model / Configuration Identities

- **Frozen control:** DigKiwi `22c5b7696ab1fdfb134e9d421eb37961bf095b59`, `models/spatial_bc4.txt` (`V5 64x32`, `has_mlp=true`), `beam.rs::solve_endgame_ds`. Zero modifications to `main` or any baseline file.
- **New exact certifier:** `blockfish-engine/examples/wp2_endgame.rs`.
- **Exactness contract:**
  - Iterative-deepening DFS (IDA*) with exact failed-budget transposition table `(FastBoard, held, q_cursor, rem_g) -> max_failed_budget`.
  - Uses **only** the proven exact lower bound `rem_budget >= rem_g` (since tetrominoes are 4-connected and adjacent garbage rows have distinct single holes, `ds_cleared <= 1` per lock).
  - Heuristic ordering (`ds>0`, `lines>0`, `blocks_over_h1`, `rows`) is used strictly for **move ordering**, never pruning.
  - Strictly respects the known-information boundary (`hold` + visible `queue`); returns `UNKNOWN` on unknown future or node-budget exhaustion (`400k` nodes), never falsely claiming impossibility.
  - Every certified shortest path is labeled **relative to Guideline 90° SRS `FastPlaceGen`** and independently replayed on a cloned `block-stacker::Stacker`.

## 3. Mechanism Gate Results

### 3.1 Part A: 168-Piece PB Replay (`seed 102015`, steps 157–168)

| Step | `rem_g` | Exact IDA* Result | Nodes / Time | DigKiwi Actual | Pieces Saved |
|---:|---:|---|---:|---:|---:|
| 157–160 | 6 | `UNKNOWN` (no solution in `<=7` known) | 28–196 / 0.6–2.3ms | 12–9 | — |
| 161 | 5 | `UNKNOWN` (hit unknown future, `checked<=6`) | 6,237 / 65.0ms | 8 | — |
| 162 | 4 | `UNKNOWN` (hit unknown future, `checked<=6`) | 204,414 / 2128.8ms | 7 | — |
| **163** | **4** | **`EXACT L* = 6`** (`Stacker=OK`) | 127 / 1.7ms | **6** | **+0** |
| **164** | **4** | **`EXACT L* = 5`** (`Stacker=OK`) | 4 / 0.2ms | **5** | **+0** |
| **165** | **4** | **`EXACT L* = 4`** (`Stacker=OK`) | 3 / 0.1ms | **4** | **+0** |
| **166** | **3** | **`EXACT L* = 3`** (`Stacker=OK`) | 2 / 0.1ms | **3** | **+0** |
| **167** | **2** | **`EXACT L* = 2`** (`Stacker=OK`) | 1 / 0.0ms | **2** | **+0** |
| **168** | **1** | **`EXACT L* = 1`** (`Stacker=OK`) | 0 / 0.0ms | **1** | **+0** |

DigKiwi's current endgame solver is **6/6 (100%) exact-optimal** on the 168-piece PB endgame.

### 3.2 Part B: Untouched BC-4 Endgame Cohort (`seeds 240001..=240060`, `rem_g ∈ {2, 3, 4, 5}`, `rem_g == g_rows`)

- **Games reached endgame:** `42 / 60`
- **Total endgame states tested:** `168`
- **Certified exact optimal (`Certified_Optimal`, 100% Stacker-verified):** `57`
- **Unknown (outside known piece horizon or 400k node cap):** `111`
- **DigKiwi `solve_endgame_ds` already exact-optimal (`Equal_Optimal`):** **`56 / 57` (98.25%)**
- **DigKiwi failed where exact solved:** **`0 / 57`**
- **Shorter executable path found (`Shorter_Than_DigKiwi`):** **`1 / 57` (1.75%)**
  - **Verified Witness:** `seed=240029, rem_g=2` — Exact IDA* found **`L* = 5`** (`647.8ms, 72,910 nodes`, `Stacker=OK`) vs DigKiwi `solve_endgame_ds` taking **`6`** pieces (**+1 piece saved**).
- **Expected savings per game:** `1 / 42 = +0.024 pieces/game`.

## 4. Decision

- **STOP / DEFER `#4` as a performance-improvement branch.** This provides strong certified negative/saturation evidence: `solve_endgame_ds` is already **98.25% exact-optimal** on known-horizon BC-4 endgames (and 100% on the 168-piece PB). Closing the 7+ piece gap from `168` to `<= 161` will not come from exact endgame search.
- Retain `blockfish-engine/examples/wp2_endgame.rs` as a reusable exact verification and label-certification tool.
- Proceed immediately to **WP3 (#3: Current-Pipeline Setup-Action Loss Diagnostic)** to diagnose midgame/pre-endgame regret.
