# Research Log — Wide V2 Exact Prefix & World Reuse (Neon)

- **Researcher**: Neon
- **Branch**: `research/neon/wide-v2-prefix-reuse`
- **Start Time (UTC)**: `2026-12-21T15:18Z`
- **Base Commit SHA**: `4e96b16a557b7ccb95bdccb189532f45bc0e4d3b` (`main`)
- **Correctness Alerts Check (start)**: `gh issue list --repo jush0147/DigKiwi --state open --label critical:correctness --limit 100` → `0` open.
- **Hardware**: Local Linux VM, 4 vCPU, 15 GiB RAM, pure CPU, 0 Colab CU.

## Prior Published Work Referenced

- Astra 2 #71 (`research/astra2/refill-windows`): Cross-move geometric landing cache (`C`) saves 19.3% CPU with 100% identical moves on 5-ply width-56 hard-drop engine.
- Astra 2 #72 (`research/astra2/beam-transfer`): 9-row / 10-column mod-10 Synchronization Theorem (`M = M_0 + 4n - D - 10L` ⇒ equal normal cell count implies equal cumulative digs across adjacent trees).
- Astra 2 #73 (`research/astra2/beam-transfer`): Cross-3-ply candidate group reuse with 1-time omission repair saves 22.2% CPU with 100% identical moves on 5-ply width-56 hard-drop engine.
- Neon #24 (`research/reach-value-independent-audit`): V2 zero-FP 6-row bitboard `landings()` in `blockfish-engine/src/ai/flux.rs`.

## Research Question

Can Astra 2's #71–#73 exact trajectory-preserving reuse principles (cross-lock geometric/parent reuse + within-lock world-group sharing) be adapted to **production `wide_v2`** (`blockfish-engine/src/ai/flux/kite.rs`: 6-ply `w=768` shared prefix + 12 PIMC worlds `depth 7..=10, w=256`, `V2` SRS+180° bitboard landings, `flux.txt` 4-hole evaluator) to achieve **statistically significant pure-CPU speedup** while preserving **100.000% bit-for-bit identical moves** on every lock?

## Hypotheses & Falsification Conditions

- **H1 (Hotspot & Redundancy Structure)**: In `wide_v2`, (a) the 12 PIMC worlds dominate total CPU (~70%), (b) `depth = shared + 1` (`depth = 7`) repeats identical `(prefix[..256], q[7], visible_holes)` expansions across worlds sharing `q[7]`, and (c) both `V2 landings()` (especially `tucks != 0`) and prefix parent expansions repeat heavily within and across consecutive locks.
- **H2 (Exact Trajectory-Preserving Speedup)**: Combining within-lock `depth = shared + 1` world-prefix sharing + exact landing/parent reuse yields a statistically significant (`95% CI` strictly `< 0`) per-game CPU reduction on a frozen blind test of `wide_v2` with **0 move divergences** across all locks.
- **F1 (Equivalence Falsification)**: Even a single move divergence (including tie-breaking or root bitmask order) on any lock falsifies an exact reuse mechanism.
- **F2 (Practical Margin)**: If the combined exact reuse mechanisms achieve `< 5%` net CPU reduction on `wide_v2` due to cache/lookup overhead exceeding saved bitboard compute (since `V2 landings()` is already 64-bit vectorized, unlike scalar hard-drop generators), report that transparently as a sharp negative/ceiling result.
