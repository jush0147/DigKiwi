# Neon Direction B2 Minimal Falsifiable Experiment Report: Cross-Step Subgraph & Transition Reuse Under True 9/3 Continuous Refill

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Code:** `blockfish-engine/examples/wp_dir_b2_cross_step_reuse.rs`
- **Data:** `research/dir_b_graph/dir_b2_cross_step_results.csv`, `research/dir_b_graph/dir_b2_cross_step.log`, `research/dir_b_graph/SHA256SUMS.txt`
- **Total Cost:** `34.62 s` Thread CPU (`0.0096 CPU-h`), `35.90 s` Wall, Peak RSS `409,196 KiB`
- **Verdict:** **FALSIFIED / STOP** — Cross-step persistent transition-graph reuse (`B_CrossStep`) is **slower (`0.78× – 0.87×`)** than persistent multi-exit DP TT + Direction-A geometry cache (`M2`) across all 3 rolling continuous-refill regimes (even on `refill_n == 0` turns!) and bloats cache memory to `303.5 MiB` at `z = 2`.

---

## 1. Experimental Setup (Real Official Jstris 9/3 Continuous Refill)

- **Trajectories:** 12 real Official Jstris 100L Cheese Race midgame trajectories from `research/p1_shared/panel_v1_dev24.jsonl` (reconstructed via exact `prefix_inputs` on `block_stacker::Stacker` with TRUE §2.1 9/3 continuous refill), advancing `T = 12` consecutive turns per trajectory (**144 consecutive real turns per regime × 3 regimes = 432 turns total**).
- **Regimes:** Rolling horizons `S1_roll_d2_z1` (`d=2, z=1`), `S2_roll_d2_z2` (`d=2, z=2`), `S3_roll_d3_z1` (`d=3, z=1`), maximizing single objective `F_1 = -V_BC4(exit)` (frozen `models/spatial_bc4.txt`).
- **Three Apples-to-Apples Methods (`0 / 432` Value/Action Mismatches):**
  - **`M1_FreshDP`:** Per-turn fresh multi-exit DP + TT (zero cross-turn persistence).
  - **`M2_PersistTT_GeomA`:** Strong baseline with cross-turn persistent full multi-exit DP value TT `(FastBoard, hold, rem_q_packed, rem_d, z_rem, rem_g, bag_mask)` + persistent Direction-A factored single-piece geometry cache `(piece, g_vis, top_hole, cap_rows)`.
  - **`B_CrossStep`:** Persistent cross-turn transition graph `(FastBoard, piece) -> Vec<CachedEdge>` (caching post-`place_and_sift` child boards + `ds`, independent of `hold`, `qc`, `rem_d`, `z_rem`, `rem_g`) + value TT + factored geometry cache.

---

## 2. Quantitative Results (`0 / 432` Mismatches)

| Regime (144 Real 9/3 Turns) | Feas | `r=0` / `r>0` Turns | `M1` (ms) | `M2` (ms) | `B` (ms) | `B / M1` | `B / M2` | `r=0` (`B/M2`) | `r>0` (`B/M2`) | `M2` TT Hit | `B` Trans Hit | `B` Max Cache (MiB) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `S1_roll_d2_z1` | 81 | `93 / 39` | 222.4 | **199.9** | 234.2 | 0.95× | **0.85×** | 0.87× | 0.81× | 11.7% | 16.5% | 7.9 |
| `S2_roll_d2_z2` | 119 | `98 / 34` | 10,106.8 | **10,105.0** | 12,877.1 | 0.78× | **0.78×** | 0.80× | 0.73× | 18.4% | 13.8% | **303.5** |
| `S3_roll_d3_z1` | 48 | `98 / 34` | 312.4 | **261.4** | 299.6 | 1.04× | **0.87×** | 0.89× | 0.85× | 14.6% | 25.2% | 9.7 |

---

## 3. Root-Cause Diagnosis & Stop Decision

1. **Why `B_CrossStep` Loses Even on `refill_n == 0` Turns (`70%–74%` of Turns):**
   - **Low cross-step transition reuse (`13.8% – 25.2%`):** After locking `a_t*`, the newly deepened rolling frontier (`rem_d` + newly revealed queue pieces) consists of `75% – 86%` unseen `(FastBoard, piece)` states.
   - **Memory / cache-locality penalty dominates bitboard recomputation:** `FastBoard::place_and_sift` is a ~20 ns stack-only bitboard op; allocating, hashing, and cloning `Vec<CachedEdge>` (`~1.5 KiB` per `(FastBoard, piece)` entry, reaching **`303.5 MiB`** at `z = 2` and `409 MiB` Peak RSS) destroys L2/L3 cache locality and costs MORE than recomputing `place_and_sift` inline.
2. **Real Continuous-Refill Invalidation (`refill_n > 0` on `26%–30%` of Turns):**
   - Whenever real 9/3 refill pushes new garbage row(s) below the board, `FastBoard` shifts up by `+refill_n`, causing 0% direct board-state reuse and worsening `B / M2` further (`0.73× – 0.85×`).
   - Even `M2_PersistTT_GeomA` drops to `1.00×` vs `M1_FreshDP` at `z = 2` (`10,105.0 ms` vs `10,106.8 ms`) because cross-turn `PersistDpKey` table bloat offsets its `18.4%` TT hit rate.
3. **Final Closure of Direction B (Honest Boundary):**
   - **Retained narrow finding (B1, `55e6fa0`):** A flat, ephemeral, single-turn post-order `Vec<DagNode>` achieves **`1.49× – 1.72×`** over `M2` (`3.33× – 4.86×` over `M1`) ONLY when the **same root** is evaluated under **`M >= 2..4` genuinely distinct terminal objectives** at `z ∈ {1, 2}` (where graph size stays `<= 0.5 MiB` and zero `HashMap` lookups occur during re-evaluation).
   - **Stopped direction (B2):** **STOP** cross-step persistent transition-graph compilation/caching for online single-objective rolling play. Do NOT expand to deeper `z` or integrate cross-step graph caches into `BC-4`.
