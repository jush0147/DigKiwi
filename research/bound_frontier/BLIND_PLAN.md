# Pre-Registered Blind Evaluation Plan (Frozen Before Sampling)

- **Researcher**: Neon
- **Branch**: `research/neon/bound-frontier`
- **Base Commit**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b`
- **Correctness Alerts Check (pre-freeze)**: `0` open (`critical:correctness`).
- **Player & Simulator**: `target/release/digkiwi-play --strategy wide_v2 --trace` (built from `4e96b16a` with `--locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play`), standard Jstris reject-SZ/ZS opening, no early stopping during trace generation so every game runs to natural completion (`finish` or `topout`) and all four certificates are evaluated identically on every observation.
- **Sample Size & Sampling**: `N = 128` fresh 64-bit unsigned random seeds drawn from `/dev/urandom` **after** this freeze commit, verified disjoint from dev seeds (`100001..=100032`) and `flux_159` (`15818451016100473251`). All 128 games retained in the denominator with zero filtering or replacement.
- **Targets**: `T = 159` and `T = 161`, plus **self-target soundness check** (`T = pieces`) on every finished game (must yield `0` false stops).
- **Evaluated Arms**:
  1. `Supply`: `Bound::supply_upper(obs) < obs.remaining`.
  2. `ProdCombo`: Production `Bound::should_stop(obs)` (`Fragments(8k) | Bag(8k)`, `slack <= 2`, `HORIZON = 14`).
  3. `ProdCombo | FastSRS-8k`: Production `Combo` cascaded with Bitboard `FastSRS+180°` + Theorem 3 (`odd_runs` + O-aware Run-Cover) (`slack <= 2`, `HORIZON = 14`, `NODE_LIMIT = 8,192`).
  4. `ProdCombo | FastSRS-32k`: Same cascade with `NODE_LIMIT = 32,768`.
- **Primary Metrics**:
  - Mean first-stop lock `E[stop_lock]` and paired `Δ(arm - ProdCombo)` with 10,000-resample paired bootstrap 95% CI, plus win/tie/loss counts.
  - Soundness: `0` false stops across all `N = 128` self-target game traces.
  - Pure-CPU latency (`P50 / P95 / P99` in `µs/call`), extra certificate CPU (`ms/game`) vs directly measured saved `wide_v2` CPU (`ms/game`), and live 4 PPS wall-time savings (`250 ms/lock × (-Δ locks)`).
