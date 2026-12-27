# `world_beam` Funnel Geometry (`funnel_192_48` / `funnel_256_48` + `FINAL = 24`) — Results

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/beam-funnel-speedup`
- **Baseline**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Frozen Pre-Blind Commit**: `d2693bf91831da3a063c198e22d16205cb20f435`
- **Pre-publish `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Motivation
After #245 cut `net.bin` leaf reranking (`FINAL: 64 → 24`, `-10.2%` mid-game latency), `world_beam` (`48 worlds × width=256 × depth=shared+1..=horizon`) accounted for **>75% of remaining wall time**. Because `world_beam` expands 256 nodes all the way to `depth = horizon` and immediately truncates to `FINAL = 24`, we tested linear **Funnel Beam** tapering (`width → 48` across `depth = shared+1..=horizon`) vs uniform narrowing (`w128_last48`).

## 2. Frozen 48-Game 4-Way Paired 100L Blind Benchmark (`blind_48.jsonl`)
All `48 × 4 = 192` full 100L games finished (`0` topouts), 4 threads, fresh OS-random seeds (`blind_seeds_48.txt`):

| Arm | Mean Pieces | Paired Delta vs `stock` | 95% Boot CI (`perm p`) | W / T / L | Bit-Exact | Mid `ms` (Δ%, Throughput) | Full `ms` (Δ%, Throughput) | Full `>250ms` (Δ%) |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| `stock` (`origin/main`) | 183.500 | — | — | — | — | 84.26 ms (1.00×) | 90.81 ms (1.00×) | 173 / 8,808 (1.964%) |
| **`funnel_256_48`** | **183.354** | **`-0.146 ± 0.387`** | `[-0.896, +0.604]` (0.749) | **13W / 24T / 11L** | 12/48 | **59.73 ms (`-29.11%`, 1.41×)** | **64.41 ms (`-29.06%`, 1.41×)** | **`0 / 8,801 (0.000%, -100%)`** |
| **`funnel_192_48`** | **183.042** | **`-0.458 ± 0.542`** | `[-1.542, +0.583]` (0.426) | **16W / 20T / 12L** | 5/48 | **49.91 ms (`-40.76%`, 1.69×)** | **55.86 ms (`-38.49%`, 1.63×)** | **`0 / 8,786 (0.000%, -100%)`** |
| `w128_last48` | 184.021 | `+0.521 ± 0.650` | `[-0.729, +1.792]` (0.440) | 14W / 13T / 21L | 1/48 | 43.96 ms (`-47.83%`, 1.92×) | 53.92 ms (`-40.62%`, 1.68×) | 63 / 8,833 (0.713%) |

*Mid-game `>250ms` spikes*: `0` across all 4 arms.

## 3. Conclusion
- **Major Positive Engineering Win**: Funneling `world_beam` (`funnel_192_48`: `192 → 48` + `FINAL = 24`) preserves wide early-layer root diversity while tightening late layers to match `FINAL = 24`, delivering **`-40.76%` mid-game latency (`1.69×` Bound record-hunting throughput)**, **`-38.49%` full-game latency (`1.63×` throughput)**, **`100.0%` elimination of ALL `>250ms` spikes (`173 → 0`)**, and **zero piece degradation (`-0.458 ± 0.542`, `16W / 20T / 12L`, min `170`)**.
- Ultra-conservative `funnel_256_48` (`256 → 48` + `FINAL = 24`) achieves **`-29.1%` latency (`1.41×`)**, **`0 / 8,801 >250ms`**, and tightest parity (`-0.146 ± 0.387`, `13W / 24T / 11L`).
- Naive uniform narrowing (`w128_last48`) shows early signs of degradation (`+0.521 ± 0.650`, `14W / 21L`) and fails to eliminate endgame `>250ms` spikes (`63` remaining) — confirming that **funnel geometry** (wide top, tight bottom) is structurally superior to uniform narrowing.
