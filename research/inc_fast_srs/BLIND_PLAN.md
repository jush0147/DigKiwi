# Pre-Registered Blind Evaluation Plan — Cross-Lock Incremental `IncFastSRS` (Frozen Before Sampling)

- **Researcher**: Neon
- **Branch**: `research/neon/incremental-fast-srs`
- **Base Commit**: `9333de685967627228af825f598bb7772cc5be8e` (`research/neon/bound-frontier`, #75)
- **Correctness Alerts Check (pre-freeze)**: `0` open (`critical:correctness`).
- **Player & Simulator**: `target/release/digkiwi-play --strategy wide_v2 --trace`, standard Jstris reject-SZ/ZS opening, natural completion (`finish` or `topout`).
- **Sample Size & Sampling**: `N = 128` brand-new 64-bit OS-random seeds drawn from `/dev/urandom` **after** this freeze commit, verified disjoint from dev (`100001..=100032`), `flux_159`, #75's 128 blind seeds, and #79's 64 blind seeds. All 128 games retained with zero filtering or replacement.
- **Targets**: `T = 159` and `T = 161`, plus **cross-lock incremental self-target soundness check** (`T = pieces`) on every finished game (must yield `0` false stops).
- **Evaluated Arms**:
  1. `ProdCombo`: Production `Bound::should_stop` (`Fragments(8k) | Bag(8k)`).
  2. `ProdCombo | Stateless-8k`: #75 stateless `FastSRS` (`8,192` nodes, cache cleared per lock).
  3. `ProdCombo | Inc-4k`: Cross-lock persistent `exp_cache` + Theorem 4 monotonic `failed_global` (`4,096` nodes/lock).
  4. `ProdCombo | Inc-8k`: Cross-lock persistent `exp_cache` + Theorem 4 monotonic `failed_global` (`8,192` nodes/lock).
  5. `ProdCombo | Inc-16k`: Cross-lock persistent `exp_cache` + Theorem 4 monotonic `failed_global` (`16,384` nodes/lock).
- **Primary Metrics**:
  - Paired `Δ stop_lock` vs `ProdCombo` and paired `Δ net_offline_cpu_ms` (`saved_wide_ms - cert_ms`) with 10,000-resample bootstrap 95% CIs.
  - Head-to-head `Inc-8k` vs `Stateless-8k` certificate CPU speedup (`Δ cert_ms/game` and `P50 / P99` latency).
  - Self-target false-stop count across all 128 games (must be `0`).
