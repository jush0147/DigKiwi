# WP0 — Baseline Manifest, Evidence Freeze & Pre-Implementation Audit

**Date:** 2026-12-07  
**Frozen Control:** DigKiwi `main` @ `22c5b7696ab1fdfb134e9d421eb37961bf095b59` (derived from Blockfish `939cb506a2e5fb9e86f289b86a51162d05afbf2d`)

---

## 1. Frozen Baseline Manifest

| Component | Identity / Value | Verification |
|---|---|---|
| Repository commit | `22c5b7696ab1fdfb134e9d421eb37961bf095b59` | Clean working tree verified |
| Model file | [spatial_bc4.txt](file:///home/antigravity/jush0147/DigKiwi/models/spatial_bc4.txt) | SHA-256 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412` (MATCH) |
| Search engine | [beam.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/beam.rs) | SHA-256 `31ae4072dfe51ac9e3cd6aaed13bf329c028553a32af3384c7f6f116e99fb09f` (MATCH) |
| Value model code | [spatial_val.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/spatial_val.rs) | SHA-256 `5cc76e71265aba86c065957e6f5226b9b676503e149ee92bf5e010a36e7077c1` (MATCH) |
| Ruleset | [guideline.json](file:///home/antigravity/jush0147/DigKiwi/support/guideline.json) | SHA-256 `b196f65f0a1a748f2194c9b36a7006259a1cb0fa6ee5321f1fb9ef6197115c5e` (MATCH) |
| Active model format | `V5 64x32` Spatial MLP (`has_mlp=true`, `spatial_rerank_only=false`, `spatial_no_pe_internal=false`), `V = lin + mlp / (1 + |mlp|/5)` | Verified in [`SpatialValueModel::predict_extracted`](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/spatial_val.rs#L1306-L1392) |
| Search parameters | Stage 1: `beam_width=80, max_per_root=16, bag_det_extend=true, simulate_cheese_spawn=true, endgame_solver=true`; Stage 4 Root PIMC: `w=16, h=8, b=28, roots=32 (capped 14 when prescreen=0), fine_roots=10, cvar_pct=25, margin=500, weight_pct=100` | Verified in [`SearchConfigMeta::pinned`](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/bin/digkiwi.rs#L216-L244) |
| Legal visibility | `p=5` previews (`assert!(snap.queue.len() <= 6)` on every move) + Hold | Verified in [digkiwi.rs](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/bin/digkiwi.rs#L424-L428) |
| Cheese refill semantics | `min_height=4` if last lock cleared $\ge 1$ line (`comboing=true`), `max_height=9` if `lines_cleared == 0`; capped by `total_lines=100`; adjacent garbage holes strictly unequal (`(prev + 1 + off) % 10`, `off in 0..9`) | Verified in [`Cheese::generate`](file:///home/antigravity/jush0147/DigKiwi/block-stacker/src/stacker.rs#L557-L577) & [`CheeseCols::next_col`](file:///home/antigravity/jush0147/DigKiwi/block-stacker/src/random.rs#L64-L74) |
| Completion & topout | Completed when `ds_total >= 100`. Topout when newly spawned piece overlaps occupied matrix cell (`current == None`). Exact lower bound proven: since tetrominoes are 4-connected and adjacent garbage rows have distinct single holes, `ds_cleared <= 1` per lock, so `remaining_locks >= remaining_garbage`. | Verified in [`Stacker::spawn`](file:///home/antigravity/jush0147/DigKiwi/block-stacker/src/stacker.rs#L203-L208) & PB replay audit (`max ds_cleared = 1`) |
| Replay verifier check | `digkiwi-replay benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json --verify` | **PASSED** (`seed=102015, pieces=168, lines=156, ds=100`) |
| Local compute environment | 2 vCPU Intel Xeon @ 2.30GHz, 7.8 GiB RAM, Rust 1.100.0 | Pure CPU; full 100L PIMC game takes ~3–5 min/core |

---

## 2. Observation-Input & Information-Boundary Audit

Inspected [`StackerExt::snapshot`](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/stacker_util.rs#L24-L43), [`BagTracker::observe`](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/ai/beam.rs#L110-L137), and [`digkiwi.rs`](file:///home/antigravity/jush0147/DigKiwi/blockfish-engine/src/bin/digkiwi.rs#L421-L445):

- **Inputs passed to policy:**
  1. `Snapshot { queue, hold, matrix }` — current piece + 5 visible next previews (`queue.len() <= 6`), held piece, and binary occupied matrix.
  2. `g_rows: Option<u16>` — count of visible gray garbage rows on the board.
  3. `rem_g: Option<u16>` — HUD counter `100 - ds_total`.
  4. `BagTracker` — updated solely from visible `(hold, queue)` transitions.
- **Forbidden fields never passed:** `rng_seed`, `Pieces.prng`, `CheeseCols.prng`, unrevealed queue suffix, unspawned garbage holes.
- **Conditional-future distribution & approximation boundary (#8):**
  - **Actual environment (`block-stacker`):** In [`Stacker::new`](file:///home/antigravity/jush0147/DigKiwi/block-stacker/src/stacker.rs#L43-L57), `cheese` and `next` receive identical clones of `Pcg64Mcg::seed_from_u64(seed)`. Thus the actual environment's piece stream and garbage-hole stream are PRNG-coupled (deterministic given `seed`), though each marginal is exact (7-bag / uniform non-repeating hole).
  - **Search/continuation conditional model:** Both `beam.rs` PIMC worlds and our WP1 continuation rollouts draw **independent** 7-bag suffixes (conditioned on `BagTracker`'s legal `bag_mask`) and **independent** non-repeating garbage hole streams (conditioned on the visible bottommost garbage hole `prev_hole`). This is an exact posterior under independent streams, and a legal, non-exploitative approximation to the coupled `block-stacker` environment.

---

## 3. Overlap Ledger & Known Invalid Historical Results Excluded

| Direction | Closest Historical Ref | Known Bugs / Caveats | Residual Untested Claim |
|---|---|---|---|
| Risk proxies (#1) | Blockfish `16a3a36f` `RESEARCH_LOG.md` L508–525 (CVaR `−75/−35/+25/+45` on seed 102015: `199/193/183/186`; TurboPIMC `0xFFFF` bug fixed & retired) | Earlier `bench_legal.rs` `wg5_lin_sweep` zeroed `w3/b3` (`has_mlp=false`); those linear-only runs are **excluded**. | Actual remaining-budget-conditioned completion probability $P_\pi(T \le b \mid s, a)$ with crossing-CDF decision reversal has **not** been tested. |
| Endgame (#4) | Blockfish `e40fc7f3` `research/S37_REPORT.md` & `S38_REPORT.md` | S37 increased finishing roots `93→100` but solved states stayed `29/64` and shortest paths unchanged; S38 regressed `+1.531` on 32 pairs. | Exact shortest-path certification on current BC-4 endgame states vs `solve_endgame_ds`. |
| Movement completeness (#7) | Blockfish `16a3a36f` `audit_jstris_162.rs` (`328/329` matched; `out_2` step 160 unmatched) | Compared afterstates without checking input ruleset. | **Resolved below** — Jstris `ROTATE_180` ruleset difference, not a Guideline SRS omission. |

---

## 4. #7 Witness Triage: `out_2` Step 160 Unmatched L-Piece

Recovered directly from [sample_100l_cheese_replay_2.txt](file:///home/antigravity/jush0147/jstris-replay-reconstructor/data/sample_100l_cheese_replay_2.txt) via `jstris_replay` (`VERIFIED`, 167 pieces, seed `'cktcp'`, Jstris v3.3):

- **Prestate (step 160):** Active `L`, Hold `Z`, `hold_used=False`, `g_before=7`, `rem_g=7`.
  - Row 11: `SJJ....IOO` (overhang `J` at col 2)
  - Row 12: `SS.....IOO`
  - Row 13: `GG.GGGGGGG` (garbage hole at col 2)
- **Lock pose:** `x=2, y=10, rot=2`, occupied cells `[[12,2], [12,3], [12,4], [13,2]]` (`lines_cleared=1, ds=1`).
- **Exact recorded Jstris input sequence (`turn_actions`):**
  `SOFT_DROP_BEGIN_END` → `GRAVITY_STEP` → `SOFT_DROP_BEGIN_END` → `MOVE_LEFT` → **`ROTATE_180`** → `HARD_DROP`.
- **Verdict:** The external world-record bot (playing under legal Jstris rules) rested `L` in `rot=0` on row 13 at `x=2` and executed Jstris **`ROTATE_180`** to flip directly into `rot=2` under the `J` overhang at `(11, 2)`. Guideline 90° SRS (`block-stacker` `Input` enum and `FastPlaceGen`) does **not** include 180° rotation, and standard JLSTZ 90° kick tables (`1→2` / `3→2`) have no downward `dy=-2` kick into this pocket.
- **Consequence:** No Guideline SRS omission in `FastPlaceGen` is established by this witness. Continue with certificates labeled **relative to the Guideline 90° SRS `FastPlaceGen` action set**, and keep #7 closed unless a genuine Guideline 90° SRS witness appears.

---

## 5. Previously Used Seeds & Untouched Seed Allocation

- **Used / Sealed Historical Ranges (DO NOT reuse as untouched holdout):**
  - `101..=110`, `6001..=6008`, `10001..=10020`, `20001..=20040`, `30001..=30020` (`dev20`), **`40001..=40020` (`test20`, STRICTLY SEALED)**, `50001..=59999`, `78100..=78463`, `100001..=105000` (M5005).
- **Newly Allocated Untouched Ranges for WP1+:**
  - WP1 Train source games: `210001..=210040`
  - WP1 Val source games: `220001..=220015`
  - WP1 Held-out Test source games: `230001..=230020`
  - Future confirmation campaigns (reserved): `300001..`
