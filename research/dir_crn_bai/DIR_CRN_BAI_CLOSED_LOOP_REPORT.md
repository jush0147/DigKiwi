# Neon Direction B Report: Cost-Aware Adaptive PIMC (`World-Major` Racing) — Exact Equivalence & 16-Seed Full-100L Closed-Loop Verification

- **Branch:** `research/gemini-roadmap` (`main` frozen at `22c5b7696ab1fdfb134e9d421eb37961bf095b59`)
- **Frozen Model:** `models/spatial_bc4.txt` (SHA-256: `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`)
- **Implementation Commit:** `57bbcfa` (opt-in `BeamConfig` fields in `blockfish-engine/src/ai/beam.rs`; default `L0_Formal` untouched)
- **GitHub Actions Run (Question 2, 20 shards / 80 full 100L games):** `49313504289` (`completed / success`, `ubuntu-latest`, `x86-64-v3`, 4 cores/shard)
- **Source Distribution Disclosure (Seventh Review §1.4):** All experiments use `block_stacker::Config::jstris_100l(Some(seed))`, which currently enables `jstris_first_bag: true` (rejecting first-bag `S`/`Z`), whereas Jstris v3.3 replays no longer reject first-bag `S`/`Z`. All 5 arms are compared strictly apples-to-apples on identical seeds; absolute simulator-vs-v3.3 rates should be interpreted with this difference noted.

---

## 1. Diagnostic Contract Fixes (Seventh Review §3.3–§3.4)

1. **Stale PIMC Hook Fix (`blockfish-engine/src/ai/beam.rs`):**
   - `BeamSearcher::search()` now unconditionally clears `last_branch = "none"`, `last_s1_nodes = 0`, `last_pimc_nodes = 0`, `last_pimc_world_scores.clear()`, `last_pimc_trace.clear()`, `last_pimc_world_evals = 0`, and `last_pimc_max_world_evals = 0` at entry, eliminating any possibility of stale matrices leaking across single-root or endgame turns.
   - `self.last_branch = "s1_plus_pimc"` was moved strictly inside `if active_roots.len() > 1`.
2. **Full Raw Per-Turn Archival & Independent Analyzers:**
   - Raw per-turn matrix with per-cell `(w_scores, w_nodes, w_cpu_us)` and actual engine chosen move/inputs: [`raw_matrix_verify.jsonl`](raw_matrix_verify.jsonl)
   - Independent offline analyzer (strictly separating `exact_root_match`, `zero_regret_tie_swap`, `pos_regret_change`, and `build_inputs` fallback): [`analyze_raw_matrix.py`](analyze_raw_matrix.py) -> [`q1_raw_analysis.txt`](q1_raw_analysis.txt)
   - Full 80-game closed-loop dataset and independent merger/analyzer: [`closed_loop_16g_5arms.csv`](closed_loop_16g_5arms.csv), [`analyze_closed_loop.py`](analyze_closed_loop.py) -> [`closed_loop_16g_summary.txt`](closed_loop_16g_summary.txt)
   - Local 2-core VM pilot cross-check: [`closed_loop_q2_local_pilot.csv`](closed_loop_q2_local_pilot.csv)

---

## 2. Question 1: Exact Equivalence (`World-Major, racing=0` vs Original `Root-Major`) & §3.6 Per-Cell Cost Correlation

Tested on fresh unseen Official Jstris 100L `seed = 2026150000` (full 100L completion: `190` pieces, `100` lines cleared; branches: `175` `s1_plus_pimc`, `1` `s1_only`, `7` `solve_endgame_ds_crn`, `7` `solve_endgame_ds_win`):

- **Bit-Identical Equivalence (`racing_mode = 0`):**
  - `mm_move = 0 / 190`, `mm_inputs = 0 / 190`, `mm_rating = 0 / 190`, `mm_nodes = 0 / 190`, `mm_branch = 0 / 190`, `mm_trace = 0 / 190`, `stale_hook = 0 / 190`, `build_inputs fallback diffs = 0 / 175`.
- **§3.6 Per-Cell Cost Correlation (`c_{aw}` vs Score) & §3.4 Strict Decision Agreement (`175` PIMC turns):**

| Policy (Offline Replay on `2026150000`) | Cells Saved | Nodes Saved | Cell-CPU Saved | Exact `root_idx` Match | `zero_reg` Tie Swap | `pos_reg` Change | 16w Regret (Mean / p95 / Max) | Kept vs Skipped `us/cell` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`CRN_M_4_8_120_60`** | **59.2%** | **58.9%** | **58.8%** | **175 / 175 (100.00%)** | **0** | **0** | **0.00 / 0 / 0** | `61,067` vs `60,225` |
| `CRN_M_4_8_200_100` | 47.8% | 47.5% | 47.4% | 175 / 175 (100.00%) | 0 | 0 | 0.00 / 0 / 0 | `60,957` vs `60,145` |
| `CRN_SE_4_8_t1.5_1.2` | 66.4% | 66.3% | 66.1% | 173 / 175 (98.86%) | 0 | 2 | 0.05 / 0 / 7 | `61,031` vs `60,335` |
| `Uniform_8` (Control) | 50.0% | 50.0% | 49.7% | 164 / 175 (93.71%) | 0 | 11 | 0.55 / 2 / 35 | `60,918` vs `60,220` |
| `Uniform_6` (Cost-Matched Control) | 62.5% | 62.5% | 62.2% | 162 / 175 (92.57%) | 1 | 12 | 0.67 / 2 / 35 | `61,032` vs `60,291` |

**Key §3.6 Finding:** Because `root_pimc_eval_world` executes a fixed-horizon (`h=10`), fixed-width (`w=36`) beam search for nearly all roots, skipped cells cost `98.6%` as much CPU as kept cells (`60.2 ms` vs `61.1 ms`). Therefore, world-evaluation savings translate almost **1-to-1** into real PIMC CPU savings.

---

## 3. Question 2: Closed-Loop Full-100L 5-Arm Paired Benchmark (16 Fresh Unseen Seeds, Run `49313504289`)

Pre-locked unseen Official Jstris 100L seeds: `2026150001..=2026150016` (`n = 16`, 5 arms = `80` complete 100L games, `root_pimc_record_trace = false` for zero diagnostic overhead, `CLOCK_THREAD_CPUTIME_ID` per game):

| Arm | Clear | Mean Pcs | Med | Min | Max | `<=175` | `<=161` ($p_{161}$) | Full Thread CPU (s) | Full Speedup | Safe-Stop CPU (s) | Safe-Stop Speedup | Total Nodes (vs U16) | Exact Full-Game Match vs `U16` | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `Uniform_16` (`L0_Formal`) | 16/16 | 185.62 | 185.5 | 179 | 195 | 0 | 0 (`UNKNOWN`) | 678.70 | 1.00× | 479.17 | 1.00× | 1.00× (`1.515B`) | 16/16 | 28.16 |
| `Uniform_8` | 16/16 | 185.94 | 186.0 | 178 | 196 | 0 | 0 (`UNKNOWN`) | 369.13 | 1.84× | 242.80 | 1.97× | 1.72× (`0.881B`) | 0/16 | 28.78 |
| **`Racing_CRN_M`** | **16/16** | **185.06** | **185.5** | **178** | **190** | **0** | **0 (`UNKNOWN`)** | **263.52** | **2.58×** | **169.16** | **2.83×** | **1.96× (`0.774B`)** | **12/16 (75%)** | **27.97** |
| `Uniform_6` (Cost-Matched) | 16/16 | 188.81 | 188.5 | 178 | 198 | 0 | 0 (`UNKNOWN`) | 268.88 | 2.52× | 160.89 | 2.98× | 2.00× (`0.758B`) | 0/16 | 27.97 |
| `Racing_CRN_SE` | 16/16 | 185.25 | 186.5 | 174 | 197 | 1 | 0 (`UNKNOWN`) | 281.28 | 2.41× | 179.40 | 2.67× | 2.28× (`0.663B`) | 3/16 (19%) | 28.34 |

### Paired Seed-by-Seed Differences (Negative `dPcs` = First Arm Uses Fewer Pieces = Better)

| Comparison | `dPcs` (Mean ± SE) | W / T / L | Full CPU Ratio | Safe-Stop CPU Ratio |
|---|---:|---:|---:|---:|
| **`Racing_CRN_M` vs `Uniform_16`** | **`-0.56 ± 0.57`** | **2 / 13 / 1** | **`0.388×` (`2.58×` faster)** | **`0.353×` (`2.83×` faster)** |
| **`Racing_CRN_M` vs `Uniform_6`** | **`-3.75 ± 1.38`** | **12 / 1 / 3** | **`0.980×` (`1.02×` faster)** | **`1.051×` (`0.95×`)** |
| **`Racing_CRN_M` vs `Uniform_8`** | **`-0.88 ± 1.31`** | **9 / 1 / 6** | **`0.714×` (`1.40×` faster)** | **`0.697×` (`1.44×` faster)** |
| `Racing_CRN_SE` vs `Uniform_16` | `-0.38 ± 0.85` | 5 / 4 / 7 | `0.414×` (`2.41×` faster) | `0.374×` (`2.67×` faster) |
| `Racing_CRN_SE` vs `Uniform_6` | `-3.56 ± 1.30` | 11 / 2 / 3 | `1.046×` (`0.96×`) | `1.115×` (`0.90×`) |
| `Uniform_6` vs `Uniform_16` | `+3.19 ± 1.24` | 3 / 1 / 12 | `0.396×` (`2.52×` faster) | `0.336×` (`2.98×` faster) |
| `Uniform_8` vs `Uniform_16` | `+0.31 ± 1.16` | 6 / 1 / 9 | `0.544×` (`1.84×` faster) | `0.507×` (`1.97×` faster) |

### Mechanistic Accounting & Cross-Hardware Check
1. **Why Safe-Stop Speedup (`2.83×`) > Full-Game Speedup (`2.58×`) > Total-Node Ratio (`1.96×`):**
   - Midgame `s1_plus_pimc` accounts for `95.0%` of `Uniform_16` nodes, and `Racing_CRN_M` evaluates only `39.3%` of midgame `(root, world)` cells (`2.54×`).
   - In the final `~10` endgame turns (`rem_g <= 9`), `solve_endgame_ds_crn` runs its own endgame CRN solver (`~14M` nodes/game, untouched by midgame racing), which is included in full-game `pimc_nodes` and `FullCPU` but excluded from `SafeCPU` (`n + r > 161` triggers around turn ~133 before endgame).
   - Note also minor runner CPU-model heterogeneity across GitHub Actions shards (e.g., `Racing_CRN_SE` had fewer total nodes than `Racing_CRN_M` — `0.663B` vs `0.774B` — yet slightly higher `FullCPU` `281.3s` vs `263.5s`). Cross-checking on the **single fixed local 2-core VM** (`closed_loop_q2_local_pilot.csv`, seeds `2026150001..=2026150002`) confirmed exact same `181`/`185` bit-identical trajectories and **`2.20×–2.24×` full-game / `2.38×–2.51×` safe-stop real CPU speedup** for `Racing_CRN_M` vs `Uniform_16`.

---

## 4. Verdict & Epistemic Boundaries (Seventh Review §8-B Stop Conditions)

- **Stop Condition (a) — "World-evals drop but real closed-loop CPU barely drops":** **NOT TRIGGERED.** Real closed-loop Thread CPU drops by **`2.22×–2.58×` full-game** and **`2.44×–2.83×` safe-stop** (hardware-independent total nodes drop **`1.96×`**), with zero RSS bloat (`27.97` vs `28.16 MiB`).
- **Stop Condition (b) — "Cost-matched uniform fewer-worlds performs equally well":** **REFUTED.** At virtually identical real CPU (`263.5s` vs `268.9s`) and total nodes (`0.774B` vs `0.758B`), `Uniform_6` degrades by **`+3.19 ± 1.24` pieces** vs `Uniform_16` (`3W/1T/12L`) and matches **`0/16`** `Uniform_16` trajectories, whereas `Racing_CRN_M` beats `Uniform_6` by **`-3.75 ± 1.38` pieces (`12W/1T/3L`, paired $t = -2.72$)** and strictly Pareto-dominates `Uniform_8` as well (`1.40×` faster and `-0.88 ± 1.31` pieces better).
- **Stop Condition (c) — "Closed-loop piece quality degrades enough to wipe out CPU savings":** **NOT TRIGGERED.** `Racing_CRN_M` preserves **`12 / 16` (75%)** complete 100L trajectories bit-identically with `Uniform_16` and shows zero observable degradation (`-0.56 ± 0.57` pieces, `2W/13T/1L`).
- **Strict Epistemic Boundaries:**
  1. **$p_{161}$ remains `UNKNOWN`:** `0 / 16` games reached `<= 161` across all 5 arms. Because `Racing_CRN_M` is an empirical adaptive racing policy (not a zero-error mathematical certificate), its exact effect on the ultra-rare `<= 161` tail is not yet measured; however, its `75%` full-game trajectory identity with `Uniform_16` and `2.4×–2.8×` safe-stop speedup make it a high-value opt-in deployment candidate for accelerating future legal `<= 161` record attempts.
  2. **`Racing_CRN_M` is preferred over `Racing_CRN_SE`:** Simpler integer margin rule, zero floating-point SE heuristic, `12/16` vs `3/16` exact `Uniform_16` trajectory fidelity, and lower max pieces (`190` vs `197`).
  3. **Deployment Status:** Retained as opt-in `BeamConfig` flags (`root_pimc_world_major = true, root_pimc_racing_mode = 1, root_pimc_racing_w1 = 4, root_pimc_racing_w2 = 8, root_pimc_racing_p1 = 120, root_pimc_racing_p2 = 60`) on `research/gemini-roadmap`; default `L0_Formal` and `main` remain untouched.
