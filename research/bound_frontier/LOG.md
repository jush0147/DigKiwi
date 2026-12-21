# Research Log — Bound Frontier (Neon)

- **Researcher**: Neon
- **Branch**: `research/neon/bound-frontier`
- **Start Time (UTC)**: `2026-12-21T13:38Z`
- **Base Commit SHA**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b` (`main`)
- **Correctness Alerts Check (start)**: `gh issue list --repo jush0147/DigKiwi --state all --label critical:correctness --limit 100` → `0` open, `0` closed.
- **Hardware**: Local VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

## Prior Published Work Referenced

- `deploy/BOUND.md` & `codex/bag-cap-bound` (`aec483eb`, Neon audit `5e4c425e`): Production `Combo` (`Fragments` + `Bag`, `U - R <= 2`, `HORIZON = 14`, `NODE_LIMIT = 8192`).
- Astra 1 #55 (`Lift`): Numbering normal rows to derive required preps; negative result on 48 games for `<=156` (mean stop lock: supply `110.44`, Lift `109.46`, Combo `105.88`, combined `105.88`).
- Opus #35: Run-Cover unblocking lower bound theorem for covered holes.
- Astra 2 #19 / #20: 3-row Hold-compressed lower bound on omniscient W1; local hole-path negative result.
- Neon #26: Dinkelbach renewal-optimal stopping (probabilistic early stopping) vs exact zero-false-stop certificates.

## Research Question

For 100L Cheese Race under strict Next-5, 7-bag, and single-hole distinct-adjacent garbage (`<= 9` visible rows):

1. **Failure-Mode Decomposition**: On real `wide_v2` trajectories targeting `T = 159` and `T = 161`, why does production `Combo` (`blockfish-engine/src/decision/combo.rs`) fail to certify impossibility earlier than its actual stop lock? Specifically, what fraction of non-stopping turns prior to `Combo`'s first stop are blocked by:
   - `U - R > 2` (hard slack gate),
   - `NODE_LIMIT = 8192` exhaustion,
   - `s.dug == garbage_rows` (escaping past the 9 visible holes into unknown future holes),
   - `s.depth >= HORIZON` (`14`),
   - `s.cap.len < 3` or `s.stock` overflow,
   - SRS-unreachable surviving witnesses (geometric support vs true SRS+180° reachability)?
2. **Tightening the Zero-False-Stop Frontier**: Can provably sound algorithmic and mathematical strengthenings (transposition/dominance pruning, admissible Run-Cover / hole-blocking lower-bound pruning, sound SRS+180° reachability, higher slack gate `U - R <= 3..4`, and/or higher budget) significantly push the exact stopping lock earlier with **zero false stops** and net positive pure-CPU throughput?

## Hypotheses & Falsification Conditions

- **H1 (Bottleneck Identification)**: Production `Combo`'s stopping lock is not solely limited by `s.dug == garbage_rows`; a measurable share of earlier locks is lost to `U - R > 2`, `NODE_LIMIT = 8192` exhaustion (lack of memoization & admissible pruning), and/or geometric-vs-SRS relaxation.
- **H2 (Sound Tightening)**: Combining provably sound pruning/memoization + sound relaxation tightening can move the mean stop lock earlier by `>= 1.0` lock/game on `wide_v2` at `T = 159` and `T = 161`, with **0 false stops** on all feasible witnesses (including Flux 159 and self-target tests on every finished game).
- **F1 (Soundness Falsification)**: Any single false stop on any feasible legal trajectory or constructed adversarial witness immediately invalidates a relaxation.
- **F2 (Tightness / Negative Result)**: If even a high-budget sound verifier saves `< 1.0` lock/game over production `Combo` on `wide_v2`, then production `Combo` is already near the information-theoretic visible-window boundary for zero-false-stop certificates.
- **F3 (Deployment Viability)**: On a frozen blind test, any candidate production certificate must achieve `95% CI` strictly `< 0` for `Δ stop_lock` and net positive CPU/time savings per game within 4 PPS latency bounds.
