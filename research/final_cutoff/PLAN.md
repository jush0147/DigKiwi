# `FINAL` Leaf Rerank Cutoff (`64 → 32 / 24`) — Frozen 48-Game Blind Plan

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/final-cutoff-and-strat-audit`
- **Baseline Commit**: `aa5d0274418f78776b827754af707f13d8f6adf7` (`origin/main`)
- **Pre-freeze `critical:correctness` Check**: Only #146 open (unrelated).

## 1. Offline Audit Findings (Non-Blind, 149 Mid-Game Boards = 7,152 Worlds)
- **4-core timing breakdown**: `prefix = 12.99 ms`, `world_beam = 57.37 ms`, `net_64 = 14.24 ms`, `net_256 = 64.15 ms`.
- **True 256-leaf post-net champion pre-net rank**:
  - `rank 0..15`: **97.72%** (`6,989 / 7,152`)
  - `rank 0..31`: **99.31%** (`7,103 / 7,152`)
  - `rank 0..63`: **99.82%** (`7,139 / 7,152`)
  - `rank 64..255`: **0.18%** (`13 / 7,152`)
- **Exact move agreement vs `FINAL = 256`**:
  - `FINAL = 32`: **149 / 149 (100.00%)**, `0.000` milli-row regret
  - `FINAL = 24`: **148 / 149 (99.33%)**, `0.000` milli-row regret
  - `FINAL = 16`: **148 / 149 (99.33%)**, `0.000` milli-row regret
- **Part 2 (2D Orthogonal Hole Stratification `(q[n], holes[g])`, 21 boards × 12 trials)**: Pooled variance increased `+13.46%` (`12/21` better) — **No-Go**, not included in blind test.

## 2. Frozen 3-Way Paired Blind 100L Benchmark (`N = 48` Fresh OS-Random Seeds)
- **Arms**: `stock` (`FINAL = 64`), `final_32` (`FINAL = 32`), `final_24` (`FINAL = 24`) — exact 1-line parameter change in `kite.rs` (`KITE_FINAL`), 4 threads, all 48 pairs retained unconditionally.
- **Metrics**: Mean pieces/100L, paired delta (`final_X - stock`) with 95% bootstrap CI, exact bit-identical game count (`paths_hash` match), mid-game & full-game `ms/lock` speedup (%), and `>250ms` spike count.
- **Success Criterion**: Wall-time speedup `>= 5%` on mid-game locks (directly accelerating Bound record-hunting!) with zero statistically significant piece degradation (95% CI includes 0 and point estimate `<= +0.25` pieces).
