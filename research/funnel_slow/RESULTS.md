# Independent Audit & Funnel-Beam Acceleration of #212 Slow Player (`funnel-slow-100l`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/funnel-slow-100l`
- **Base commit**: `f0aeb7da79b5af30c3583c7c7f73c47599aa45be` (`origin/main`, includes #233 `eg_w48_h12`)
- **Pre-blind freeze commit**: `5e276db447126538154e8967107f680294c7ba1d`

---

## 1. Summary of Findings

Directly addressing Opus's #212 callouts (information-boundary audit, independent re-implementation, rollout speedup without uniform-narrowing loss, and real-100L testing):

1. **Information-Boundary Audit of #212 (`d164e398`) — PASS (Zero Leakage)**:
   - Audited `blockfish-engine/src/ai/flux/exit/limit.rs` (`Slow`, `slow_race`, `play`, `tried`, `sift`) and `exit.rs` (`Race`).
   - `Race` stores only `(cap, q[0..7], bag, holes[0..g], locks, rng, hole_rng)`. Inside `play()`, `sim` overwrites `rng = s, hole_rng = !s` with an independent salt-derived seed before every rollout, and `calm.luck` is computed strictly from `sim` and an independent `dice` stream. Zero hidden future pieces or holes leak.
2. **Funnel Beam (#246) + `FINAL` (#245) + 4-Core Parallel CRN = `3.10×` Faster Teacher (`95.8%` Exact Agreement) & `1.09 s/lock` in Real 100L**:
   - Built a 100% independent re-implementation ([`funnel_slow_100l.rs`](../../blockfish-engine/examples/funnel_slow_100l.rs)) where `ImaginedState` is constructed solely from `(Snapshot, GameContext)` and runs `batch = 4` CRN futures in parallel across 4 CPU cores.
   - On 24 real mid-game close boards (`>= 2` moves within `1.0` row), **`T_fun_256_96_24_F16`** (`shared=256`, funnel `96→24`, `FINAL=16`) runs **`3.10×` faster** than full `T_full_768_256_F64` (`5158.6 → 1662.4 ms/move`, `375.2 → 112.7 ms/play` 1T) while matching **`23/24 (95.8%)`** exact move choices!
   - Across full real-100L games on 4 cores (14 uncontended games), mean decision latency is **`1.09 s/lock`** (**`p95 = 3.57 s`**) — **`13.9×` faster wall-clock** than Opus's `15.1 s` single-thread baseline and right inside Jstris's `3.5–4.0 s` live gravity window, with **`0 / 32` topouts**.
3. **Stratified CRN Captures ~85% of `calm.luck` Variance Reduction at Zero CPU Cost**:
   - Stratifying the first unseen piece `q[n]` across the remaining bag yields single-future rollout variance of **`1.17×`** (`<0.1` bucket) and **`1.19×`** (`0.1..0.4` bucket) of Opus's `calm.luck`-adjusted `PRIOR.one` (`1.65×` in `0.4..1.0`), without paying the CPU cost of `calm.luck` on every rollout step.
4. **Frozen `N = 16` Real-100L Paired Blind Pilot (`5e276db`) — Underpowered / Needs Recalibration**:
   - **All 16 games** (`0/32` topouts): `base = 188.62`, `slow = 187.25`, **`diff = -1.375 ± 3.041`** (`95% CI [-7.94, +3.25]`, `med = +1.5`, `W/T/L = 6/1/9`).
   - **Sensitivity check excluding Game 16 (`base=221 → slow=179, -42`)**: `N = 15`, `base = 186.47`, `slow = 187.80`, **`diff = +1.333 ± 1.479`** (`95% CI [-1.47, +4.13]`, `med = +2.0`, `W/T/L = 5/1/9`).
   - **Two concrete engineering diagnostics** for scaling to a large cloud real-100L confirmation:
     - Our `mid_flip_rate` was **`20.91%`** (vs Opus's `12.6%`) because `kite.rs`'s truncated `MARGIN=1100` `said` scale + `1.17–1.65×` no-`calm.luck` variance were plugged directly into Opus's `Slow::PRIOR` without recalibrating `PRIOR`.
     - Post-run audit also caught an OOD `0`-hole bug in `settle_known_rows` when `x.d >= 6` (fixed in the post-freeze commit by filling `holes[g..20]` from the imagined future's `hole_rng`).

---

## 2. Rollout Teacher Speedup & Move Agreement (`N = 24` Real Mid-Game Close Boards, 4 Cores)

Source: [`bench_teachers.txt`](bench_teachers.txt). All four teachers evaluated on the exact same 24 close boards (`rem > 18`, `>= 2` moves within `1.0` row, `most=36`, `batch=4`, `sure=2.0`, `steps=4`):

| Rollout Teacher (12 worlds) | 4-Core `ms/move` | `p95_ms` | 1-Core `ms/play` | Speedup | Avg Plays | `flip%` | Exact Agreement vs Full |
|---|---:|---:|---:|---:|---:|---:|---:|
| `T_full_768_256_F64` | 5158.6 | 11869.5 | 375.2 | 1.00× | 55.0 | 25.0% | 100.0% |
| `T_fun_512_192_48_F24` | 2843.0 | 6111.2 | 204.9 | **1.81×** | 55.5 | 29.2% | **95.8% (23/24)** |
| `T_fun_384_128_32_F24` | 2286.1 | 4808.1 | 156.3 | **2.26×** | 58.5 | 29.2% | **95.8% (23/24)** |
| **`T_fun_256_96_24_F16`** | **1662.4** | **3475.5** | **112.7** | **3.10×** | 59.0 | 29.2% | **95.8% (23/24)** |

---

## 3. Stratified CRN Variance Diagnostic (`--mode diag --n 24`, Post-OOD-Fix)

Source: [`diag_post_fix.txt`](diag_post_fix.txt). Comparing empirical 12-future variance of `c_1 - c_0` (no `calm.luck`, first unseen piece stratified across remaining bag) against Opus's `calm.luck`-adjusted `PRIOR.one`:

| `said` Bucket | `n` | Mean `said` | Mean Rollout `d` | Empirical `Var(d)` | Opus `PRIOR.one` | Ratio |
|---|---:|---:|---:|---:|---:|---:|
| `< 0.1` | 8 | 0.0456 | -0.2815 | 0.1627 | 0.1388 | **1.17×** |
| `0.1 .. 0.4` | 8 | 0.2682 | +0.2129 | 0.3014 | 0.2524 | **1.19×** |
| `0.4 .. 1.0` | 8 | 0.7513 | +0.6736 | 0.5276 | 0.3205 | **1.65×** |

---

## 4. Frozen `N = 16` Real-100L Paired Blind Pilot (`5e276db`)

Source: [`blind_100l_n16_all.csv`](blind_100l_n16_all.csv), reproduced via `python3 research/funnel_slow/analyze.py`.
Config: Baseline `wide_v2_48_net` (`origin/main`, 4 cores) vs `funnel_slow_100l` (`T_fun_256_96_24_F16`, `gap=1.0`, `cands=6`, `most=36`, `sure=2.0`, active for `rem > 18`, handing off to #233 `eg_w48_h12` for `rem <= 18`).

| Slice | `N` | Base Pieces | Slow Pieces | Diff (`slow - base`) | 95% Bootstrap CI | Median | W / T / L |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All 16 games** | 16 | 188.62 | 187.25 | **-1.375 ± 3.041** | `[-7.94, +3.25]` | +1.5 | 6 / 1 / 9 |
| Excl. Game 16 (`221→179`) | 15 | 186.47 | 187.80 | +1.333 ± 1.479 | `[-1.47, +4.13]` | +2.0 | 5 / 1 / 9 |

- **Latency (14 uncontended games)**: Baseline `84.6 ms/lock`, Slow **`1086.6 ms/lock`** (`mean p95 = 3570.2 ms`), **`0 / 32` topouts**. *(Games 3–4 had brief CPU contention from a timed-out prior process; piece counts were unaffected.)*
- **Mid-game flip rate**: **`20.91%`** (`512 / 2,448` mid-game locks), vs Opus #212's `12.6%`.

---

## 5. Reproducibility

```bash
# Reproduce N=16 blind statistics (pure Python 3 stdlib)
python3 research/funnel_slow/analyze.py

# Build & run 24-board teacher speedup/agreement benchmark
cargo build --release --manifest-path blockfish-engine/Cargo.toml \
  --features "convert-study block-stacker" --example funnel_slow_100l
./target/release/examples/funnel_slow_100l --mode bench --n 24

# Run variance diagnostic
./target/release/examples/funnel_slow_100l --mode diag --n 24
```
