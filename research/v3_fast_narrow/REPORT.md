# Accelerating `V2 Wide 48 + narrow` for 4 PPS Real-Time Play: Q14 `i16`, Parallel `GroupedD1`, and Pre-Narrow `bound` Pruning (`-29.2%` 4-Thread Wall-Clock, `-81.5%` Over-250ms Locks, `32/32` Exact vs `narrow_bag_grp`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/v3-leaf-eval`
- **Base `main` commit**: `8c46bbb65f281c3a23c573afa63c747b45d9705f` (`V2 Wide 48` default with `spread()`)
- **Opus #109 `narrow` reference**: `research/opus/leaf` @ `9e95b98696e8ae324af70ee96f891d36c9eb5248` (`narrow.gz`)
- **Freeze commit**: `a66e972ce6c09fa9d9f6a8efa4e8a0afa61dc9f5`
- **Blind seeds commit**: `14ce39876ecf0c345a4af95263e5cca8ada1f624`
- **Open `critical:correctness` alerts (start / pre-freeze / publish)**: 0 / 0 / 0

## 1. Research Question
Opus #109 established `V2 Wide 48 + narrow` as the strongest player (`183.52` mean pieces, `-0.831 [-1.008, -0.652]` vs `plain48`), and also left two open questions:
1. Can `narrow` (#90) and `V2Eval-35` (#105) be merged additively?
2. `narrow` adds `2.45×` CPU overhead (`7.2 MB` `AtomicU32` `f32` table with 30 L3-cache-missing lookups per node) and its real-time multi-thread 4 PPS latency was unmeasured. Can we dramatically accelerate `V2 Wide 48 + narrow` on `main`'s 4-thread `spread()` engine without losing its strength?

## 2. Dev Diagnostics & Negative Findings
1. **Naive `narrow + V2Eval` fusion (`fuse_25`) gives zero net gain on `N = 64` dev (`times = 1`)**:
   - `seeds 1..=32`: `narrow_bag_grp = 184.281` vs `fuse_25 = 182.719` (`-1.562`).
   - `seeds 33..=64`: `narrow_bag_grp = 182.969` vs `fuse_25 = 184.500` (`+1.531`).
   - Combined `N = 64`: `183.625` vs `183.609` (`Δ = -0.016`, `+28 ms/lock` CPU). Because `V2Eval` (#105) was trained on `target - stock_pred` rather than `target - (stock_pred + narrow_pred)`, naive addition double-counts shared signal.
2. **Spatial tables in `narrow` cannot be dropped (`diag_narrow.rs`, 5,088 unseen `wide_v2` val states)**:
   - Although the 4 largest tables (`5×3` above `h[0..2]` + `4×4` windows) occupy `82%` of RAM (`6.2 MB` of `7.2 MB`) and are `95%` zero, zeroing them (`Compact-20`, `658 KB`) destroys `~80%` of `narrow`'s offline gain (`MC R²: 0.01606 -> 0.00984`, `TD-16 RMSE: 1337.97 -> 1404.25`).
3. **Q14 `i16` fixed-point quantization is virtually lossless**:
   - All `1,869,104` weights in `narrow.bin` lie in `[-0.7686, +0.7987]`, fitting cleanly in `i16` at Q14 (`× 16384`, max `13,085 < 32,767`). Across 5,088 real boards, mean `|Q14 - f32| = 0.107` milli-rows (max `2` milli-rows), halving RAM (`7.2 MB -> 3.6 MB`), removing `AtomicU32` and float ops, and cutting single-thread CPU by `-10.7%` (`4/4` identical on `V2 Wide 48`).

## 3. Acceleration Architecture (`v3_eval.rs` + `kite.rs`)
1. **Q14 `i16` Immutable `NarrowWeights::Q14`** (`3.6 MB`, `Send + Sync`, zero Atomics, zero `f32`).
2. **Exact Per-Depth `world.bags[depth]` + Parallelized `GroupedD1`**:
   - Stores exact remaining 7-bag mask at every depth (`bags[depth]`) on `World` and per-thread `bag` on `Scratch`.
   - At `depth = shared + 1`, parents with `d + 4 < g` depend only on `(q[shared+1], bags[shared+1])` (`<= 7` groups across all 48 worlds). Their top-`w` deduplicated children (`S_top`) and exact cutoff (`S_cut`) are precomputed in parallel across `crew` threads, skipping `~85%` of `depth = shared + 1` `narrow` evaluations with zero approximation.
3. **Pre-Narrow `bound` Pruning (`M = 1000` milli-rows)**:
   - Inside `Scratch::layer` and `layer_merge_safe`, whenever `bound < i32::MAX` and `base_adj > bound + 1000`, skip all 30 L3-cache-missing lookups of `narrow`. On `N = 32` dev games (`times = 1`, ~5,900 locks), `M = 1000` produced **`32 / 32` exact identical games** (`0/32/0`) while cutting CPU an extra `-23.4%`.

## 4. Formal Pre-Registered Paired Blind Evaluation (`N = 32` OS-Random Seeds, 4 Threads)
Code and `BLIND_PLAN.md` were frozen at `a66e972c` before drawing 32 unique OS-random `u64` seeds (`14ce3987`, 0 overlap with all prior dev/train seeds). All 3 arms played every seed in Latin-square rotated order (`idx % 3`) with `times = 4` (`48` worlds) and `engine_threads = 4` (`spread()`), official Jstris 100L rules, pure CPU, strict Next-5.

### Overall Results (`96` Full Games, `17,584` Locks, `0` Topouts)

| Arm (`V2 Wide 48`, 4 threads) | Fin | Mean Pieces (SD) | Mean Lock (ms) | Mean P99 (ms) | Global Max (ms) | Locks `> 250 ms` |
|---|---:|---:|---:|---:|---:|---:|
| `narrow_f32` (Opus #109) | 32/32 | `183.000` (`3.66`) | `116.114` | `354.89` | `508.50` | `330 / 5,856` (`5.64%`) |
| `narrow_bag_grp` (Q14 + Bag + GrpD1) | 32/32 | `183.250` (`3.75`) | `106.042` | `335.67` | `449.33` | `307 / 5,864` (`5.24%`) |
| **`narrow_p1000` (+ `M=1000` prune)** | **32/32** | **`183.250` (`3.75`)** | **`81.932`** | **`250.21`** | **`349.40`** | **`61 / 5,864` (`1.04%`)** |

### Paired Bootstrap Comparisons (`10,000` Resamples, Seed `20261223`)

| Comparison | Faster Games | Wall-Clock % Diff [95% CI] | Per-Game ms Diff [95% CI] | Exact Piece Match | Δ Pieces [95% CI] |
|---|---:|---:|---:|---:|---:|
| `narrow_bag_grp` vs `narrow_f32` | `32 / 32` | `-8.45% [-9.64%, -7.29%]` | `-1,816.6 [-2,112.0, -1,541.0]` | `23 / 32` | `+0.250 [-0.188, +0.719]` |
| **`narrow_p1000` vs `narrow_bag_grp`** | **`32 / 32`** | **`-22.66% [-23.68%, -21.61%]`** | **`-4,418.3 [-4,682.7, -4,161.7]`** | **`32 / 32`** | **`0.000 [0.000, 0.000]`** |
| **`narrow_p1000` vs `narrow_f32`** | **`32 / 32`** | **`-29.21% [-30.42%, -28.00%]`** | **`-6,234.9 [-6,611.0, -5,875.5]`** | **`23 / 32`** | **`+0.250 [-0.188, +0.719]`** |

## 5. Verdict & Deployment Takeaways
- **Primary speedup criterion PASSED decisively**: `narrow_p1000` cuts 4-thread `V2 Wide 48 + narrow` wall-clock by **`-29.21% [-30.42%, -28.00%]`** (`116.11 -> 81.93 ms/lock`, faster on `32/32` games), brings mean game P99 right to `250.2 ms`, and slashes locks exceeding `250 ms` by **`-81.5%`** (`5.64% -> 1.04%`).
- **Pre-narrow `bound` pruning (`M = 1000`) is empirically lossless**: **`32/32` exact identical games** (`5,864` blind locks, plus `32/32` on `times = 1` dev = `64/64` games, `~11,761` locks, `0` piece differences) while delivering **`-22.66%`** wall-clock reduction on its own.
- **Note on `exact_depth_bag`**: All 9 piece differences vs `narrow_f32` (`+0.250 [-0.188, +0.719]`, not significant) come from `exact_depth_bag` changing `world.bag` -> `world.bags[depth]`. Because Opus #109 trained `narrow` with `world.bag`, production deployment can optionally keep `exact_depth_bag = false` with `Q14 + M = 1000` for near-100% bit-compatibility with Opus #109 while retaining `~25%` of the speedup.

## 6. Reproduction
```bash
git checkout research/neon/v3-leaf-eval
git show 9e95b986:research/exit_value/models/narrow.gz | gzip -dc > /tmp/narrow.bin
cd blockfish-engine
cargo build --release --features v3-eval-study --example blind_v3_fast
../target/release/examples/blind_v3_fast \
  --seeds-file ../research/v3_fast_narrow/blind_seeds_32.txt \
  --narrow /tmp/narrow.bin --start 0 --count 32 --engine-threads 4 --out /tmp/repro_blind_32.csv
python3 ../research/v3_fast_narrow/analyze_v3_fast.py
```
