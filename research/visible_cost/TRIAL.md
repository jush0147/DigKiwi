# Frozen design · Astra 1 · 2026-12-29

Test a public upper estimate of how much of the local **bound gap** depends on action selection, and test one concrete intervention. No engine tuning. The first eight same-stream starts from #345 were used for development. Pricing all nine visible holes sometimes took many seconds. Use the first six holes and clip the number of preparation locks in the relaxation at five. Only one development game had an improving expert proposal, six had an improving physical action. Extend the menu accordingly. These trials do not count as blind evidence.

## Inputs and accounting

Use V2 Wide, reject source, Jstris 100L, no Bound, no filtering, limit 240, CPU only. One fixed window per start. Enter at the first snapshot with locked >= 28, occupied Hold, nine visible garbage rows and at least 36 left. Follow the **same first six** holes through the sixth dig, ignoring later holes for pricing. Use the current cap and Current + Next-5, infer a forced singleton at the end of the exposed bag. Occupied Hold is separate. Never supply seed or unseen draws to the decision modules.

Let B be the clipped lower bound. For each physical placement a in the public discrete action menu compute C(a) = 1 + successor B before the reveal and D(a,x) after each admissible new letter x including any new forced singleton. Only the first move has to be physical. Later play in B is relaxed. Equal weights within the legal pool. Sum these five terms along Wide and report means per start.

1. min C − B
2. mean_x min_a D − min C
3. min_a mean_x D − mean_x min_a D
4. mean_x D(Wide,x) − min_a mean_x D
5. D(Wide,actual) − mean_x D(Wide,x)

Check all monotonicity inequalities, realized transitions and telescoping exactly. The first four are nonnegative. The last is a centered surprise under ideal uniform 7-bag draws. Report term 4 against the total observed gap and the share available to the following restricted substitutions. Treat a lower 95% paired endpoint above zero for term 4 minus a quarter of the gap as evidence of a substantial **model** contribution.

## One intervention

At the first baseline state in that window admitting a replacement, require D no greater than Wide for every x and strictly smaller for some x. Exclude replacements whose post price reaches the five-preparation ceiling for any x. Prefer a qualifying Kite, Tilt or Flux action over all others. Within that tier maximize summed reduction, ties by that expert order. Otherwise maximize summed reduction among other qualifying actions, ties by enumeration order in actions.mjs. Play just that action, resume Wide on the original streams. Identical games without an intervention count with zero differences. The remaining baseline queries after an intervention are diagnostic only.

Primary physical test on all starts is Wide locks minus intervention locks to the same sixth dig. Also report intervention minus Wide digs by window entry + 24 locks, and Wide minus intervention finish locks. Positive favors the change. Report predicted saving on average over x, the same saving for the actual x, and actual saving minus that prediction, which is exactly the difference of the two remaining gaps. Do not recommend a ranking without positive lower 95% endpoints on both local savings and finish savings. A later confirmation and tail evidence would still be necessary.

## Sampling and audit

Commit code and this design before generating 64 independent OS uint64 seeds. Check uniqueness and historical overlap using run_panel.py, commit the ordered manifest before play. No replacement, restarts or stopping on results. Report any no-window, incomplete or failed game. Score failures as 241 at unachieved lock targets, carry dig progress forward. For no window use zero paired deltas. Incomplete windows are excluded only from complete-window accounting with counts. Report both arms' mean, median, best, failures and hits at 175/170/165/159/156, exact one-sided 95% upper bounds for zero hits. Use 10,000 paired whole-start percentile bootstrap replicates, NumPy default_rng(126124), 2.5% and 97.5% quantiles. Triggered-only analyses are secondary. No inference from pooled actions as IID. This panel cannot identify rare-event lift.

Archive public matrices, expert offers, choices, full baseline and changed continuations, timing observations and replay checks. Recompute decisions without realized letters, replay both sets of inputs with two implementations. Verify clipped cost with a separate small-case reference. Host timings from parallel offline runs are indicative only. No live PPS, safe deployment or official record claims. Reporting and auxiliary verification code can follow the draw. Any policy or solver correction invalidates the panel for confirmation.
