# #13A Completion Report — CPU Hot-Spot Profile & Exact Tight-Bound (`w3`/`ReLU6`) MLP Skipping

**Date:** 2026-12-07  
**Status:** Mechanism gate **PASSED (`0/160` mismatches, `71.3%` MLP skipped, `1.62×` true end-to-end speedup)** — **PROMOTE** as an exact, decision-preserving pure-CPU optimization candidate (keep `main` frozen until full-game bit-exact verification on `beam.rs` is completed).

---

## 1. Hypothesis Tested & Closest Previous Experiment

- **Hypothesis:** Using the exact mathematical residual bound of BC-4's saturated MLP (`V = lin + r`, `r = mlp / (1 + |mlp|/5)`), we can skip MLP evaluations for children whose conservative lower bound `lin + r_min` strictly exceeds the current top-`B` beam cutoff, achieving a true end-to-end speedup with **zero policy change**.
- **Closest previous experiment:** Blockfish `k56` two-stage fixed-k linear→MLP filter (`RESEARCH_LOG.md` L521–558: `1.49×` speedup on 5 seeds, but **lossy** — changed individual outcomes `seed101 +4`, `seed104 -4`).

## 2. Key Mathematical Refinement Beyond the Generic `[-5, +5]` Bound

1. The roadmap's generic closed-interval bound `r ∈ [-5.0, +5.0]` (`-501 cp`) is sound but **too loose** in practice: on `H=8, B=28` beams it only skips **`23.4%`** of MLP evaluations.
2. However, inspecting `spatial_val.rs` L1383–1391 reveals that the second hidden layer uses **`ReLU6`** (`a2.min(6.0) ∈ [0.0, 6.0]`):
   $$\text{mlp}_{\min} = b_3 + 6 \sum_{k:\, w_{3,k} < 0} w_{3,k}, \qquad \text{mlp}_{\max} = b_3 + 6 \sum_{k:\, w_{3,k} > 0} w_{3,k}$$
   $$r_{\min} = \frac{\text{mlp}_{\min}}{1 + |\text{mlp}_{\min}| / 5}, \qquad r_{\max} = \frac{\text{mlp}_{\max}}{1 + |\text{mlp}_{\max}| / 5}$$
3. For frozen `models/spatial_bc4.txt` (`SHA-256: d99ae1f0...`), this yields a **100% mathematically exact** residual interval:
   $$r \in [-2.3604,\, +1.7571]\text{ pieces} \quad (\text{conservative shift } = -239\text{ cp, including }-2\text{ cp rounding margin})$$
   — **2.1× tighter** than `[-5.0, +5.0]`! (Empirical `max |r|` observed across 12,420 child boards was `2.0557`.)

## 3. Benchmark Results (`blockfish-engine/examples/wp13a_exact_bound.rs`, 20 Untouched Midgame States `270001..=270020`)

### 3.1 Exact CPU Hot-Spot Profile (`12,420` Real Child Evaluations, `needs_pe=false`)

| Stage | Time (ms) | Share |
|---|---:|---:|
| `FastPlaceGen` (move enumeration) | 2.20 | 4.3% |
| `place_and_sift` | 1.11 | 2.2% |
| `extract_spatial_features_ex` | 12.61 | 24.5% |
| `predict_linear_extracted` (linear backbone) | 7.46 | 14.5% |
| **Pure `64×32` MLP marginal cost** | **28.03** | **54.5%** |

- **Amdahl's Law implication for `#13B`:** Non-MLP work (`45.5%`) bounds any pure-MLP optimization (quantization/SIMD/skipping) to at most `1 / 0.455 = 2.20×` total speedup — refuting the unmeasured `8–20×` deployed speedup claim unless feature extraction itself is also rewritten.

### 3.2 Exact Tight-Bound Skipping on `H=8, B=28` Beam (Single-Pass Feature Cache + Deterministic Tie-Break)

| Bound | Plies Verified | Exact Top-28 Mismatches | MLP Evaluations Skipped | End-to-End Wall Time | True Exact Speedup |
|---|---:|---:|---:|---:|---:|
| Baseline (full MLP) | 160 | — | 0.0% | `0.826s` | `1.00×` |
| Generic `[-5, +5]` (`-501 cp`, re-extract) | 160 | — | `23.4%` (`39,905 / 170,595`) | `0.959s` | `0.87×` |
| **Exact `w3/ReLU6` (`-239 cp`, single-pass)** | **160** | **`0 / 160` (100% exact!)** | **`71.3%` (`119,579 / 167,693`)** | **`0.510s`** | **`1.62×`** |

- Captures **>98% of the Amdahl ceiling** (`1 / (1 - 0.545 × 0.713) = 1.635×`) while outperforming the old lossy `k56` filter (`1.49×`) with **zero policy drift**.

### 3.3 Formal Engine Verification (`blockfish-engine/examples/verify_13a_engine.rs`, Opt-In `BeamConfig::exact_mlp_bound`)

1. **Paired Formal `FastAI::best_move` Test (34 strided moves across `seed 102015`, identical hardware & `BagTracker`):**
   - **Move & Rating Mismatches:** **`0 / 34`** (`100%` identical moves, inputs, and top-1 ratings).
   - **Full Candidate List Check:** `5 / 34` moves showed a `1 cp` (`0.01` piece) difference on a non-top-1 candidate (e.g. step 101 rank-2 `5803` vs `5802`), attributable solely to baseline `beam.rs` using `sort_unstable_by_key(|n| n.score)` on exact rank-28 score ties.
   - **Formal Engine End-to-End Wall Time:** `baseline = 162.26s` vs `exact_mlp_bound = 102.48s` → **`1.58×` true formal engine speedup**.
2. **Full 100L Formal Playout of Official 168-Piece PB (`seed 102015`, `exact_mlp_bound = true`):**
   - **`pieces = 168` (expected `168`), `exact_move_matches = 168 / 168`, `first_diff = None`**, completed in `525.08s` (vs baseline >600s timeout on this 2.3GHz Xeon VM).

## 4. Decision & Next Step

- **PROMOTE `#13A` (`exact_mlp_bound`):** Formal engine integration on `research/gemini-roadmap` passed full 168/168 move-for-move PB equivalence and delivered **`1.58×` true end-to-end pure-CPU speedup** (kept opt-in, default `false`, `main` untouched).
- Proceed to **Step B (`wp_top3_rootcause.rs`)** to dissect the root cause of Stage-3 PIMC Top-3 ranking disagreements (`H1` 2-ply strategy fusion vs `H2` CVaR vs `H3` `H=10` horizon vs `H4` physical leaf bias).
