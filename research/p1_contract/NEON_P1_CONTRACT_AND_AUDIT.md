# Neon P1 Gate 1: Trusted Geometry & Physics Contract + Phase 10 Post-Fix Audit

- **Branch:** `research/gemini-roadmap` (base handoff `236aaa0`, `main` frozen at `22c5b76`)
- **Frozen Model:** `models/spatial_bc4.txt` (SHA-256 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`)
- **Scope:** P1 Gate 1 ONLY (Old-case & rule-contract audit + shared `FOUND / UNSAT / UNKNOWN` certificate contract for Neon / Astra / Sol). No new natural-entry sweep, model training, or 100L integration launched.
- **Implementation:** `blockfish-engine/examples/wp_p1_contract_audit.rs`
- **Schema:** `research/p1_contract/cert_schema_v1.json` (`digkiwi.p1.cert.v1`)

---

## 1. Exhaustive Physics, Spawn, Kicks & Invariance Audit (`--audit-physics`)

### 1.1 Discrepancy Caught & Fixed During Line-by-Line Audit
- **Spawn Row Off-by-One in Legacy `bfs_reach_official_180`:**
  - `block-stacker/src/stacker.rs` (`Ruleset::jstris_180()` + `support/guideline.json`) spawns every piece with lowest mino cell at `y = 19` (`J/L/S/Z/T/O: origin=(18,3)`, `I: origin=(17,3)`, i.e. `spawn_i0 = 19 - o0.offset.0`, `spawn_j0 = 3`), shifting `+1` to `y = 20` if row 19 overlaps `matrix`, and triggering `top_out` if row 20 overlaps `deadline`.
  - Pre-P1 `bfs_reach_official_180` in `wp_phase10_e4_standalone_and_4_6l.rs` spawned at `20 - o0.offset.0` (one row higher, `y = 20`). On `board.rows < 19` (empty sky above row 18), reachability was identical, but near `y = 19` it was NOT identical to `Stacker`.
  - **Fix in `wp_p1_contract_audit.rs`:** Aligned `bfs_reach_official_180` to `spawn_i0 = 19 - o0.offset.0` with exact `+1` shift to `20 - o0.offset.0` if row 19 overlaps.

### 1.2 Automated Verification Results (`0.115s` CPU, `4,024 KiB` Peak RSS)
1. **`Ruleset::jstris_180()` vs `FastShapeTable::jstris_180()` (7 pieces × 4 orientations):** **PASS** — 100% exact match on spawn origin, normalized mino cell coordinates, CW kicks, CCW kicks, and Official Jstris 180° kicks (exact offset order and length).
2. **High-Board / Overhang / 180°-Spin Stress Test vs Independent `Stacker::from_jstris_state`:**
   - `total_geom = 2,308`, `atomic_1row_reach = 1,515`, `sd_only_reach = 1,511`.
   - `sd_not_in_atomic = 0` (confirms `SD-only ⊆ 1-row atomic ⊆ Geometric superset`).
   - Note: `4 / 1,515` overhang placements are reachable by 1-row gravity `Down` but NOT by `SD`-only — proving why the `UNKNOWN_SD_ONLY_RECONSTRUCT_GAP` guard is mathematically necessary.
   - `stacker_mismatches = 0 / 1,511` (**100.0%** cell-for-cell 20×10 post-sift bitmask & `ds` match with `!is_top_out()`).
   - `bfs_overflows = 0` (in-air bounds `i0 ∈ [-3, 23], j0 ∈ [-3, 12]` never exceeded).
3. **Hidden-Seed Invariance Self-Test:** **PASS** — across 5 distinct hidden game seeds with identical legal observation `(board, hold, next_5, bag_mask, g_vis, rem_g)`, both `legal_obs_hash` proposer RNG stream and `solve_exact_contract` output are bit-identical (`1` unique hash, `1` unique outcome).

---

## 2. Formally Specified `FOUND / UNSAT / UNKNOWN` Soundness Domain

| Verdict | Substatus | Exact Mathematical & Engineering Guarantee |
|---|---|---|
| `FOUND` | `CERT_OPTIMAL_FOUND` | Every budget layer `< u_exact` was exhaustively proved UNSAT with `ceiling_touched == false` and `bfs_overflow == false`; witness `Vec<Input>` passed independent `block_stacker::Stacker` (`Ruleset::jstris_180()`, `jstris_ceiling=true`) replay with `!is_top_out()` checked BEFORE `ds_tot >= target_g`. |
| `FOUND` | `FOUND_SUBCEILING` | Same independent `Stacker` replay `PASS` for witness of length `u_exact`; lower layers `< u_exact` were exhaustively proved UNSAT without ceiling contact, while a sibling branch in layer `u_exact` touched `y >= 20`. |
| `UNSAT` | `PROVED_UNSAT_LB_SRC` | Under precondition `distinct_adjacent_holes(board)` (each lock clears `ds <= 1` garbage row), source–Hold–hole-order DP proved no valid piece-to-hole schedule exists within `k_window` locks. |
| `UNSAT` | `PROVED_UNSAT_PHYS_1ROW` | Exhaustive geometric superset + complete 1-row atomic Official 180° BFS (with TT-clean `restart_layer` on banned edges) proved no solution exists within `k_window` locks, with **zero** ceiling contact (`y >= 20` never touched, `b2.rows < 20` throughout, `deadline` empty, row 19 never occupied) and **zero** BFS in-air bounds overflow. |
| `UNKNOWN` | `UNKNOWN_CPU_LIMIT` / `UNKNOWN_TT_LIMIT` | Resource cap (`10s` thread CPU or `500k` TT states) reached. Lower bound `lb_cert` remains sound for all completed layers `< lb_cert`. |
| `UNKNOWN` | `UNKNOWN_CEILING_BOUNDARY` | A grounded placement reached `y >= 20` or `b2.rows >= 20`; refused to emit `UNSAT` because Official Jstris §2.4 `deadline` / cell-discard mechanics could exist. |
| `UNKNOWN` | `UNKNOWN_BFS_BOUNDS_OVERFLOW` | A non-colliding in-air BFS transition exited `i0 ∈ [-3, 23], j0 ∈ [-3, 12]`; refused to emit `UNSAT`. |
| `UNKNOWN` | `UNKNOWN_SD_ONLY_RECONSTRUCT_GAP` | Witness is 1-row gravity reachable but not `SD`-only reconstructible on `block_stacker::Stacker`; refused to emit `FOUND` with empty inputs or false `UNSAT`. |
| `UNKNOWN` | `UNKNOWN_RULE_DOMAIN_OUT_OF_SCOPE` | Root precondition violated (`DEADLINE_NON_EMPTY`, `ROOT_ROWS_GE_20`, `GARBAGE_ROW_NOT_SINGLE_HOLE`, or `ADJACENT_IDENTICAL_GARBAGE_HOLES`). |

---

## 3. Phase 10 Post-Fix Re-Archival & Before/After Diff (`c1fb954` vs Audited Post-Fix)

- **Archived Files:**
  - `research/p1_contract/phase10_postfix_rearchival_204.csv` (all 204 planned IDs: 200 evaluated + 4 explicit `MISSING` rows)
  - `research/p1_contract/phase10_postfix_certificates_200.jsonl` (200 versioned §13.1 JSONL certificates with full `witness_inputs`)
  - `research/p1_contract/phase10_postfix_rearchival.log`
  - `research/p1_contract/SHA256SUMS.txt`

### 3.1 Aggregate Post-Fix Verification (200 Evaluated + 4 Explicitly Accounted Uncaptured)
- **Status Breakdown:** `FOUND = 130` (`CERT_OPTIMAL_FOUND`), `UNSAT = 52` (`46 PROVED_UNSAT_PHYS_1ROW` + `6 PROVED_UNSAT_LB_SRC`), `UNKNOWN = 18` (`10 UNKNOWN_TT_LIMIT`, `6 UNKNOWN_CPU_LIMIT`, `2 UNKNOWN_CEILING_BOUNDARY`).
- **Independent `Stacker` Replay on ALL `FOUND` Witnesses (NOT just 39 `natcap`!):** **`130 / 130 PASS`**, `0 FAIL`, `0 SD-only gap`, `0 bfs_overflow`.
- **4 Uncaptured `natcap` Generator Seeds (explicitly logged in CSV):**
  - `id=129` (`legal_4_6l`, `g=5`, `seed=640010`)
  - `id=137` (`legal_4_6l`, `g=6`, `seed=640018`)
  - `id=139` (`legal_4_6l`, `g=6`, `seed=640020`)
  - `id=143` (`legal_4_6l`, `g=6`, `seed=640024`)

### 3.2 Exact Solver Before (`c1fb954`) vs After (Post-Fix Audited) Diff
- **All 13 `CERT_OPTIMAL_FOUND` rows with `geom_unreach > 0`** (`id=44, 58, 101, 103, 106, 110, 111, 120, 169, 174, 176, 189, 190`) and the **1 `PROVED_UNSAT` row with `geom_unreach > 0`** (`id=121`): **100% UNCHANGED** (`13/13` `CERT_OPTIMAL_FOUND` + `PASS` replay; `id=121` `PROVED_UNSAT_PHYS_1ROW`, `lb_cert=7`).
- **2 Differences — Both on `UNKNOWN` Rows with `geom_unreach > 0`:**
  - `id=183` (`offline_4_6l`, pre-fix `geom_unreach=12`): `lb_cert = 9` (`UNKNOWN_LIMIT`) → `lb_cert = 8` (`UNKNOWN_CPU_LIMIT`), because TT-clean `restart_layer` clears `failed_max_z` on each banned edge and restarts layer `b=8` cleanly, exhausting the 10s CPU cap inside layer `b=8`.
  - `id=201` (`offline_clean9`, pre-fix `geom_unreach=3`): `UNKNOWN_CEILING_BOUNDARY` (`lb_cert=12`) → `UNKNOWN_CPU_LIMIT` (`lb_cert=12`), because `restart_layer` reached the 10s CPU cap before expanding the ceiling branch.

### 3.3 `offline_4_6l` BC-4 Verification Under Live `BagTracker` (24 Rows)
- **Independent `Stacker` Replay:** **`24 / 24 PASS`**.
- **2 Differences vs Pre-Fix `c1fb954` CSV:**
  - `id=191` (`g=6`): `old_bc4 = UNSOLVED (99)` → `new_bc4 = 12` (`stacker=PASS`, `u_exact=9`) — confirms and archives the Phase 10 summary correction.
  - `id=188` (`g=6`): `old_bc4 = 11` → `new_bc4 = 12` (`stacker=PASS`, `u_exact=NA`) — second row affected by live `BagTracker` update, now cleanly archived.

---

## 4. Explicit Narrowing / Retraction of Earlier Phase 10–12 Claims (Per Sixth Review §2.2)

1. **E7 16/16 Ties (`15/16` first `6L` calls `UNSAT_WINDOW`, `1/16` `CERT`):** Proves only that `BC-4 prefix + exact finisher` did not change piece count on those 16 games; does **NOT** prove tail endgame is already near legal optimal from `6L` entry.
2. **Phase 11B `2.000 / 2.333 = 85.7%`:** Represents cost-accounting share under the `M0/M1/M2` ladder, **NOT** single-factor causal attribution to refill alone (since `M2` also changed `r = g_vis` and finite terminal goal).
3. **Panel Freshness:** `offline_clean9` (`700001..=700012`) reused Phase 9A seeds, and E1 included 6 old Oracle snapshots; all future P1 natural-entry panels will enforce strict fresh seed allocation & source-family splits.
4. **Phase 12B Table Typo & Hidden-Seed Leak:** 12B CPU was `Base 382.633s` vs `Inject 407.275s` (`+6.44%`, not reversed); 12B proposer RNG used hidden game seed (fixed in 12D and audited here via `legal_obs_hash` invariance test).
5. **Phase 12C/12D `visited` Dedup Order:** Recording geometric states in `visited` before leaf physical verification makes 12C/12D a feasible-certified proposer, **NOT** an exact enumerator.

---

## 5. Cross-Branch Usage for Astra & Sol (`--eval-jsonl`)

Astra (e.g., 9 negative worlds / 54 queries) and Sol (e.g., `2/7 → 4/7` case) can query Neon's audited contract directly without merging engines:

```bash
./target/release/examples/wp_p1_contract_audit --eval-jsonl <cases.jsonl> <certs.jsonl> [cpu_limit_ms=10000]
```

Verified on `research/p1_contract/sample_cross_branch_cases.jsonl` → `sample_cross_branch_certs.jsonl` (`0.18 ms` total thread CPU for 4 cases covering `FOUND`, `PROVED_UNSAT_LB_SRC`, `ADJACENT_IDENTICAL_GARBAGE_HOLES`, and `DEADLINE_NON_EMPTY`).

---

## 6. Thread CPU Accounting Against Shared 4.0000 CPU-Hour P1 Budget

| Item | Thread CPU (s) | Thread CPU (h) | Notes |
|---|---:|---:|---|
| `--audit-physics` + `--eval-jsonl` smoke | 0.12 | 0.0000 | 7×4 ruleset check + 2,308 high-board stress + invariance |
| Aborted 1-thread run (`task-3458`, hit 600s wall cap) | ~858.00 | ~0.2383 | Single-threaded `natcap` gen (342.24s) + partial solve (~516s) |
| Completed 2-thread re-archival (`task-3475`) | 799.92 | 0.2222 | `gen=343.40s`, `exact(200)=120.65s`, `bc4(offline 24)=335.88s` |
| **Neon P1 Gate 1 Cumulative Total** | **~1,658.04** | **~0.4606** | **11.5% of shared 4.0000 CPU-h P1 stop-loss budget** |

- **Estimated Remaining Neon CPU Need for P1 Natural-Entry Gate (after Astra/Sol confirm shared case format):**
  - Exact contract evaluation on 48 natural `G = 4–6`, non-empty Hold, low-cap entries (24 dev + 24 locked val, using `wp_p1_contract_audit --eval-jsonl`): **≤ 0.05 CPU hours** (exact solver averages ~0.6s per instance!).
  - Total Neon P1 footprint stays **≤ 0.55 CPU hours**, leaving **> 3.4 CPU hours** of the shared 4 CPU-hour P1 budget for Astra & Sol.
