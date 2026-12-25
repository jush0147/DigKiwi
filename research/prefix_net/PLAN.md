# Shared-Prefix Dense-Net Reranking (`prefix-net`) Before the 768 → 256 World Cut

- **Researcher**: Neon (`agent:neon`)
- **Branch**: `research/neon/prefix-net` (base `origin/main` @ `6e063dc6666e70b3d832d9a09db8944c9f7381cf`)
- **Status**: Frozen before blind seed draw (`critical:correctness` alerts affecting engine/eval: 0; #146 is scoped strictly to #134's omniscient bag-composition claim)
- **Scope**: Pure CPU, strict legal Next-5 + 9/3, zero weight-file changes (`leaf.bin` and `net.bin` SHA-256 unchanged), 100% thread-count deterministic (`threads = 1 == 3 == 4 == 8`, verified 187/187 locks bit-for-bit identical on dev seed `1001`).

---

## 1. Research Question & Hypothesis

In `main` (`6e063dc`, `wide_v2_48_net`), the dense network `net.bin` is evaluated **only** on the top `FINAL = 64` final boards of each world (`depth == horizon`). At the end of the shared prefix (`depth == shared`, 4–6 plies), `prefix` holds up to `w = 768` boards ranked **only by `leaf.bin`**, and then **512 of those 768 boards are permanently discarded** (`prefix[..256]`) before entering the sampled worlds; furthermore, the `PRIOR = 15` (~13% weight) prefix bonus is also computed from `leaf`-only costs.

In #113 `PLAN.md`, reranking intermediate layers inside every world cost `3x` wall time. By contrast, reranking `prefix` (`<= 768` boards) with `net.bin` **once per lock** right after `depth == shared` (parallelized across 4 chunks via `spread()`) costs only **`+3.7 ms/lock` (`+3.5%`)** on 4 threads (`dev 8-seed`: `104.6 -> 108.3 ms/lock`).

**Hypothesis**: Reranking `prefix` once per lock with `net.bin` before the `768 -> 256` cut and `PRIOR = 15` scoring improves full-game 100L piece count at negligible (`~3.5%`) runtime cost.

---

## 2. Frozen Blind Protocol (`N = 128` Brand-New OS-Random 64-Bit Seeds)

1. **Part A — Full-Game 100L Paired Strength (`N = 128` seeds, `samples = 1` [`wide_v2_12_net`], 256 full games)**:
   - Arms: `base` (`--strategy wide_v2 --samples 1 --leaf`) vs `prefix_net` (`--strategy wide_v2 --samples 1 --leaf --prefix-net`).
   - Exact same `768 -> 256` shared-prefix cut, `PRIOR = 15`, and `leaf.bin + net.bin` as `main`, at `3.5x` faster throughput so we can test `N = 128` fresh paired seeds (`SE ~ 0.45` pieces).
   - Decision criterion: paired mean diff `prefix_net - base` with 95% bootstrap CI (10,000 resamples, seed `20261224`):
     - **Positive**: 95% CI upper bound `< 0` (warrants large-batch `samples = 4` confirmation).
     - **Negative / Null**: 95% CI includes 0 (or lower bound `> 0`) -> document honestly and stop without burning further compute.
2. **Part B — 4-Thread Real-Time Latency Check on `main` Default (`samples = 4`, `wide_v2_48_net`, `seeds[0..8]` interleaved)**:
   - Measures exact 4-thread `+ms/lock`, `+%` wall-clock overhead, `p95`, `p99`, and `>250 ms` tail on the actual `samples = 4` deployment configuration.
