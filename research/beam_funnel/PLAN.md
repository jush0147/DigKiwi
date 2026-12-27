# `world_beam` Funnel & Width Geometry Speedup — Frozen 48-Game 4-Way Blind Plan

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/beam-funnel-speedup`
- **Baseline Commit**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Pre-freeze `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Offline 150-Board Pareto Audit (`beam_funnel_audit.rs`, 4 cores)
| Config | Exact Move Agree vs `stock` | Mid-Game `ms/lock` | Speedup |
|---|---:|---:|---:|
| `stock_w256_f64` | 100.00% | 85.91 ms | +0.00% |
| `w256_f24` (#245) | 100.00% | 76.10 ms | −11.42% |
| `w256_last48_f24` | 100.00% | 73.84 ms | −14.05% |
| **`funnel_256_48_f24`** | **100.00%** | **60.85 ms** | **−29.17%** |
| **`funnel_192_48_f24`** | **100.00%** | **50.18 ms** | **−41.59%** |
| **`w128_last48_f24`** | **100.00%** | **42.83 ms** | **−50.14%** |

## 2. Frozen 48-Game 4-Way Paired 100L Blind Benchmark (`blind_seeds_48.txt`)
- **Arms** (all 4 threads, `rem <= 12` untouched so gains are 100% orthogonal to #233 `eg_w48_h12`):
  1. `stock`: `width = 256, FINAL = 64` (exact `origin/main`)
  2. `funnel_256_48`: linear funnel `256 → 48` across `depth = shared+1..=horizon`, `FINAL = 24`
  3. `funnel_192_48`: linear funnel `192 → 48` across `depth = shared+1..=horizon`, `FINAL = 24`
  4. `w128_last48`: uniform `width = 128`, last layer `w = 48`, `FINAL = 24`
- **Retain all 48 × 4 = 192 games unconditionally.**
- **Success Criterion**: Mid-game wall-time speedup `>= 25%` (`>= 1.33×` throughput) with zero statistically significant piece degradation (95% CI includes 0 and point estimate `<= +0.35` pieces).
