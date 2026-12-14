# Neon Direction B Minimal Falsifiable Experiment Report: Parameterized Multi-Exit Search Graph

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b76`)
- **Reference:** `digkiwi_sixth_followup_directions_zh_TW.md` §5, §6.1, §8-B
- **Code:** `blockfish-engine/examples/wp_dir_b_multi_exit_graph.rs`
- **Data:** `research/dir_b_graph/dir_b_dev12_z1_z2_results.csv`, `research/dir_b_graph/dir_b_dev12_z1_z2.log`, `research/dir_b_graph/SHA256SUMS.txt`
- **Total Experiment Cost:** `9.44 s` Thread CPU (`0.0026 CPU-h`), `9.56 s` Wall, Peak RSS `19,204 KiB`

---

## 1. Experimental Setup (Strict Adherence to §8-B Controls)

- **Panel:** All 12 natural Official Jstris 100L midgame entries from `research/p1_shared/panel_v1_dev24.jsonl` (`g_vis = 6`, `cap_h ∈ {1, 2, 3}`, non-empty Hold, `r_true ∈ [81, 97] >= 15` supply buffer).
- **Regimes Tested:**
  - `R1_d2_z1`: 2 digs, `z = 1`, known prefix (0 reveals)
  - `R2_d3_z1`: 3 digs, `z = 1`, known prefix (0 reveals)
  - `R3_d2_z2`: 2 digs, `z = 2`, known prefix (0 reveals) — `z = 2` scaling stress test
  - `R4_d3_z2`: 3 digs, `z = 2`, known prefix (0 reveals) — deeper `z = 2` stress test
  - `R5_d3_z1_1rev`: 3 digs, `z = 1`, **1 legal piece reveal `e_1`** after Lock 1 (exact alternating `MAX (lock 1) -> CHANCE E_{e_1} -> MAX (locks 2..4)`)
- **4 Genuinely Distinct Terminal Objectives (`F_1..F_4`, exact `i64` arithmetic):**
  - `F_1`: Real frozen `BC-4` spatial value `-V_BC4(exit)` (`models/spatial_bc4.txt`)
  - `F_2`: Clean flat exit (`-1000*cap_h - 100*cap_cells + 500*z_rem`)
  - `F_3`: Tight budget + I/T Hold synergy (`+10000*z_rem + 2000*(hold ∈ {I,T}) - 200*cap_h - 20*cap_cells`)
  - `F_4`: Uncovered next-hole readiness (`-5000*top_hole_cover - 200*bump + 1000*z_rem - 100*cap_h`)
- **Three Apples-to-Apples Methods (Same Exit Set, Same Legal `max/E`, Verified `0 / 240` Mismatches):**
  - **`M1` (`PersistentTT_PerQuery_DP`):** Standard top-down DP with full-state TT `(FastBoard, hold, qc, d_done, z_rem, rev_e1)` rebuilt per query `F_j`, NO cross-query geometry cache.
  - **`M2` (`PersistentTT + Direction-A Factored Geom Cache`):** Same DP + persistent single-piece factored geometry cache `(piece, g_vis, top_hole, cap_rows)` across queries `F_j` — **strictly isolates Direction A's geometry reuse from Direction B's shared graph**.
  - **`B` (`SharedMultiExitGraph`):** Builds the complete legal DAG ONCE (`T_build`), deduplicating control nodes and unique exit states, then evaluates each `F_j` (`T_eval(F_j)`) in a single flat reverse-topological pass with ZERO piece generation, ZERO `place_and_sift`, and ZERO `HashMap` lookups.

---

## 2. Main Quantitative Results (`0 / 240` Value/Action Mismatches)

| Regime | Feas | Root Flips (`F1..F4`) | Total Nodes | Total Exits (Max) | Max Graph (KiB) | `M=1` (`B/M2`) | `M=2` (`B/M2`) | `M=4` `M1` (ms) | `M=4` `M2` (ms) | `M=4` `B` (ms: build+eval4) | **`A`-Share (`M1/M2`)** | **`B`-Share (`M2/B`)** | **Combined (`M1/B`)** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `R1_d2_z1` | 7/12 | 3/7 | 599 | 287 (74) | 12.7 | 1.04× | 1.25× | 55.0 | 24.6 | **15.7** (`14.4+1.3`) | 2.24× | **1.57×** | 3.51× |
| `R2_d3_z1` | 3/12 | 2/3 | 56 | 18 (8) | 1.9 | 1.00× | 1.18× | 72.0 | 29.6 | **19.4** (`19.2+0.1`) | 2.43× | **1.53×** | 3.72× |
| `R3_d2_z2` | 10/12 | 5/10 | 18,286 | 10,195 (4,057) | 508.4 | 0.99× | 1.18× | 2,015.2 | 924.1 | **599.7** (`556.6+43.1`) | 2.18× | **1.54×** | 3.36× |
| `R4_d3_z2` | 6/12 | 2/6 | 7,481 | 2,594 (1,639) | 334.0 | 0.92× | 1.11× | 3,159.3 | 1,411.5 | **948.4** (`937.0+11.4`) | 2.24× | **1.49×** | 3.33× |
| `R5_d3_z1_1rev` | 3/12 | 2/3 | 265 | 74 (40) | 8.0 | 1.03× | 1.27× | 103.7 | 36.7 | **21.3** (`21.0+0.4`) | 2.83× | **1.72×** | 4.86× |

*(Also tested `R0_d3_z0`: `0/12` feasible due to natural `cap_h ∈ {1,2,3}`; `R_d6_z1_1rev`: `1/12` feasible, `B vs M1 = 3.75×`, `B vs M2 = 1.49×`.)*

---

## 3. Honest Scientific Decomposition & Stop/Scope Judgment

1. **Exact Attribution (Direction A vs Direction B vs Single-Query):**
   - **Single-query (`M = 1`):** `B / M2 = 0.92× – 1.04×`. Direction B does **NOT** compress single-query search space (at `R4_d3_z2` it adds `+8%` build overhead at `M = 1`).
   - **Geometry reuse (`M1 → M2`, belongs to A):** Delivers **`2.18× – 2.83×`** at `M = 4` (largest single factor).
   - **Parameterized multi-exit DAG (`M2 → B`, belongs to B):** Delivers a genuine, reproducible **additional `1.49× – 1.72×` amortized speedup** at `M = 4` (`1.11× – 1.27×` at `M = 2`), even when `F_1..F_4` genuinely flip the optimal root move (`5/10` on `R3_d2_z2`, `2/3` on `R5_d3_z1_1rev`) and even when `F_1` evaluates the full `BC-4` neural network on every unique exit. Re-evaluating an additional objective `F_j` on the frozen DAG costs only **`1% – 2%` of `T_build`** (`11.4 ms` for 4 objectives vs `937.0 ms` build on `R4_d3_z2`).
2. **Clear Scaling Boundary (Why NOT to Build Large Compiled Graphs):**
   - Moving from `z = 1` to `z = 2` multiplies exits by **13×–55×** (up to `4,057` exits / `508 KiB` on a single `d=2, z=2` entry) and build CPU by **39×–49×** (`46–78 ms/entry`).
   - Exhaustive unpruned multi-exit DAGs are **tractable and effective at `z ∈ {1, 2}` (`<= 0.5 MiB` per graph)**, but will explode at `z >= 3` or deep `9L`. Do **NOT** pursue large-scale graph compilation for deep `z`.
3. **Recommended Focused Follow-Up for Neon Direction B (Small, Falsifiable, `< 30 s` CPU):**
   - Measure **cross-step replanning subgraph reuse (`Step t → Step t+1`)** on `R3/R4/R5`: after choosing `a_1*` and observing legal reveal `e_1`, how much of Step `t+1`'s DAG is already present inside Step `t`'s DAG vs rebuilding from scratch? This directly tests whether Direction B's amortized gain applies to real **online 1-objective sequential play** (not just multi-objective same-root queries!).
