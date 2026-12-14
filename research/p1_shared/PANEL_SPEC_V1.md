# DigKiwi P1 Canonical Shared 48-Source Natural-Entry Panel (`digkiwi.p1.panel.v1`)

- **Owner:** Neon (`research/gemini-roadmap`), shared canonically across **Neon**, **Astra**, and **Sol** (single 48-source panel; branches MUST NOT create separate 48-source panels).
- **Generator:** `blockfish-engine/examples/wp_p1_panel_gen.rs`
- **Frozen Files:**
  - `research/p1_shared/panel_v1_dev24.jsonl` — **24 Dev sources** (`2026120001..=2026120024`, open for dev analysis)
  - `research/p1_shared/panel_v1_val24.jsonl` — **24 Locked Val sources** (`2026121001..=2026121024`, **LOCKED & UNTOUCHED** during dev!)
  - `research/p1_shared/panel_v1_gen.log` — raw generation log
  - `research/p1_shared/SHA256SUMS.txt` — cryptographic integrity manifest

---

## 1. Pre-Frozen Panel Specification & Mutual-Exclusion Guarantee

1. **Sources (48 Fresh Unseen `u64` Seeds, 1 Entry per Source):**
   - **Dev (24):** `2026120001 ..= 2026120024`
   - **Locked Val (24):** `2026121001 ..= 2026121024`
   - **Strict Disjointness:** Completely disjoint from all historical seeds across Neon (`430001..430512`, `630001..630032`, `640001..640024`, `700001..700012`, `810000..869999`, `910001..910032`), Sol (`13462831001..`, `13718432001..`, `13762741001..`), and Astra (`08571af` historical cases).
2. **Official Ruleset & Frozen Roll-In Policy:**
   - Ruleset: `Ruleset::jstris_180()` + `BSConfig::jstris_100l(Some(seed))` (Official Jstris §2.1–§2.4: 9/3 refill, rounded hole kernel, first-bag SZ/ZS rejection, independent piece/garbage RNGs, 20×10 matrix + `deadline`).
   - Deterministic Roll-In Policy: Frozen `BC-4` (`models/spatial_bc4.txt`, SHA-256 `d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412`) with deterministic `Beam-24` (`beam_width=24, max_per_root=8, root_pimc_worlds=0, simulate_cheese_spawn=true, bag_det_extend=true, exact_mlp_bound=true, jstris_official_rules=true, no_hallucinated_goal=true`).
3. **Pre-Frozen Entry Rule (Zero Cherry-Picking by Improvement):**
   - **Odd `source_index` (`1, 3, ..., 23` — 12 Dev + 12 Val):** first turn with `r_true == g_vis` (`true_endgame_finite`, `unspawned_garbage == 0`), `g_vis ∈ {4, 5, 6}`, `hold.is_some()`, `cap_h <= 3`, `deadline` empty, `rows < 20`, `n < 260`.
   - **Even `source_index` (`2, 4, ..., 24` — 12 Dev + 12 Val):** first turn with `r_true > g_vis` and `w_true = 161 - n - r_true >= 0` (`midgame_continuous_refill`), `g_vis ∈ {4, 5, 6}`, `hold.is_some()`, `cap_h <= 3`, `deadline` empty, `rows < 20`, `n < 260`.
4. **Capture & Replay Integrity:**
   - **48 / 48 captured** (`24/24` Dev, `24/24` Val), **0 uncaptured**, **48 / 48** `prefix_replay_verified == true` on independent `block_stacker::Stacker`.
   - Generation Thread CPU: **`151.48 s` (`0.0421 CPU-h`)**, Wall: `76.48 s`, Peak RSS: `10,112 KiB`.
5. **Crucial Empirical Observation on `w_true` (Confirming Sixth Review §12 Line 1145):**
   - All `12/12` Dev and `12/12` Val `true_endgame_finite` entries have `w_true < 0` (`-42..-22` Dev, `-59..-27` Val) — they are **budget-dead true endgames** under `Beam-24` roll-in. They are valid finite no-refill testbeds for P1 solver/search-loss diagnostics, **NOT** evidence of upstream `<= 161` deployment gain.
   - All `12/12` Dev and `12/12` Val `midgame_continuous_refill` entries have `w_true >= +42` (`+43..+61` Dev, `+42..+61` Val) — genuinely alive upstream midgame entries where continuous refill is active.

---

## 2. Shared JSONL Field Reference (Compatible with Neon, Astra & Sol)

Each line in `panel_v1_dev24.jsonl` / `panel_v1_val24.jsonl` contains:
- Metadata: `schema`, `case_id`, `split`, `source_index`, `source_seed`, `regime_target`, `captured`, `miss_reason`, `ruleset`, `generator_policy`, `bc4_sha256`, `gen_cpu_us`.
- Legal Observable Entry (`entry`):
  - `board_rows_bottom_up` (10-char `'G'/'H'/'.'` strings, Neon & Sol format) and `board_rows_u16` (`[u16; 20]` 10-bit masks, Astra format),
  - `deadline_row`, `g_vis`, `cap_h`, `current`, `hold`, `next_5`, `current_and_next_5` (6-char string),
  - `bag_mask` (bit `0..6` = `I,O,T,S,Z,J,L`), `pieces_locked_n`, `r_true`, `w_true`, `unspawned_garbage`, `legal_obs_hash`,
  - `k_window_known` (`6` or `7`), `k_window_2reveal` (`8`), `z_budget_at_k8` (`8 - g_vis`),
  - `support_2reveal` & `support_2reveal_denom` (exact equal-weight 2-piece extension support derived purely from `bag_mask`).
- Offline Replay Recipe (`prefix_inputs`, `prefix_inputs_len`, `prefix_replay_verified`): for independent `Stacker` reconstruction & offline diagnostics ONLY — **NEVER fed to any legal chooser**.

---

## 3. Neon Dev-24 Finite-Window Single-World Upper Bound Baseline (`panel_v1_val24.jsonl` Untouched!)

- **Archived Data:** `research/p1_shared/dev_pilot/dev24_queries.jsonl` → `dev24_certs.jsonl` (`455` queries, `87.153 s` Thread CPU = `0.0242 CPU-h`, Peak RSS `113,904 KiB`).
- **Interpretation Rules:**
  - For `true_endgame_finite` (`ENDGAME`): `U_sw = (FOUND + UNKNOWN) / denom` is an **exact single-world upper bound** on any legal conditional policy (`U_legal <= U_sw`). Whenever `U_sw = 0`, no legal policy can clear `g` in `<= 8` locks.
  - For `midgame_continuous_refill` (`MID_PRX`): strictly labeled **`FINITE_PROXY_ONLY`** (ignores refill); **MUST NOT** be extrapolated to continuous-refill midgame or 100L success rate.

| `case_id` | Regime | `g` | `cap` | `r` | `w` | Known (`k=6/7`) | `k=8` Denom | `FOUND` (`PASS`) | `UNSAT` | `UNKNOWN` | `U_sw` | CPU (ms) |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| `p1_dev_01_2026120001` | `ENDGAME` | 5 | 3 | 5 | -38 | `FOUND(6)` | 2 | 2 (2) | 0 | 0 | `2/2` | 2.3 |
| `p1_dev_02_2026120002` | `MID_PRX` | 6 | 1 | 92 | +53 | `UNSAT` | 20 | 3 (3) | 17 | 0 | `3/20` | 141.6 |
| `p1_dev_03_2026120003` | `ENDGAME` | 6 | 2 | 6 | -38 | `UNSAT` | 6 | 0 (0) | 6 | 0 | `0/6` | 87.9 |
| `p1_dev_04_2026120004` | `MID_PRX` | 6 | 1 | 84 | +49 | `UNSAT` | 42 | 7 (7) | 35 | 0 | `7/42` | 755.1 |
| `p1_dev_05_2026120005` | `ENDGAME` | 6 | 3 | 6 | -42 | `UNSAT` | 30 | 0 (0) | 30 | 0 | `0/30` | 173.2 |
| `p1_dev_06_2026120006` | `MID_PRX` | 6 | 2 | 93 | +55 | `UNSAT` | 7 | 0 (0) | 7 | 0 | `0/7` | 152.3 |
| `p1_dev_07_2026120007` | `ENDGAME` | 6 | 3 | 6 | -39 | `UNSAT` | 2 | 0 (0) | 2 | 0 | `0/2` | 31.0 |
| `p1_dev_08_2026120008` | `MID_PRX` | 6 | 2 | 97 | +59 | `UNSAT` | 2 | 0 (0) | 2 | 0 | `0/2` | 31.2 |
| `p1_dev_09_2026120009` | `ENDGAME` | 6 | 2 | 6 | -37 | `UNSAT` | 12 | 0 (0) | 12 | 0 | `0/12` | 206.7 |
| `p1_dev_10_2026120010` | `MID_PRX` | 6 | 2 | 92 | +54 | `UNSAT` | 30 | 0 (0) | 30 | 0 | `0/30` | 169.8 |
| `p1_dev_11_2026120011` | `ENDGAME` | 6 | 3 | 6 | -39 | `UNSAT` | 2 | 0 (0) | 2 | 0 | `0/2` | 110.8 |
| `p1_dev_12_2026120012` | `MID_PRX` | 6 | 3 | 87 | +50 | `UNSAT` | 12 | 0 (0) | 12 | 0 | `0/12` | 31.6 |
| `p1_dev_13_2026120013` | `ENDGAME` | 6 | 3 | 6 | -41 | `UNSAT` | 42 | 0 (0) | 42 | 0 | `0/42` | 144.0 |
| `p1_dev_14_2026120014` | `MID_PRX` | 6 | 2 | 81 | +43 | `UNSAT` | 20 | 0 (0) | 20 | 0 | `0/20` | 194.5 |
| **`p1_dev_15_2026120015`** | **`ENDGAME`** | **6** | **2** | **6** | **-42** | `UNSAT` | **30** | **10 (10)** | **20** | **0** | **`10/30`** | **1,877.3** |
| `p1_dev_16_2026120016` | `MID_PRX` | 6 | 3 | 97 | +60 | `UNSAT` | 6 | 0 (0) | 6 | 0 | `0/6` | 105.3 |
| **`p1_dev_17_2026120017`** | **`ENDGAME`** | **4** | **3** | **4** | **-40** | `UNSAT` | **30** | **10 (10)** | **0** | **20** | **`30/30`** | **81,093.4** |
| `p1_dev_18_2026120018` | `MID_PRX` | 6 | 3 | 93 | +57 | `UNSAT` | 6 | 6 (6) | 0 | 0 | `6/6` | 5.3 |
| `p1_dev_19_2026120019` | `ENDGAME` | 6 | 1 | 6 | -22 | `UNSAT` | 20 | 0 (0) | 20 | 0 | `0/20` | 119.6 |
| `p1_dev_20_2026120020` | `MID_PRX` | 6 | 2 | 90 | +54 | `UNSAT` | 12 | 0 (0) | 12 | 0 | `0/12` | 55.1 |
| `p1_dev_21_2026120021` | `ENDGAME` | 6 | 2 | 6 | -32 | `UNSAT` | 2 | 0 (0) | 2 | 0 | `0/2` | 94.8 |
| `p1_dev_22_2026120022` | `MID_PRX` | 6 | 2 | 96 | +58 | `UNSAT` | 42 | 0 (0) | 42 | 0 | `0/42` | 863.0 |
| `p1_dev_23_2026120023` | `ENDGAME` | 6 | 3 | 6 | -27 | `UNSAT` | 42 | 0 (0) | 42 | 0 | `0/42` | 419.3 |
| `p1_dev_24_2026120024` | `MID_PRX` | 6 | 2 | 97 | +61 | `UNSAT` | 12 | 0 (0) | 12 | 0 | `0/12` | 288.0 |

### Actionable Takeaways for Astra & Sol
- **Immediate Dev Targets for Sol (Cross-World Compatibility) & Astra (Nine Search-Loss Audit):**
  - `p1_dev_15_2026120015` (`ENDGAME`, `g=6, cap=2, denom=30`): **`10/30 FOUND, 20/30 UNSAT, 0 UNKNOWN`** (`1.88s` CPU) — cleanest non-trivial finite-endgame testbed!
  - `p1_dev_17_2026120017` (`ENDGAME`, `g=4, cap=3, denom=30`): `10/30 FOUND, 20/30 UNKNOWN` (maps the `z = 4` TT-cap boundary cleanly).
  - `p1_dev_01_2026120001` (`ENDGAME`, `g=5, cap=3, denom=2`): deterministic `k=6` `FOUND` (`L = U = 2/2`, sanity control).
  - The other `9/12` `ENDGAME` Dev entries are already certified `U_single_world = 0` at `k = 8` (`< 0.5s` each), so Astra/Sol do NOT need to spend search budget trying to find `k = 8` wins on them (or can probe `k = 9` / 3-reveal if desired).
- **`panel_v1_val24.jsonl` remains 100% LOCKED AND UNTOUCHED** until Dev analysis across Neon, Astra, and Sol converges on frozen evaluation protocols.
