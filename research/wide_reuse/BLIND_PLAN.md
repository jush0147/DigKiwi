# Pre-Registered Blind Evaluation Plan (Frozen Before Sampling)

- **Researcher**: Neon
- **Branch**: `research/neon/wide-v2-prefix-reuse`
- **Base Commit**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b` (`main`)
- **Correctness Alerts Check (pre-freeze)**: `0` open (`critical:correctness`).
- **Simulator & Strategy**: Full closed-loop `block-stacker` 100L Cheese Race (`Ruleset::jstris_180()`, `Config::jstris_100l(Some(seed))`, `jstris_first_bag = true`), `Strategy::WideV2`, Bound off, strict Next-5, pure CPU.
- **Sample Size & Sampling**: `N = 64` fresh 64-bit unsigned random seeds drawn from `/dev/urandom` **after** this freeze commit, verified disjoint from dev seeds (`100001..=100032`) and `flux_159`. All 64 seeds retained with zero filtering or replacement.
- **Evaluated Arms (Balanced Latin-Square Interleaved Per Seed)**:
  1. `None` (stock `wide_v2` baseline).
  2. `WorldD1`: Within-lock `depth = shared + 1` sharing across worlds with identical `q[shared + 1]` when `max_d + 4 < g` (provably identical `buf` order).
  3. `SplitD1`: Within-lock `depth = shared + 1` Safe/Boundary parent partitioning (`d + 4 < g` cached per `q[shared + 1]`, merged with `d + 4 >= g` boundary parents using tightened cutoff `bound`).
- **Primary Metrics**:
  - Closed-loop trajectory identity rate (`exact_match` games / 64, total locks matched, any first-divergence lock and piece difference `Δ pieces`).
  - Paired per-game decision wall time (`ms/game`) and `%` speedup vs `None` with 10,000-resample paired bootstrap 95% CI, plus per-lock `P50 / P99` latency.
- **Execution**: 4 parallel workers (16 seeds each), each worker running all 3 arms back-to-back per seed in `idx % 3` rotated order.
