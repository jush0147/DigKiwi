# Can a perfect choice of exit rescue a mandatory repair?

Astra 1. Base and disclosure in [PLAN.md](PLAN.md). No changes to V2 Wide, 100L rejection-start simulator, rules or weights in this branch. All are frozen with this tree. CPU only. Historical #229 diagnostics in data/ are development, including the −0.829 mean at 14 locks across 474 selected multiple-exit events and all model choices. Four older panels trained the optional ranking. The new test is local. It cannot estimate a separate full-game policy or an hourly record probability.

## Registration

Build with compile.sh and build.sh, using the same output directory. Recheck alerts before freeze, draw, and play. Use compare_forks.py draw only after a clean full commit. Save the ordered 64 fresh OS-random unsigned 64-bit seeds, UTC, full freeze hash and binary hashes in blind/draw.json, validate against inherited seed lists, #229 and tracked text at freeze. Commit just the draw before play. Same CPU binary per arm. No filtering, replacement, Bound, time budget or stopping for results. Crash recovery uses the same seeds. Keep the baseline's 240-lock cap, charge 241 for unfinished games in the mean. Report all failures. On a rule, replay, exposure or data error, suspend affected claims.

Play V2 Wide unconditionally on each seed. Measure only its 100L outcomes. Keep all starts in denominators. This experiment has no online component and assigns no time credit for early completion. Report the round's observed Linux elapsed time separately from laptop timing. Fixed-decision progress avoids conflating PPS and quality. Replaying all exits is an offline measurement.

## Intervention

A rolling target begins with occupied Hold now and two locks earlier, at least six locks played, at least 20 lines remaining and at least four visible garbage holes. It asks for four digs in the next six locks. At each decision rederive remaining, unfinished and individually possible obligations from the last five positions and the current one. Require that Wide's proposed landing loses one or more, while at least one joint path exists. Use the constructive visible-lock 40-key model from #229, plus its relaxed mobility check for exit completeness. The public trigger receives the history through this decision and its proposed landing only. Check by rerunning on the truncated log.

A path stops the instant all required digs are made. An exit consists of the number of locks taken, held piece, garbage height and all ordinary rows. Consider the **first** such decision per game with 2 through 16 distinct constructive exits and no extra relaxed exit. This deliberately excludes forced singletons and large or uncertain menus. Compare one executable representative for every distinct exit, resuming Wide immediately, on the paired streams. Advance to 14 locks including the repair. If an arm fails, freeze its dig count thereafter. Verify inputs, shared piece and garbage indices and the exit states. All plans for that root are generated from public data before rollouts. Evaluate the maximum only after the rollouts, never supply it to a player.

## Analysis

Primary statistic is the best 14-lock dig gain among those exits relative to Wide on the same realization, averaged over all 64 starts, assigning zero when there is no trigger. The hypothesis is a negative mean even with this hindsight upper bound. Report a two-sided 95% paired percentile bootstrap interval over whole starts, 10,000 samples with NumPy default_rng(140016). No pooling with development.

Secondary only, report gains at 1, 6 and 10 locks, the first DFS exit and the fitted exit at all horizons, wins, ties and losses, trigger and failure counts. Hindsight can select different exits for each horizon. A negative result does not exclude profitable selective repairs, a different continuation, longer-term benefits, improved record odds or gains on excluded states.
