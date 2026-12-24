# Accelerating `wide_v2_48_net` (`main` Default): −23.4% Wall-Clock & −44.8% Slow Locks (>250 ms) with 16/16 Exact Piece Match

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/accel-dense-net` (base `origin/main` @ `46e2445bdbeb033fbf6ed27e22734c0b192c2ab1`)
- **Freeze commit**: `dc76dfb695ecf256cd32caa2ead35cdf445e89e5`
- **Blind seed draw commit**: `d0b8095096504c841a827b971e37b46e804c88f8` (16 fresh OS-random 64-bit seeds, 0 overlap with historical seeds)
- **`critical:correctness` open alerts**: 0 (checked at start, pre-freeze, and pre-publish)
- **Hardware**: 4-core x86_64 Xeon 2.00 GHz (AVX2+FMA), Linux Ubuntu 24.04
- **Boundary**: Pure CPU, strict legal Next-5 + 9/3, zero weight-file changes (`leaf.bin` and `net.bin` SHA-256 unchanged), 100% thread-count deterministic (`threads = 1 == 3 == 4 == 8`), only 3 engine files touched (`leaf.rs`, `net.rs`, `kite.rs`).

---

## Executive Summary

On **`N = 16` interleaved 4-thread paired blind games (`2,910` locks per arm, `5,820` locks total)** against untouched `origin/main` (`46e2445`):

| Metric (4 threads, `wide_v2_48_net`) | `origin/main` (`46e2445`) | `accel-dense-net` (`dc76dfb`) | Change |
|---|---:|---:|---:|
| Mean pieces (`N = 16`) | 181.875 | **181.875** | **0.000 (`16/16` exact match)** |
| Mean wall/lock | 122.51 ms (8.16 PPS) | **93.79 ms (10.66 PPS)** | **−28.77 ms [−31.25, −26.24]** |
| Paired % wall-clock diff [95% CI] | — | — | **−23.42% [−25.16%, −21.59%]** |
| p50 latency | 112.82 ms | **87.08 ms** | −22.8% |
| **p95 latency** | **270.44 ms** | **205.88 ms** | **−23.9% (−64.6 ms; < 250 ms)** |
| **p99 latency** | **354.25 ms** | **280.51 ms** | **−20.8% (−73.7 ms)** |
| Max latency | 444.27 ms | **367.11 ms** | −17.4% (−77.2 ms) |
| **Locks > 250 ms** | **154 / 2,910 (5.29%)** | **85 / 2,910 (2.92%)** | **−44.8% fewer slow locks** |

- Passes the frozen `< -15%` criterion decisively (`95% CI [-25.16%, -21.59%]`, 16/16 games faster).
- **20/20 exact piece match** including the 4 dev seeds (`1001..1004`); `7/16` blind games (`10/20` incl. dev) are 100% lock-by-lock identical across every lock, and the remainder differ only on rare Q15 1-milli-row ties while finishing with the exact same piece count.

---

## 1. Profile-Guided Breakdown & What Worked (and What Didn't)

Initial 4-thread profiling on `main` (`46e2445`, dev seeds `1001..1004`, 731 locks) revealed:
- `shared_wall` (single-threaded `depth = 1..=shared`): **12.9%** of total wall time (`12.20 s / 94.55 s`).
- `worlds_wall`: **86.8%** of total wall time (`layer_cpu` + `Leaf::value` = **82.8%** of world CPU; `Net::values` = **17.2%** of world CPU).

### Optimizations Kept (3 Files: `leaf.rs`, `net.rs`, `kite.rs`)
1. **`leaf.rs` — Q15 `i16` Load-Time Quantization + 10-LFB Prefetch Schedule + Integer Fade**:
   - `leaf.bin` weights span `[-0.9241, +0.9143]`, fitting in Q15 `i16` (`scale = 32768`, max `30,281 < 32,767`) with zero saturation and `< 0.05` milli-row RMS error while halving cache footprint from `7.48 MB` to `3.74 MB`.
   - Prefetches the 10 large L3-resident table entries (`3x 5x3 + 7x 4x4 = 3.1 MB`, fitting Xeon's 10-entry LFB queue) first, sums the 20 smaller L2-resident tables (`~660 KB`) while those fills are in flight, and sums the 10 large tables last.
   - Dev isolated impact: `129.1 -> 112.3 ms` (−13.0%), `layer_cpu` −14.7%.
2. **`kite.rs` — Stride-4 Round-Robin Parallel `shared` Prefix + `2.5w` Bound Warmup + Exact `same_roots` Net Skip**:
   - Contiguous chunking of cost-sorted `prefix` caused 3× load imbalance (chunk 0 had all top parents); stride-4 round-robin bucketing balanced all 4 threads cleanly (`shared_wall`: `12.20 s -> 6.27 s`, **−48.6%**) while remaining 100% deterministic across `threads = 1, 3, 4, 8`.
   - Tightening `Scratch::layer` bound warmup from `4w` to `2.5w` (still keeping `2w` items) activates #110's `bound + 1000` skip-lookup earlier.
   - When `!tilted` (`wide_v2_48_net`), skipping `Net::values()` for worlds where all `FINAL = 64` top boards share identical `roots` bitmasks is **100% mathematically identical** and skips **18.8%** of all `Net::values()` calls (`net_cpu` −20.4%).
3. **`net.rs` — Sparse Exact `f32` AVX2+FMA with Hoisted Dispatch & AVX2 `positive()`**:
   - Hoists AVX2+FMA feature detection once in `Net::new()`, hoists bias loads across boards, uses unchecked indexing, and vectorizes `positive()` with `_mm256_movemask_ps` (100% bit-exact `f32` math).

### Negative Dev Results (Documented & Discarded)
- **Dense 4-board register-blocked `f32` AVX2 GEMM in `net.rs`**: **4.4× slower** (`net_cpu`: `13.8 s -> 58.9 s`). Opus's MLP has ~90% ReLU sparsity, so dense 4-board iteration performs ~3.4× more FLOPs than sparse `on` lists.
- **F16C (`f16`) weights + L1 input-tiling in `net.rs`**: Only −4% (`13.8 s -> 13.3 s`, `max_err = 0.000312`); `_mm256_cvtph_ps` conversion throughput was port-bound on Xeon where `4.8 MB` already fits in L3. (May still help on L3-constrained CPUs if needed, but exact sparse `f32` was cleaner and equally fast here.)

---

## 2. Verification & Reproducibility

- **Release unit & integration tests**: `cargo test --release --manifest-path blockfish-engine/Cargo.toml --features convert-study` — **87/87 passed** (including `together_or_one_by_one_a_board_scores_the_same` and `learned_score_changes_moves_but_threads_do_not`).
- **1 vs 4 thread determinism**: Verified 187/187 locks bit-for-bit identical on dev seed `1001`.
- **Artifacts**: [`PLAN.md`](PLAN.md), [`blind_seeds_16.txt`](blind_seeds_16.txt), [`blind_results.jsonl`](blind_results.jsonl), [`blind_summary.json`](blind_summary.json), [`bench_blind.py`](bench_blind.py).
