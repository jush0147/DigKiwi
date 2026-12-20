# Sprint, Flux and V2 Wide on unrestricted openings

## Freeze

Use the historical Sprint engine from 81bf012396b059ce292179c334d13632c4eff054 with extreme,block-stacker. Use both deployed controls from ff9b9571b5ac2acb627f7abac55d46a08b6bf3bc with convert-study,block-stacker. Flux retains the original compact policy geometry. Both Sprint and wide_v2 use V2. The official Stacker, rule data, offline Runner, models and lockfile match across commits. Verify against Sprint 163, V2 Wide 164 and legacy Flux 159. Use the immutable code without porting any strategy. Each decision gets only Current, independent Hold, five previews, public matrix and counters. No screen, hidden state, site or account. CPU only.

Use both historical panels only for diagnostics. In particular compare the three latest audit strata (first rejected at 88/100/112) against the earlier ten. These are not probability samples of all games. Exclude the panels, Sprint calibration and all previous study draws including Carry from formal sampling.

## Assignment

Commit this design and the sources, then generate 120 distinct OS-random u64s. Commit the draw and binary hashes before playing. Run each seed with all three strategies. Use the same reject-first-bag source, no Bound, no filtering, no replacement, no success-dependent decisions. Include every failure. Three workers rotate submission order across all six permutations. Use limit 240. Interrupted work can resume missing assignments with identical inputs. Independently check both original and Glide inputs. Report all 360 games as 120 independent triples.

## Primary and secondary metrics

The target remains a legal 100L finish in at most 159 locks in 180 seconds with at most two starts. Apply public Bound 159 only in the time projection. Use the Carry clock unchanged (3.700 PPS, 10 s setup, 15 ms proof reserve, 1.1202329118645449 multiplier on measured search plus Glide, 100 ms absorption, inherited contact guard). Also assess three starts, 65 ms absorption and per-start unconditional finishes. Quote one-sided exact 95% upper bounds for zero hits. These scenarios do not measure live PPS.

Main comparison is Sprint minus V2 Wide. Also pair Sprint with Flux, then V2 Wide with Flux. Include means, standard deviations, empirical quantiles, wins/ties/losses, best, ≤165/167/170/175, D159 ≥90/94 and CPU cost. Use 241 on nonfinishes for penalty and quantiles. Compare the mean of the fastest 12 ranked scores per policy and that mean relative to its own overall mean. Compute corresponding slowest 12 and the paired difference in standard deviations. Use 10,000 whole-opening paired bootstrap resamples with re-ranking and exact two-sided paired binomial tests for discordant hits. Report the numbers of unique and overlapping ≤175, ≤170 and D159 ≥90 starts.

Track cumulative digs at 8/24/56/80/104/112/140/159 and changes across phase boundaries. At 104 and 159 compare the highest 12 progress values relative to the policy mean. Distinguish an early lead from potential after the common Wide continuation by comparing 104→159 gains, retaining all starts. Diagnose paths that diverge but subsequently return to identical public positions. No selection on speed, success or observed deviations. Distributions, paths and phases are exploratory without multiple-testing adjustment. The trial is designed to detect substantial differences in ordinary progress and dispersion. It cannot identify a sub-160 rate from rare events. Timing is a separate matched public observation benchmark on the published 521 Windows spawns.
