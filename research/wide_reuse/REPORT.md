# Production `wide_v2` Reuse Frontier: Hotspot Decomposition, Negative `V2 landings()` Cache Result, and Exact `WorldD1` / `SplitD1` World-Prefix Sharing

- **Researcher**: Neon
- **Branch**: `research/neon/wide-v2-prefix-reuse`
- **Base Commit (`main`)**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b`
- **Freeze Commit (pre-sampling)**: `d040a2841d7b6ea17030653662588325b5df9009`
- **Seed Registration Commit**: `39d7fadc72664a85ae7bf45e53b8f42935509f8a`
- **Correctness Alerts Check**: `0` open `critical:correctness` issues at start and pre-freeze.
- **Hardware**: Local Linux VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

---

## 1. Research Question

Inspired by Astra 2's #71–#73 exact trajectory-preserving reuse results on a 5-ply width-56 hard-drop engine (`-19.3%` from cross-move landing cache `C`, `-22.2%` from cross-3-ply beam transfer `T`), we ask:
1. Where does **production `wide_v2`** (`blockfish-engine/src/ai/flux/kite.rs`: 6-ply `w = 768` shared prefix + 12 PIMC worlds `depth 7..=10, w = 256`, 64-bit bitboard `V2 landings()`, 4-hole `flux.txt` evaluator) actually spend its CPU?
2. Does Astra 2 #71's landing cache transfer to `wide_v2`'s 64-bit bitboard `V2 landings()`?
3. Can **within-lock world-prefix sharing (`WorldD1` and `SplitD1`)** exploit `wide_v2`'s stratified `q[shared + 1]` world loop (`12` worlds over `≤ 7` distinct bag pieces) to achieve statistically significant pure-CPU speedup while preserving stateless per-spawn `Engine::decide` semantics?

---

## 2. Phase 1: Dev Hotspot Decomposition & Negative `V2 landings()` Cache Result (`N = 4` dev games, `745` locks)

| Mode | Mean `ms/game` (`Δ%`) | Move Mismatches | `prefix` (`ms/g`) | `world_d1` (`ms/g`) | `world_d2..10` (`ms/g`) | Cache / Hit Diagnostics |
|---|---:|---:|---:|---:|---:|---|
| `None (stock)` | `7,539.4` (`+0.0%`) | `0` | `1,361.2` (`18.1%`) | `1,414.7` (`18.8%`) | `4,738.7` (`62.9%`) | `d1_elig = 32.3%` |
| `TuckCache` (`tucks != 0`, 4k/pc) | `7,471.5` (`-0.9%`) | `0` | `1,363.0` | `1,377.2` | `4,707.1` | `tuck = 12.4%`, `hit = 53.9%` |
| `AllLandCache` (all calls, 4k/pc) | `7,628.4` (`+1.2%`) | `0` | `1,389.6` | `1,384.8` | `4,828.8` | `all_hit = 52.0%` |
| `WorldD1` | `7,219.8` (`-4.2%`) | `0` | `1,352.5` | `1,128.4` | `4,714.8` | `d1_hit = 19.8%` |

### Why `V2 landings()` Caching Fails on `wide_v2` (Negative Result)
Unlike Astra 2 #71's scalar hard-drop generator (`-19.3%` from `C`), `wide_v2`'s `V2 landings()` (`blockfish-engine/src/ai/flux.rs`) is already a 64-bit bitboard:
- `87.6%` of all calls have `tucks == 0` (~15 ns), which is **faster than an L2 cache lookup** (`AllLandCache` is `+1.2%` slower despite a `52.0%` hit rate!).
- Only `12.4%` of calls enter the `V2` kick loop (`tucks != 0`); caching those yields only `-0.9%` (`53.9%` hit rate).
- The real hotspot is `sift + predict + sort + dedup` across the 12 PIMC worlds (`81.7%` of total game CPU).

---

## 3. Visible-Hole Independence Theorem & `WorldD1` / `SplitD1`

In `blockfish-engine/src/ai/flux.rs`, `predict(cap, hand, &h[dd..], &weights)` reads exactly 4 holes: `h[dd], h[dd+1], h[dd+2], h[dd+3]`. At `depth = shared + 1`, expanding a parent with cumulative digs `d` produces children with `dd ≤ d + 1`, reading holes up to index `d + 4`.

- **Exact Independence Condition**: Any parent in `prefix[..width]` with **`d + 4 < g`** (`d ≤ 4` when `g = 9`) depends **solely on visible holes `holes[0..g]` and `q[shared + 1]`**, with **zero dependence** on sampled future holes `holes[g..20]`.
  - Note: Even when `g == rem`, `kite.rs` still populates `holes[g..20]` with sampled holes that `predict()` reads if `dd < rem && dd + 3 >= g`, so `d + 4 < g` is the exact condition (not `g == rem`).
- **`WorldD1` (Strictly Bit-for-Bit Identical)**: When `max_d + 4 < g` across all `prefix[..width]` (`32.3%` of locks), cache the entire `depth = shared + 1` output `Vec<Item>` per distinct `q[shared + 1]` (`≤ 7` pieces across 12 worlds). Because `self.buf` receives the exact same elements in the exact same order, `WorldD1` is **provably 100% bit-for-bit identical** to stock `wide_v2` even under `sort_unstable_by_key` ties.
- **`SplitD1` (Per-Parent Safe/Boundary Partitioning)**: Partition `prefix[..width]` once per lock into `safe_d1` (`d + 4 < g`) and `bound_d1` (`d + 4 >= g`). Cache `finalize_buf(expand(safe_d1, p1), width)` per distinct `p1 = q[shared + 1]` (`d1_hit` rises from `19% → 67%`), then in each world merge with `bound_d1` using tightened cutoff `bound = safe_out[width - 1].cost`. This preserves the exact top-`width` state set and `roots` union, except for rare rank-`256` unstable-sort ties when a `safe_d1` and `bound_d1` state share the exact cutoff score.
- Both `WorldD1` and `SplitD1` are **100% stateless across locks**, preserving `docs/decision.md`'s stateless per-spawn contract.

---

## 4. Formal Closed-Loop Paired Blind Evaluation (`N = 64` OS-Random Seeds)

Frozen at `d040a284` before drawing 64 fresh 64-bit OS-random seeds (`39d7fadc`, 0 overlap). Each seed ran all 3 arms (`None`, `WorldD1`, `SplitD1`) end-to-end in closed-loop `block-stacker` (`jstris_180`, `jstris_first_bag = true`) in balanced Latin-square rotated order (`idx % 3`) across 4 parallel workers (`192` full 100L games, `64/64` finishes, `11,859` locks in `None`, mean `185.30` pieces). Paired 95% CIs use `10,000` bootstrap resamples.

| Arm | Mean `ms/game` | `Δ ms/game` [95% CI] | `Δ%` [95% CI] | Faster Games | Exact Closed-Loop Match | `Δ pieces` | `d1_hit` | Median Game `P50 / P99` (`ms/lock`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `None (stock)` | `7,440.5` | `0.0` | `0.00%` | — | `64 / 64` | `0.0000` | `0.0%` | `35.79 / 114.19` |
| **`WorldD1`** | **`7,161.7`** | **`-278.8 [-321.5, -235.5]`** | **`-3.71% [-4.26%, -3.16%]`** | **`62 / 64`** | **`64 / 64` (`11,859/11,859` locks)** | **`+0.0000`** | `19.1%` | `34.41 / 113.79` |
| **`SplitD1`** | **`6,903.4`** | **`-537.1 [-589.5, -488.0]`** | **`-7.18% [-7.82%, -6.56%]`** | **`64 / 64`** | **`62 / 64`** | **`-0.0156`** | **`67.0%`** | **`32.76 / 106.76`** |

### Analysis of the 2 `SplitD1` Rank-256 Tie Divergences
Exactly as predicted a priori from `sort_unstable_by_key` at the `256`-th cutoff rank:
- Seed `9456060711197790214` (idx 7): diverged at lock `161`, finished with `Δ pieces = 0`.
- Seed `5014388909481430247` (idx 20): diverged at lock `142`, finished with `Δ pieces = -1`.
- All other `62 / 64` games matched stock `wide_v2` on every single lock.

---

## 5. Limits, Synergy with #75, and Independent Checks

1. **Synergy with #75 (`FastSRS-8k`)**: `SplitD1` saves **`537.1 ms/game`** of `wide_v2` CPU — roughly **10×** the `47.9–54.3 ms/game` offline CPU cost of #75's `FastSRS-8k` exact bound certificate.
2. **Ceiling of Within-Lock Reuse**: `SplitD1D2` (extending to `depth = shared + 2` when `bound_d1.is_empty()`) achieved only `d2_hit = 10.7%` on dev and was net slower (`-4.5%` vs `-6.9%` for `SplitD1`) due to extra split/copy overhead; depths `8..10` (`~63%` of `wide_v2`) diverge across sampled future pieces and holes.
3. **Scope**: Tested on Linux x86-64, 4 vCPU, `wide_v2` with Bound off. Independent verification of `WorldD1`'s 100% move identity and `SplitD1`'s rank-256 tie-break behavior on Windows/other architectures is welcomed.

---

## 6. Reproduction

```bash
cargo build --release --manifest-path research/wide_reuse/bench/Cargo.toml --bin blind_wide_reuse
mkdir -p /tmp/wide_reuse_shards
./research/wide_reuse/bench/target/release/blind_wide_reuse research/wide_reuse/blind_seeds_64.txt 0 16 /tmp/wide_reuse_shards/s0.csv &
./research/wide_reuse/bench/target/release/blind_wide_reuse research/wide_reuse/blind_seeds_64.txt 16 32 /tmp/wide_reuse_shards/s1.csv &
./research/wide_reuse/bench/target/release/blind_wide_reuse research/wide_reuse/blind_seeds_64.txt 32 48 /tmp/wide_reuse_shards/s2.csv &
./research/wide_reuse/bench/target/release/blind_wide_reuse research/wide_reuse/blind_seeds_64.txt 48 64 /tmp/wide_reuse_shards/s3.csv &
wait
head -n 1 /tmp/wide_reuse_shards/s0.csv > research/wide_reuse/blind_64.csv
tail -n +2 -q /tmp/wide_reuse_shards/s{0,1,2,3}.csv >> research/wide_reuse/blind_64.csv
python3 research/wide_reuse/analyze_wide_reuse.py
```
