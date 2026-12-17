# WP4B Completion Report — #6: Isolated Deeper-Hole (`h4..h9`) Representation & Aliasing Audit

**Date:** 2026-12-07  
**Status:** Mechanism audit completed — **DEFER standalone `h5..h9` feature expansion** (exact bit-for-bit aliasing confirmed and 2 verified `+2.0 pcs` fresh-CV 1-ply witnesses found, but aggregate fresh-CV regret across 15 `g>=7` states is small `+0.107 pcs/decision` and `stack_cells`-normalized external WR bot `h5..h9` avoidance is non-significant).

---

## 1. Hypothesis Tested & Historical Overlap

- **Hypothesis:** BC-4's `extract_spatial_features_ex` drops legally visible deeper garbage holes (`h4` column and all of `h5..h9`), causing input aliasing that explains DigKiwi's Stage-3 PIMC Top-3 ranking errors (especially `O-piece` and `Open-h1 DS==0` setups identified in WP3).
- **Historical overlap:** Blockfish's Champion GPU ResNet (2D full-board CNN) already received the full board including `h5..h9` (`186.07` vs BC-4 `187.11`, paired `-1.04 pcs` on 500 seeds), though not isolated from architecture/training differences. Ordered-Next-5 leaf residuals were already tested and failed their gate (`RESEARCH_LOG.md` L479–507).

## 2. Exact Source / Model / Configuration Identities

- **Frozen control:** DigKiwi `22c5b7696ab1fdfb134e9d421eb37961bf095b59`, `models/spatial_bc4.txt` (`V5 64x32`, `has_mlp=true`), `blockfish-engine/src/ai/spatial_val.rs`.
- **Audit harness:** `blockfish-engine/examples/wp4b_hole_audit.rs`.

## 3. Audit Results

### 3.1 Part 1: Exact Feature-Aliasing Proof (`spatial_val.rs` L210–296)
- `extract_spatial_features_ex` encodes:
  - `h1`, `h2`: column one-hot + spatial windows + cover/fit features.
  - `h3`: column one-hot (`110..120`) + `h3_blocks` + `h3_extra_empty`.
  - `h4`: **only `h4_blocks` scalar** (`dense[44]`), **no column one-hot**.
  - **`h5..h9`: ZERO features (100% blind).**
- **Verified bit-for-bit aliasing:** Changing all 5 deeper visible holes (`h5..h9`) while holding `stack` and `h1..h4` fixed produces **bit-for-bit identical** active sparse indices (`50` bits), `90` dense floats, and `V_bc4 = 8177`.

### 3.2 Part 2: Visibility & `stack_cells`-Controlled External WR Bot Comparison (`out_1` 162 pcs & `out_2` 167 pcs, legal Jstris rules)
- **Legally visible prevalence:** `g >= 5` on **92.4% (304/329)** of moves; `g >= 7` on **70.5% (232/329)** of moves.
- **On 47 Stage-1 disagreements with `g >= 5`:**
  - Raw blocks over `h5..h9`: `WR_bot = 2.62` vs `BC-4 = 3.32` (`Δ = -0.70`, `WR < BC-4` in `19` vs `13` moves).
  - **Crucial `stack_cells` control:** `WR_bot` has fewer total stack cells overall (`10.00` vs `11.43`), so the **`h5..h9` share of stack** is only `0.262` vs `0.291` (`Δ = -0.029`, non-significant).
  - On `9` `O-piece` disagreements with `g >= 5`, `WR_bot` actually placed slightly *more* blocks over `h5..h9` (`2.78` vs `2.56`, `Δ = +0.22`).

### 3.3 Part 3: Controlled `(A, B)` `h5..h9`-Aliasing Counterfactual Regret (`15` untouched games `260001..=260015`, `g >= 7`)
- For each natural `g >= 7` state, constructed paired board `B` with **identical stack & `h1..h4`** (100% bit-aliased in BC-4) and mirrored legal `h5..h_g`.
- Selected `(best_a, best_b, best_blind)` on `M_sel = 32` CRN legal Next-5 continuations, then evaluated **unbiased cross-validated regret** on **`M_eval = 64` fresh independent worlds**:
  - Optimal action flips (`best_a != best_b`): `5 / 15` (`33.3%`).
  - In-sample mean regret: `+0.444 pcs/decision` (inflated by winner's curse).
  - **Fresh-CV mean regret:** **`+0.107 pcs/decision`** (2 strong verified witnesses: `seed=260003` `+2.016 pcs`, `seed=260008` `+2.211 pcs`; 10/15 states `0.000 pcs`; 2 noisy flips negative `-0.469`, `-2.406`).

## 4. Decision

- **DEFER standalone `h5..h9` feature retraining (#6):** While `h5..h9` blindness is a real mathematical blind spot with occasional `+2.0 pcs` 1-ply witnesses, its aggregate fresh-CV regret at `g >= 7` is small (`+0.107 pcs/decision`), it does not explain BC-4's `O-piece` Top-3 ranking weakness (`+0.22`), and inside `H=8` PIMC search, `h5..h8` already surface into `h1..h4` before leaf evaluation.
- **Strategic synthesis across WP0–WP4B:** Pre-PIMC proposal filtering (`99.4%` / `100%` Top-3), exact endgames (`98.25%` optimal), midgame budget-CDF switching (`<0.8%` ceiling), and `h5..h9` 1-ply aliasing (`+0.107 pcs`) are all bounded/secondary. The **primary remaining pure-CPU leverage** is:
  1. **#13A Exact Bound-Based MLP Evaluation Skipping** (profile CPU hot spots and test exact decision-preserving speedup using `V = lin + r, r ∈ [-5, +5]`, unlocking faster/deeper legal search or higher throughput for record hunting without changing policy);
  2. **WP4A (#2) Exact Local Exit Frontiers** or **PIMC Top-3 ranking / `stack_cells` (`NDS`) gap** (`WR_bot` keeps `10.00` vs BC-4 `11.43` stack cells on disagreements).
