# Accelerating `wide_v2_48_net` (`main` Default) for 4 PPS on 4-Core CPUs

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/accel-dense-net` (base `origin/main` @ `46e2445bdbeb033fbf6ed27e22734c0b192c2ab1`)
- **Status**: Frozen before blind seed draw (`critical:correctness` open alerts = 0)
- **Scope**: Pure-CPU, legal Next-5 + 9/3, zero weight-file changes (`leaf.bin` and `net.bin` SHA-256 unchanged), 100% thread-count deterministic (`threads = 1 == 3 == 4 == 8`).

---

## 1. Profile-Guided Changes (3 Files Only: `leaf.rs`, `net.rs`, `kite.rs`)

Baseline profiling of `main` (`46e2445`, 4 threads on 4-core Xeon 2.00 GHz) showed:
- `shared_wall` (single-threaded `depth = 1..=shared`): 12.9% of total wall time.
- `worlds_wall`: 86.8% of total wall time (`layer_cpu` + `Leaf::value` = 82.8% of world CPU; `Net::values` = 17.2% of world CPU).

Implemented optimizations:
1. **`leaf.rs` — Q15 `i16` Load-Time Quantization + 10-LFB Latency-Hiding Prefetch + Integer Fade**:
   - `leaf.bin` weights lie in `[-0.924, +0.914]`, so Q15 (`scale = 32768`, `i16`) has zero saturation and `< 0.05` milli-row RMS error while halving table footprint from `7.48 MB` to `3.74 MB`.
   - Prefetches the 10 large L3-resident table lookups (`3x 5x3 + 7x 4x4 = 3.1 MB`, matching Xeon's 10-entry LFB capacity) first, sums the 20 smaller L2-resident tables (`~660 KB`) while those fills are in flight, and sums the 10 large tables last with precomputed `const OFFSETS` and integer fade.
2. **`kite.rs` — Balanced 4-Bucket Deterministic Parallel `shared` Prefix + `2.5w` Bound Warmup + Exact `same_roots` Net Skip**:
   - For `depth >= 2 && prefix.len() >= 128`, partitions cost-sorted `prefix` via stride-4 round-robin into 4 balanced buckets and expands them through `spread()`, then merges via `dedup_into()`. Identical bit-for-bit output across `threads = 1, 3, 4, 8`.
   - Tightens `Scratch::layer` bound warmup from `4*w` to `2.5*w` (still keeping `2*w` items) so #110's `bound + 1000` skip-lookup activates earlier.
   - When `!tilted` (including `wide_v2_48_net`), skips `Net::values()` for any world where all `FINAL = 64` top boards share the exact same `roots` bitmask (100% mathematically identical vote; skips ~19% of all `Net::values()` calls).
3. **`net.rs` — Sparse Exact `f32` AVX2+FMA with Hoisted Dispatch & AVX2 `positive()`**:
   - Preserves 100% sparse exact `f32` math (dev negative result: dense 4-board GEMM was 4.4× slower due to ~90% ReLU sparsity; F16C was port-bound on Xeon).
   - Hoists AVX2+FMA feature detection once in `Net::new()`, hoists bias loads across boards, uses unchecked indexing, and vectorizes `positive()` with AVX2 `_mm256_movemask_ps`.

---

## 2. Frozen Blind Benchmark Protocol

- **Arms**:
  - `base`: Untouched `origin/main` (`46e2445`) `digkiwi-play --strategy wide_v2 --samples 4 --threads 4 --leaf`
  - `accel`: Frozen `research/neon/accel-dense-net` `digkiwi-play --strategy wide_v2 --samples 4 --threads 4 --leaf`
- **Seeds**: `N = 16` brand-new OS-random 64-bit seeds (`os.urandom(8)`), disjoint from all historical seed sets (~2,950 locks per arm).
- **Execution**: Interleaved A/B (`base`, `accel` alternating per seed, reversing order on odd seeds `accel`, `base`) on idle 4-core VM with `--trace`.
- **Primary metrics & decision criteria**:
  1. **Wall-clock latency reduction** (`mean_ms`, paired game wall-clock `%` diff with 95% bootstrap CI, 10,000 resamples, seed `20261224`): success if upper bound `< -15%`.
  2. **Tail latency** (`p95`, `p99`, `% locks > 250 ms`).
  3. **Behavioral parity**: exact piece-count match rate and lock-by-lock agreement rate vs `base` (`46e2445`), plus 1v4 thread determinism check.
