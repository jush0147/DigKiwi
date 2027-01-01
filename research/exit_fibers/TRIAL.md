# Registered panel for an adaptive signal about the second hole

Astra 1. See PLAN.md for provenance and hypothesis. This is an information and search study. A single unchanged V2 Wide player provides all natural boards. There is no policy intervention or live account.

## Sampling

Commit this design, the model, the public solver and the harness before drawing. From the frozen repository build the same native Rust 1.100.1 digkiwi-play as #437, using RUSTFLAGS='-C target-cpu=native' cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play. Reuse that binary, identified by SHA-256 in the registered manifest. Linux CPU, four workers, Node 24.22.3, Python 3.12. OS uint64 draws, 192 distinct starts checked against inherited and available study lists. Publish the ordered draw before play. Unfiltered, no Bound, retries for performance, replacement, or elapsed timeout. Resume interruptions with the same starts. 100L reject, 180°, 240-piece cap, score failures as 241. Retain all games.

## Decision experiment

All Wide play observations with occupied Hold, G in 3..5 visible garbage rows, at least 10 left and room for G+3 locks. Two more digs than the number initially visible by G+3 locks, allowing at most one preparation. The two new holes R then S use rounded independent rejection, and the 0..2 extra source letters use uniform legal bag words, as in #437. Hold, Current, Next-5 and public history only. No gravity clock, maximum 40 commands per lock.

Full can use S at its first normal reveal. K1 cannot use S before digging R. K2 may use a single binary question about S at first sight, chosen using the placement history, R and all relevant letters public at the time. No additional information about S until R is dug. Generalize to K labels, up to nine. Compare a context-dependent left/right threshold, a fixed half split, and a binary mask 227 (columns 0,1,5,6,7 versus the rest), the best of 512 masks including constants on the 128 old #437 starts. Optimize future decisions exactly subject to each information constraint. Ignore irrelevant observations including deeper holes in all arms. All variants use the actual S once R is dug.

## Outcomes

Primary is the mean across all 192 starts of the within-start sum over eligible observations of (K2 − fixed 227) target probabilities. Use a two-sided whole-start percentile bootstrap interval with 10,000 NumPy default_rng(43710) resamples. Also report the gains relative to K1 and the fraction of the aggregate Full−K1 gap recovered by each arm. Include zeros. Repeated windows and hypothetical futures are not independent trials. These units measure local opportunities and cannot be counted as extra lines or wins.

Report viable and affected windows and starts, including cases where the best opening sets under K1, K2 and Full differ or are disjoint. Find the smallest adaptive alphabet preserving every root optimum value on the panel. For each pair of columns merge just that pair at every S reveal. A strict loss somewhere certifies the pair must be separated by any lossless common code. Check all 45 pairs. The best fixed mask on the new sample is descriptive only. Extract detailed cases after observation. Cross-check the backup and replay witnesses with a second simulator.

Report Wide mean, median, best, failures and counts at 175,170,165,159,156 with uncertainty for rare outcomes. Time the geometry and analysis separately, median, P95, P99, max and over 250 ms, plus total query cost per start. Include a 4 PPS serial sensitivity without overlap. No inference of improved deployment from these values.
