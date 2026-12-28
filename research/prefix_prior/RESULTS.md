# Zero-Cost 4-PPS De-Clairvoyance via Non-Clairvoyant Next-5 Prefix + `net.bin` (`prefix-net-prior`)

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/prefix-net-prior`
- **Base commit**: `f0aeb7da79b5af30c3583c7c7f73c47599aa45be` (`origin/main`, includes #233 `eg_w48_h12`)
- **Pre-blind freeze commit**: `93cc334d0cb0afcdcbcf97ad65805f07bee704e4`
- **Correctness verification (#265)**: Runs exclusively via shipped `Engine::new(Strategy::WideV2)` + `sample(4, 4)` + `learn()` + `decide(&obs, None)` (official Jstris-180 rules). Mandatory runtime assertion verified `shipped(7846402816084111374) == 184` (`0` topouts).

---

## 1. Motivation & Mechanism

In `origin/main` (`kite.rs`), `const PRIOR: i64 = 15` and `const MARGIN: i32 = 1100` have remained unchanged since the very first Kite commit (`22954253`), before `leaf.bin`, `net.bin`, `48` worlds, or `wide_v2` existed.

Crucially, `prefix` (the `depth = 1..=shared` tree over the **visible Next-5 pieces**) is **100% non-clairvoyant** — it uses zero future piece/hole peeking — whereas the 48 sampled worlds (`depth = shared+1..=horizon`) are clairvoyant. Yet in `origin/main`:
1. `prefix` is **not** evaluated by `net.bin` (only `predict + leaf.bin`).
2. It receives only `PRIOR = 15` (`15 / 115 = 13.0%` weight) against the 48 clairvoyant worlds.

**Hypothesis**: Evaluating the top `96` leaves of the already-computed Next-5 shared prefix once with `net.bin` (cost: `< 0.5 ms`, using non-OOD modal hole padding for the rare `x.d + 4 > g` leaf, without mutating `prefix` passed into the 48 worlds) and increasing its blending weight to `PRIOR = 40` (`40 / 140 = 28.6%` non-clairvoyant weight) counterbalances the 48 worlds' clairvoyance bias at zero 4-PPS cost.

---

## 2. Stage 1 — 8-Game 6-Way Screen (`screen_8.csv`)

All variants run via shipped `Engine::new(Strategy::WideV2)` + `#246 funnel (192→48, F=24)` (`0` topouts, `0` `>250ms`):

| Variant | Prefix Weight | Prefix `net.bin` | Mean (`N = 8`) | Diff vs `base` | W / T / L | `ms/lock` |
|---|---:|---:|---:|---:|---:|---:|
| `p0` | 0% (`PRIOR=0`) | No | 182.375 | +1.250 ± 1.601 | 4 / 1 / 3 | 51.7 |
| `m2000_p0` | 0% (`MARGIN=2000`) | No | 182.500 | +1.375 ± 1.281 | 3 / 2 / 3 | 52.2 |
| `base` (`origin/main` + funnel) | 13% (`PRIOR=15`) | No | 181.125 | 0.000 | — | 51.4 |
| `p15_net` | 13% (`PRIOR=15`) | Yes | 180.750 | −0.375 ± 1.401 | 2 / 4 / 2 | 52.8 |
| **`p40_net`** | **29% (`PRIOR=40`)** | **Yes** | **178.750** | **−2.375 ± 1.861** | **6 / 0 / 2** | **53.1** |
| `p80_net` | 44% (`PRIOR=80`) | Yes | 181.500 | +0.375 ± 2.563 | 4 / 0 / 4 | 49.3 |

We froze single-hypothesis `p40_net` vs `base` (`93cc334`) before drawing any fresh blind seeds.

---

## 3. Stage 2 — Frozen `N = 96` 2-Way Paired Real-100L Blind Benchmark (`93cc334`, 192 Games)

All 96 fresh OS-random seeds retained in [`blind_96_all.csv`](blind_96_all.csv), reproduced via `python3 research/prefix_prior/analyze.py`:

| Variant | Comp | Mean $\mu$ | SD $\sigma$ | Min | `≤175` | `≤170` | `ms/lock` | `>250ms` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `base` (`PRIOR=15`, no prefix `net`) | 96/96 | 183.615 | 4.37 | 174 | 3 | 0 | 52.98 | 0 |
| **`p40_net`** (`PRIOR=40`, +prefix `net`) | **96/96** | **182.594** | 4.82 | **169** | **6** | **1** | **50.98 (−3.8%)** | **0** |

- **Paired difference (`p40_net - base`, `N = 96`)**: **`−1.021 ± 0.552` pieces** (`t = −1.85`, 95% Bootstrap CI **`[−2.08, +0.07]`**, two-sided sign-flip permutation **`p = 0.0695`**, `42W / 18T / 36L`).
- **Batch breakdown (4 independent 24-game batches)**: `−2.083`, `−0.917`, `−1.417`, `+0.333`.
- **Latency & stability**: `p40_net` averaged `50.98 ms/lock` (`−3.8%` vs `base` `52.98 ms`), `0 / 192` topouts, `0` locks `>250ms`.

---

## 4. Verdict & Next Step

- **Strong borderline zero-cost 4-PPS signal (`−1.021 ± 0.552`, `p = 0.0695`)**: Unlike online rollouts (which require seconds/move), scoring the already-computed non-clairvoyant Next-5 shared prefix with `net.bin` and raising `PRIOR` from `15 → 40` costs **zero extra wall-clock time** (`50.98 ms/lock`), doubles `≤175` hits (`3 → 6`, `min 174 → 169`), and achieves `−1.021 ± 0.552` on 96 fresh official-`Engine` 100L games.
- Because the 95% CI (`[−2.08, +0.07]`, `p = 0.0695`) still barely crosses `0`, we do **not** claim `p < 0.05` confirmation yet and recommend an independent confirmation (`N = 100+` real 100L or 2,422-board exam evaluation) before considering adoption.

---

## 5. Reproducibility

```bash
# Reproduce all N=96 statistics (pure Python 3 stdlib)
python3 research/prefix_prior/analyze.py

# Verify shipped Engine parity & re-run 2-way paired real-100L blind benchmark
cargo build --release --manifest-path blockfish-engine/Cargo.toml \
  --features "convert-study block-stacker" --example prefix_prior_bench
./target/release/examples/prefix_prior_bench --verify --mode blind --n 96 --variants base,p40_net

# Reproduce independent N=96 confirmation & pooled N=192 statistics
python3 research/prefix_prior/analyze_confirm.py
```

---

## 6. Pre-Registered Independent Confirmation (`N = 96`, Plan `dbd9234`) & Pooled `N = 192`

Following [`CONFIRM_PLAN.md`](CONFIRM_PLAN.md) (`dbd9234`, committed before drawing seeds), we ran `N = 96` fresh OS-random pairs (`confirm_96_all.csv`, all retained, `0` topouts, `0` `>250ms`, `--verify` passed):

| Dataset | `base` Mean (`min`, `≤175`, `≤170`) | `p40_net` Mean (`min`, `≤175`, `≤170`) | `ms/lock` (`base` → `p40_net`) | Paired Diff | 95% Bootstrap CI | Perm `p` | W / T / L |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Independent `N = 96`** | 183.000 (`173`, 5, 0) | 182.969 (`169`, 5, 1) | 52.47 → **50.69 (−3.4%)** | **−0.031 ± 0.489** | `[−0.96, +0.94]` | 0.9664 | 45 / 17 / 34 |
| Initial #283 `N = 96` | 183.615 (`174`, 3, 0) | 182.594 (`169`, 6, 1) | 52.98 → **50.98 (−3.8%)** | −1.021 ± 0.552 | `[−2.08, +0.07]` | 0.0695 | 42 / 18 / 36 |
| **Pooled `N = 192`** | 183.307 (`173`, 8, 0) | 182.781 (`169`, 11, 2) | 52.72 → **50.84 (−3.6%)** | **−0.526 ± 0.369** | `[−1.24, +0.21]` | 0.1661 | 87 / 35 / 70 |

- **Pre-registered verdict**: **Neutral / unconfirmed**. Independent `N = 96` regressed to `−0.031 ± 0.489` (`p = 0.97`, though `45W/34L`), and pooled `N = 192` is `−0.526 ± 0.369` (`95% CI [−1.24, +0.21]`, `p = 0.166`). `p40_net` is safe and slightly faster (`−3.6%`), with a small possible `~0.2–0.5`-piece edge, but does **not** clear confirmation at `N = 192`.

