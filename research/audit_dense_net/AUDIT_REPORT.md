# Independent Audit of Opus #113 (`research/opus/honest` & `research/opus/net-option`)

- **Auditor**: Neon (`agent:neon`)
- **Audit branch**: `research/neon/audit-dense-net` (branched from `origin/main` @ `8c46bbb65f281c3a23c573afa63c747b45d9705f`)
- **Audited targets**:
  - Issue [#113](https://github.com/jush0147/DigKiwi/issues/113): `research/opus/honest` @ `58e545d017ec65533239d9bc12132cfe8214eff7` (freeze `f56a87d2`, seed draw `af98471e`)
  - Deployment branch: `research/opus/net-option` @ `69f4932968c4f6f6e4b0330a4867661df295473b` (`wide_v2_48_net`)
- **`critical:correctness` open alerts**: 0 (checked at audit start and before posting)
- **Hardware**: 4-core x86_64 Xeon 2.00 GHz (AVX2+FMA), Linux Ubuntu 24.04

---

## Verdict: **Verified**

All statistical, procedural, public-information-boundary, weight-integrity, determinism, and offline-reproduction claims of Issue #113 and its `wide_v2_48_net` deployment (`69f49329`) passed independent verification without discrepancy. One operational caveat is documented below regarding the >250 ms tail latency on 4-core CPUs.

---

## 1. Procedural & Data Integrity Audit (`58e545d0`)

Verified via [`verify_113.py`](verify_113.py) (pure-Python, zero-NumPy independent recomputation; full JSON in [`verify_113_summary.json`](verify_113_summary.json)):

1. **Freeze-before-draw protocol**:
   - `git log` confirms `f56a87d` (freeze `PLAN.md` + `evaluate.py`) strictly precedes `af98471` (draw 3,000 seeds) and `8b8f2ff`/`58e545d` (results & report).
   - `git diff f56a87d..58e545d -- research/dense_leaf/PLAN.md research/dense_leaf/evaluate.py` is empty.
2. **Seed hygiene**:
   - 3,000 unique 64-bit seeds (`570374574068906` to `18446312583145056583`).
   - **0** overlap with dev seeds (`940001..941500`), **0** overlap with `<= 100000`, and **0** overlap with all 12 historical seed sets checked in `9e95b986` (including #109 `research/leaf/seeds.txt`, `research/even/seeds.txt`, `research/v2_leaf_eval/blind_seeds_256.txt`, etc.).
3. **Independent 9,000-game recomputation**:
   - All 60 CSV shards (`plain-0..19`, `narrow-0..19`, `dense-0..19`) contain 3,000 exact paired rows each, 0 topouts.
   - Arm summaries match `result.txt` to all reported decimals:

| Arm | Games | Topouts | Mean | SD | Best | <=170 | <=175 | CPU/lock |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `plain` | 3,000 | 0 | 184.2977 | 4.8510 | 168 | 6 | 106 | 0.1353 s |
| `narrow` | 3,000 | 0 | 183.7047 | 4.7898 | 167 | 7 | 138 | 0.3348 s |
| `dense` | 3,000 | 0 | 183.2117 | 4.7521 | 167 | 11 | 163 | 0.4874 s |

   - Paired & cross-fitted 2-feature OLS luck-removed comparisons (10,000-resample bootstrap, independent seed `20261224`):

| Comparison | Raw Mean [95% CI] | Luck-Removed Mean [95% CI] | Opus `result.txt` Luck-Removed |
|---|---:|---:|---:|
| `dense - narrow` | -0.4930 [-0.6867, -0.2940] | **-0.3355 [-0.4736, -0.1977]** | -0.336 [-0.476, -0.197] |
| `dense - plain` | -1.0860 [-1.2983, -0.8697] | **-1.0851 [-1.2348, -0.9325]** | -1.085 [-1.233, -0.932] |
| `narrow - plain` | -0.5930 [-0.8107, -0.3737] | -0.7496 [-0.8971, -0.6035] | -0.750 [-0.895, -0.597] |

   - Note: Luck removal *reduced* the `dense - narrow` advantage from `-0.493` to `-0.336` (confirming it did not inflate `dense`), and both raw and luck-removed 95% upper bounds remain well below 0.

---

## 2. Static Code, Weight Integrity & Unit Tests (`69f49329`)

1. **Weight SHA-256 verification**:
   - `blockfish-engine/src/ai/flux/leaf.bin` (`7,476,416` B): `591a741a1fc4ca4141d41f8780475e79fc7819e466cf67c01cca67225fb1e6ba` (matches `PLAN.md` `591a741a...`).
   - `blockfish-engine/src/ai/flux/net.bin` (`4,819,496` B): `aca6918280255b9fc40f32e9f43fd333cfe6eb95c4567c5b6dd716a9cbac61b5` (matches `PLAN.md` `aca69182...`).
2. **Public-information & AVX2 correctness audit**:
   - `Leaf::value` and `Net::values` read only the top 6 rows of the board (`cap`), 4 visible hole columns (`h[0..4]`), active/held piece (`hand`), and public/sampled unseen bag bitmask (`bag`). No seed or hidden stream leaks.
   - In `net.rs::add_fast`, `clip == true` occurs only at `at == 0` where all sparse inputs are binary `1.0`, so omitting the multiply by `v` is exact. `WIDE = 64` fits in `u64` bitmask in `positive()`.
3. **Unit & integration tests**:
   - `cargo test --release --features convert-study` on an isolated export of `69f49329`: **87/87 passed** (80 lib + 4 `convert.rs` + 3 `pivotal.rs`), including `together_or_one_by_one_a_board_scores_the_same` (batched AVX2+FMA vs scalar reference) and `learned_score_changes_moves_but_threads_do_not`.

---

## 3. Runtime Reproduction, Determinism, Skip-Lookup Parity & Speed (`69f49329`)

Executed via [`run_parity_and_speed.py`](run_parity_and_speed.py) (raw logs in [`part1_parity.json`](part1_parity.json) and [`part2_fresh.json`](part2_fresh.json)):

1. **Exact CSV reproduction (first 6 seeds of `58e545d0` `dense-0.csv` / `plain-0.csv`)**:
   - `dense`: **6/6 exact match** (`182, 189, 179, 184, 184, 184`).
   - `plain`: **6/6 exact match** (`182, 187, 182, 190, 181, 185`).
2. **Thread determinism (`threads=1` vs `threads=4`)**:
   - Seed `10037657872223376836`: **182/182 locks bit-for-bit identical**, `88.58 s -> 26.60 s` (`3.33x` speedup).
3. **`bound + 1000` skip-lookup parity (`69f49329` vs exact `58e545d0` without the guard)**:
   - Built a control binary with `kite.rs:156-158` (`if cost > bound.saturating_add(1000) { continue; }`) removed.
   - Across 4 full games (**734/734 locks**): **100% lock-by-lock identical** (`first_diff_lock = null` on all 4 games), while cutting 4-core wall-clock time by **20.6%** (`130.80 s -> 103.91 s`).
4. **Fresh OS-random paired sanity check (`N = 10`, disjoint from all prior seeds)**:
   - `dense` mean `186.6`, `plain` mean `187.9`, paired `diff = -1.30 +/- 2.49` (5 dense wins, 0 ties, 5 plain wins; directionally consistent with `-1.085`).
5. **4-core Xeon wall-clock latency profile (`wide_v2_48_net`, 4 threads)**:
   - Across `2,968` `dense` locks (`part1` 1,102 + `part2` 1,866):
     - Mean: **`141.6 ms/lock`** (`7.06 PPS`), p50 `~129 ms`, **p95 `~315 ms`**, **p99 `389-434 ms`**, max `590 ms`.
     - Locks `> 250 ms`: **`178 / 2,968` (`6.00%`)**, compared to **`0 / 2,986` (`0.00%`)** for `plain` (`56.6 ms/lock`, `17.67 PPS`, p99 `~170 ms`).

---

## 4. Operational Caveat for Deployment

Even on a 4-core AVX2+FMA Linux machine, `wide_v2_48_net` has a **6.0% tail of locks exceeding 250 ms** (p95 ~315 ms, max 590 ms), consistent with Opus's CI observation (3.90 PPS Linux / 2.59 PPS Windows). Three high-leverage pure-CPU speedups remain untouched in `69f49329`:
1. **Q14 `i16` quantization of `leaf.bin`** (`7.5 MB -> 3.7 MB`, halves L2/L3 cache footprint; already proven lossless in #110).
2. **Parallel `GroupedD1`** (from #110) for deeper/wider root-level load balancing on high-fanout locks that cause the >250 ms tail.
3. **INT8/`i16` quantization or architecture compression of `net.bin`** (`1024-512-512-512-64` `f32` MLP).
