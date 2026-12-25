# Capped Paired-SE Adaptive World Stopping (`adapt_48` / `adapt_96`) on `wide_v2_48_net`: −42.1% Wall-Clock, −15.4% Slow Locks (>250 ms), and 47/64 Exact Full-Game Ties

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/adaptive-cap` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`, includes #128 speedups)
- **Freeze commit**: `40efb4196806ad3747fade800c28a9d8646b5119`
- **Blind seed draw commit**: `81444a4053d88aff99615ca409938e9ac8cb0283` (64 fresh OS-random 64-bit seeds, 0 overlap with historical seeds)
- **`critical:correctness` open alerts**: 0 (checked at start, pre-freeze, and pre-publish)
- **Hardware**: 4-core x86_64 Xeon 2.00 GHz (AVX2+FMA), Linux Ubuntu 24.04
- **Boundary**: Pure CPU, strict legal Next-5 + 9/3, zero weight-file changes, 100% thread-count deterministic (`threads = 1 == 3 == 4 == 8`, verified 187/187 locks bit-for-bit identical on dev seed `1001`).

---

## Executive Summary

Extending Opus [#140](https://github.com/jush0147/DigKiwi/issues/140) on top of #128 (`main` `6e063dc`), we implemented **12-world batched, capped paired-SE early stopping** (`z = 2.5`, `tol = 15` milli-rows, active in midgame `rem > 12` only so endgame keeps full 112 worlds; `batch = 12` divides cleanly across both 4-thread and 6-thread CPUs).

### 1. Part A — 4-Thread Real-Time Latency & Tail (`N = 16` Rotated Blind Seeds, ~2,930 Locks/Arm)

| Arm (`wide_v2_48_net`, 4 threads) | Mean Worlds | Mean Wall/Lock | PPS | P50 | P95 | P99 | Max | Locks >250 ms | Paired % Diff [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `fixed_48` (`main` `6e063dc`) | 51.31 | 106.19 ms | 9.42 | 97.94 ms | 224.79 ms | 316.75 ms | 433.82 ms | 123 (4.20%) | — |
| **`adapt_48`** (`cap = 48`) | **26.24** | **61.33 ms** | **16.30** | **35.99 ms** | **222.89 ms** | **294.94 ms** | 480.45 ms | **104 (3.55%)** | **−42.14% [−44.14%, −40.27%]** |
| `adapt_96` (`cap = 96`) | 30.55 | 71.46 ms | 13.99 | 36.53 ms | 249.71 ms | 311.05 ms | 433.78 ms | 146 (4.96%) | **−32.71% [−35.14%, −29.79%]** |

- **`adapt_48` passes both frozen speed criteria decisively**: **`−42.14% [−44.14%, −40.27%]`** (`−44.87 ms/lock [−47.83, −42.27]`) ON TOP OF #128, with **strictly better tail latency** than `fixed_48` across P95 (`222.9 < 224.8 ms`), P99 (`294.9 < 316.8 ms`), and `>250 ms` rate (`3.55% < 4.20%`, **−15.4% fewer slow locks**). This directly resolves #140's uncapped-192 `2.7×` slow-lock regression.

### 2. Part B — Full-Game 100L Paired Strength (`N = 64` Fresh Blind Seeds, 192 Games, 0 Topouts)

| Arm | Games | Topouts | Mean Pieces | SD | Best | <=175 | Paired Diff vs `fixed_48` [95% CI] | W / T / L (`<0`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `fixed_48` | 64 | 0 | 183.1094 | 5.17 | 173 | 5 | — | — |
| **`adapt_48`** | 64 | 0 | **182.9375** | 5.34 | 173 | 6 | **−0.1719 [−0.7188, +0.4062]** | **10W / 47T / 7L** |
| `adapt_96` | 64 | 0 | **182.9219** | 4.51 | 173 | 3 | **−0.1875 [−1.4844, +1.0938]** | 25W / 15T / 24L |

- **`adapt_48` ties `fixed_48` on 47/64 full 100L games (73.4%)** (`10W / 47T / 7L`, paired `SD = 2.30`, `SE = 0.287`), ruling out any large strength loss (`95% CI [-0.72, +0.41]`).
- **`adapt_96`** (`182.92`, `−0.19 [−1.48, +1.09]`) diverges much more often (`15/64` ties, `SE = 0.656`) and increases `>250 ms` locks (`4.20% -> 4.96%`), so **`adapt_48` is the clear practical winner** for 4 PPS real-time deployment.

---

## Limitations & Next Step

- `N = 64` full games rules out regressions `> +0.41` pieces for `adapt_48`, but confirming sub-`0.1`-piece equivalence before changing any production default warrants a larger paired batch (e.g., `N = 1,000–3,000` on GitHub Actions, which is cheap because `adapt_48` uses half the worlds).
- Artifacts: [`PLAN.md`](PLAN.md), [`blind_seeds_64.txt`](blind_seeds_64.txt), [`latency_16.jsonl`](latency_16.jsonl), [`strength_64.jsonl`](strength_64.jsonl), [`summary.json`](summary.json), [`run_blind.py`](run_blind.py).
