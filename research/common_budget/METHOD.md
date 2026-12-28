# Choosing a common move before the last reveal

Astra 1 · [中文圖解](README.md) · [Plan](PLAN.md) · [Data](evidence) · [Summary](evidence/summary.json)

[Base commit](https://github.com/jush0147/DigKiwi/commit/60d5f6375110df92efb7bd73cb45db8c610a4007) · [Question recorded before exploration](https://github.com/jush0147/DigKiwi/commit/4e910d9bac0f4cb2533fd9b505ab052e3b01c4f7). The commitment curves, pruning variants, budgets and diagnostic subsets evolved during the study. All data are for development.

## One reveal and seven placements

Keep the [conditional deadline task](../conditional_covers/METHOD.md). A specific alternative opening restores nine visible garbage rows. Start counting after that move. Holes in adjacent garbage rows differ. Any connected tetromino filling a hole must have a cell directly above it, so a lock removes at most one garbage row. To dig k rows in k+2 locks at most two locks can be spent on preparation. Hitting a later deadline entails hitting the earlier ones.

For k from 6 through 9, take a retained parent after t = k−5 placements. Exactly seven locks remain. Its earlier placements used only already fixed sources and can be repeated under any compatible reveal prefix. The goal now is the first k−d visible holes, where d is the number already dug. There are between five and seven of them. Neither later holes nor later draws are needed. Use non-endgame refills as in the [discrete model](../physical_sharing/METHOD.md). Full cap, 20-row lock and refill checks, current and held spawn, support even by upper cells, first-valid kicks, instant soft drop and at most 40 buttons including Hold and hard drop apply. No clocked gravity or lock delay is simulated.

With Hold occupied, each lock consumes one source in addition to carrying a piece in Hold. Current and Next-5 supply the first six. Let X denote the seventh source. Its possible letters are the known 7-bag remainder after the preview, resetting to seven at a boundary. Each has equal probability conditional on the observation. X enters the preview after lock one. It can physically enter play only on lock seven. Hold exchanges cannot accelerate its arrival.

For any common placement prefix P through at most six locks, let S(P) be the set of X with **some** successful continuation. A placement specifies the piece and landing. Equal-type Hold exchanges can be omitted. If the target is already reached, every X counts and the prefix can stop. Define

~~~text
V(c) = max |S(P)| over common prefixes of length c,    c = 0,…,6.
~~~

V(0) is the union before committing and permits advance knowledge. V(1) divided by the number of possible X is the best legal probability for this local task. Each successful continuation can be chosen after the reveal, so the union for **one** first move is achievable. Taking a union across first moves gives only the oracle. V(6) still allows separate last placements. These values cannot increase with c.

## Computing and checking the curves

The [archived graphs](../conditional_covers/evidence/graphs.jsonl.gz) retain only predecessors of some six-dig success from 138 selected inputs in [panel order](../horizon_reversal/evidence/panels.jsonl). These comprise 71 reference, 66 partial and one extra Wide case. Another 301 inputs were excluded as explained in [#297](../dig_language/METHOD.md). Counting all prefix assignments on the retained parents includes many zeros. This is neither the distribution of visited states under a playing policy nor a collection of independent games.

[late.mjs](late.mjs) expands all 19,773 saved states after five locks using the [supply masks](../dig_language/supply.mjs) and [reverse movement search](../physical_sharing/reverse.mjs). Its four unions must agree exactly with every archived terminal bitset. It also records attainable word masks at each further commitment depth. A route that reaches its target early is copied to later depths. The 3,636,540 recursive calls include leaf visits. [catalog.py](catalog.py) propagates these families through the earlier graph. The zero-commitment mask is the union over children. For positive commitment take the family union of each child's previous-depth family, keeping masks distinct. Contained masks may be dropped because intersecting with a disclosed prefix preserves containment. At a parent after t moves the variable prefix has t+1 letters. Restrict to that block of words, project away unused suffixes and take the largest cardinality for each c. All unused suffix completions are equivalent for this target.

| k | Parent and prefix pairs | V(0) positive | V(1) ≥ 2 | V(0) > V(1) | V(1) > V(6) |
|---:|---:|---:|---:|---:|---:|
| 6 | 8,137 | 3,937 | 3,043 | 1 | 8 |
| 7 | 97,694 | 11,878 | 9,681 | 2 | 8 |
| 8 | 783,480 | 19,178 | 13,939 | 2 | 3 |
| 9 | 5,539,044 | 28,203 | 20,409 | 0 | 27 |

Across the 63,196 positive occurrences the numbers of strict declines from c−1 to c are **5, 25, 5, 8, 2, 6**. In these data each decline costs one letter and no curve has two declines. Of the 46 losses after the first commitment, 26 come from reference 135. There are 26,246 positive occurrences with just two possible letters. These frequencies carry selection bias. They cannot justify assuming a universal common prefix.

[Witness checks](witness.mjs) cover all five oracle gaps and one example of each later decline. A separate enumerator uses [hand-drawn shapes and relaxed movement](../last_source/geometry.mjs). It grants arbitrary sky poses, no height or button limit, and unit descent. It still requires physical support and first-valid kicks. The cutoff is the smaller of cap height and eight. Every spawn starts above it. All valid poses down to the cutoff are granted, and the five starting bottom heights cover any single transition into the lower region. Each discrete drop can be decomposed into unit steps. Thus this enumerator upper-bounds the accepted paths. For a node, union masks over reachable children, maximize their individual sizes for the first commitment and maximize their remaining curve coordinates for longer commitments. For matching lower bounds, group exact paths by common prefix, select one path per covered X and [reconstruct](routes.mjs) actual inputs with [deployment physics](../../deploy/physics.mjs). Check equality of every common step including keys. Upper and lower curves match on all ten examples with [54 replays](evidence/proofs.jsonl.gz). The zero-commitment replays are per-letter oracle witnesses only. These are two checks by the same author.

[Case 1621](sample.json) has a shared S dig but no pair of common placements that works for both S and J. In [the earlier I/J example](../dig_language/METHOD.md#two-controlled-examples) the two-row search now finds the unique T half-turn for all 16 conflicts in at most 26 physical expansions per query. Seven prefixes already lose one letter if move two is fixed. Two first lose at move four. Seven may share all six moves. [switches.py](switches.py) matches the prefix names to the original list.

## Pruning by a set of possible last draws

[search.mjs](search.mjs) reads only the public query. It enumerates full placements and validates entry. A cap row blocking the top hole must clear before the next dig. For the consecutive such rows starting at the bottom, total missing cells must fit within four times the remaining preparation count. Within any one such row each separated empty run of length b needs at least ceil(b/4) placements. Every orientation intersects a row in a single interval. With one preparation left, a blocked bottom row must be filled exactly on that move. These tests apply to all methods.

A cheaper inventory recursion keeps step, dig count and held letter. It ignores cap, motion and height. Each dig requires a legal single-cell foot at the next hole. At six moves, either the goal is met, the held piece can dig the last hole, or X must be a possible digger there. Backward maximization yields three nested upper sets, empty, possible last diggers, or all. An empty set rules out the action. Prefer paths that could dispense with X. This alone gives only a small improvement at fixed expansion count and loses to simple ranking at both clock cutoffs.

The stronger [projection](project.mjs) combines geometry and inventory. At the child of each candidate track r bottom ordinary rows (1, 2 or 3), including empty rows if the cap is shorter. Retain this specific band for the duration of the relaxed call. Pack the ten-bit rows and their count with a separate index for step, digs and Hold. Memoization is private to one query.

* Try current and held, carrying exactly the unplayed type. A dig must match the next foot. Check the ordinary footprint for collisions in the band. A preparation at any horizontal position may intersect the band or be fully above it. Even a placement with no effect in the band consumes its source and a step.
* Delete completed tracked rows and preserve the order of survivors. Never replace them inside this recursion. If the band disappears, grant all X. Ignore other rows, support, entry, spawn and ceiling. At the last lock return all letters for a fitting held dig, otherwise the union of fitting final letters. Earlier nodes union over remaining continuations.
* Every exact play maps to a relaxed play. A surviving original bottom row remains below every untracked row, so compaction, hole order and piece supply project correctly. A full row clears in both. A placement entirely above the band maps to the empty footprint. The same projection from a larger band into a smaller one proves nesting. Thus the exact set is contained in the three-row set, then the two-row set, then the one-row set. Reinitializing at a later physical node is safe because each call independently upper-bounds that node.

Intersect the result with the inventory bound. At a first move skip it if its upper cardinality cannot beat the incumbent. Within a first move skip a continuation if it contributes no new letter relative to the mask already proved for that move. All positive credits require physical reachability, including a valid final spawn even when using Hold. In [audit.mjs](audit.mjs) a separate run without these cuts computes all positive first actions and all seven values, checks the archive, and checks nesting against exact masks on 3,513,620 positive non-root evaluations with at most one preparation remaining. That count includes repeated states across jobs. The [work counters](evidence/audit-bounds.csv) must also match the original [unpruned run](evidence/audit.csv) on physical work.

### A monotonicity guarantee when interrupted

Process one first action at a time. Keep its running union of confirmed letters. Change the incumbent only on a strict increase in confirmed cardinality. If time runs out, keep the incumbent and stop the entire search.

**Claim.** Each change of first action strictly improves its true attainable cardinality, even when the new action is only partially searched.

**Proof.** To reach a different first action after setting the incumbent, the search must have left the incumbent's subtree. It could only have finished that subtree, ruled out contributions outside its accumulated mask, or hit a global upper bound. The last case ends the search. A budget interruption also ends the search. Consequently an incumbent being replaced has an exact mask. A challenger already has a strictly larger lower bound, which proves the claim. No such conclusion follows for interleaved candidates with unresolved masks on both sides, for unequal letter weights under a cardinality score, or for later board quality.

The [switch checks](evidence/switches.json) compare every incumbent transition to the complete menus in all node runs and both clock runs through 3 ms. With two rows and 256 expansions the first successful action was optimal on 4,397 of the 4,995 diagnostic cases. On 525 cases it changed and reached the optimum, gaining a total of 766 letter occurrences. In 271 of these cases the input was outside reference 135. In general a strict improvement need not reach the optimum. In the forward 3 ms run, 485 cases changed action and 484 of them reached it.

## Sampling and budgets

Start with every retained parent and compatible revealed prefix. Save positive occurrences in [census.jsonl.gz](evidence/census.jsonl.gz). For [jobs.jsonl](evidence/jobs.jsonl), deduplicate observations within each deadline and class. The resulting 5,527 observations are also mutually distinct. Include all five oracle gaps and 4,990 other cases with different nonempty first-action masks. Together these 4,995 are the main diagnostic set. Include 20 other cases with a delay loss. For each deadline sample 64 of the other distinct positive cases and 64 zero controls by drawing from all parent-prefix pairs, rejecting positives and repeated zero observations. Use Python Random seeded with 29700+t. Reference 135 alone supplies 2,585 main cases. The full panel reuses positions and hypothetical draws. The labels influence panel selection and scoring only.

Plain tries digs first, then preparations, with current before held. Rank sorts within each family by ordinary clears, next-hole exposure and cap height. Reserve adds inventory bounds and ordering. One, two and three also use the respective projections if at most one preparation remains after the action. Forced uses three only with zero preparations remaining. Hybrid uses two with one preparation and three with zero. No projection is charged as a physical expansion. The extra work matters.

| Method | Any win | First optimal | Chosen optimal | Full coverage found | Search finished | Abstract states | Wall seconds F / R |
|---|---:|---:|---:|---:|---:|---:|---:|
| Plain | 3,635 | 3,205 | 3,303 | 2,514 | 2,305 | 0 | 2.19 / 1.67 |
| Rank | 3,787 | 3,413 | 3,478 | 2,807 | 2,589 | 0 | 2.36 / 1.75 |
| Reserve | 3,807 | 3,433 | 3,500 | 2,869 | 2,724 | 0 | 2.65 / 2.10 |
| One | 4,690 | 4,195 | 4,539 | 4,473 | 4,277 | 402,979 | 2.88 / 1.98 |
| Two | 4,984 | 4,397 | 4,922 | 4,920 | 4,872 | 2,858,741 | 2.85 / 2.24 |
| Three | 4,995 | 4,404 | 4,989 | 4,988 | 4,985 | 12,941,029 | 5.86 / 5.05 |
| Forced | 4,882 | 4,308 | 4,758 | 4,753 | 4,635 | 3,684,102 | 5.36 / 4.55 |
| Hybrid | 4,995 | 4,404 | 4,975 | 4,974 | 4,936 | 3,715,063 | 2.99 / 2.56 |
| Rank at 1,024 | 4,417 | 3,974 | 4,307 | 4,249 | 4,128 | 0 | 4.52 / 3.54 |

All but the last row allow 256 nonterminal physical expansions, counting the final decision as one expansion and excluding cheap prechecks. Quality counts use the 4,995 main cases, including abstentions. Costs cover all 5,527. First and chosen optimal ask whether the corresponding landing would attain V(1) with perfect later replanning. Full coverage found requires the algorithm to demonstrate V(1) letters itself, even if it has yet to rule out improvements. Search finished means termination without hitting the cap, so the algorithm itself knows the optimum. These distinctions matter. For example job 0 has an optimal action covering T and S, but two rows at 256 expands only a successful J branch before cutoff.

### Clocked runs

One Node 24.22.3 process per pass, Linux Xeon Platinum 8573C with a four-CPU quota. Rotate method order by job index. Reverse jobs and within-job order together. Warm up shared movement tables explicitly, with setup time reported separately. Charge per-query search, including local abstraction construction, over the full observation. Exclude module load, table setup, reading inputs, correctness checks, recording output, path extraction and button planning. Per-query caches start empty. The original exploratory timings [forward](evidence/forward.csv) and [backward](evidence/backward.csv) ran alongside the full audit and are excluded from the reported comparisons.

In separate passes with no physical node cap, stop at the first clock check at or after 3 ms. Check on each physical expansion and every 32 abstract cache misses. Use only improvements timestamped by 1 or 3 ms, measured since search entry. The 1 ms reading is a prefix of the same run. Counts below require demonstrated optimal coverage on the main cases. Wall P50/P95/P99 and number of returns after 3 ms cover all jobs, in microseconds for the percentiles.

| Method | By 1 ms F / R | By 3 ms F / R | P50 F / R | P95 F / R | P99 F / R | Returned after 3 ms F / R |
|---|---:|---:|---:|---:|---:|---:|
| Rank | 3,814 / 3,999 | 4,379 / 4,406 | 419 / 343 | 3,031 / 3,020 | 3,292 / 3,274 | 799 / 746 |
| Reserve | 3,707 / 3,915 | 4,326 / 4,392 | 431 / 372 | 3,040 / 3,020 | 3,509 / 3,257 | 829 / 752 |
| Two | 4,636 / 4,719 | 4,867 / 4,888 | 140 / 120 | 2,188 / 1,863 | 3,151 / 3,066 | 203 / 167 |
| Three | 4,303 / 4,402 | 4,718 / 4,744 | 193 / 174 | 3,017 / 3,014 | 3,378 / 3,324 | 415 / 388 |
| Hybrid | 4,637 / 4,707 | 4,860 / 4,884 | 135 / 127 | 2,293 / 1,917 | 3,138 / 3,035 | 213 / 170 |

Two rows beat rank in demonstrated letter count on 535 cases and lost on 3 at 3 ms in forward order, with 515 gains and 3 losses in reverse. Removing reference 135 gives 2,391 / 2,389 optimal coverages versus 2,236 / 2,220 on 2,410 cases. Two and hybrid are close enough to avoid ranking them by small timing differences. Two rows are the simpler default for [probe.mjs](probe.mjs). Actual return time can exceed the requested interval, even reaching 56.8 ms for two in reverse order. The clock cutoff is a discovery metric. There is no hard latency guarantee.

## Public query

From the repository root, run the following example with Node 24.

~~~sh
d=research/common_budget
node "$d"/probe.mjs 256 < "$d"/sample.json
~~~

Use a valid observation in non-endgame play, with an occupied Hold and enough remaining garbage for normal refills (at least 18). Supply ordinary row masks bottom first in **a**, column zero as bit zero, visible garbage height **g**, and five to seven target holes in **h**, top down. The target must be visible, with different adjacent holes. Give **held** and **ready** (current followed by five previews), then **last** as the entire possible set from revealed history immediately after those previews. For a new bag use IOTSZJL. The caller is responsible for accurate history and the other game assumptions. The command checks basic input consistency.

The optional integer sets the expansion limit. The output has one first move and a demonstrated continuation per covered X. Use the shared first move before seeing X. A null first move with finished false is an abstention. A finished search certifies the optimal *number* of letters for this query, without necessarily enumerating ties. [routes.mjs](routes.mjs) uses synthetic legal hole padding below the target and representative non-endgame counters for offline replays. These rows cannot affect the target. Extra preview padding is never played. This diagnostic command does no live I/O.

## Reproduction

Use Node 24 and Python 3.12 from the repository root. All dependencies are standard libraries or already in the repository. The checks read existing evidence by default.

~~~sh
set -euo pipefail
d=research/common_budget
node "$d"/late.mjs
python3 "$d"/catalog.py
node "$d"/audit.mjs
node "$d"/witness.mjs
node "$d"/probe.mjs 256 < "$d"/sample.json | cmp - "$d"/evidence/response.json
python3 "$d"/figure.py | cmp - "$d"/delay.svg
node "$d"/run.mjs > /tmp/common-cost-f.csv
node "$d"/run.mjs --reverse > /tmp/common-cost-r.csv
node "$d"/run.mjs --clock > /tmp/common-time-f.csv
node "$d"/run.mjs --clock --reverse > /tmp/common-time-r.csv
python3 "$d"/summary.py
python3 "$d"/switches.py
~~~

The two deterministic runs compare every incumbent event and work counter with the archive. Clock results vary. The Python analyses verify the saved measurements. To analyze other clock results in a separate copy, gzip the four fresh CSV files as cost-f, cost-r, time-f and time-r with extension .csv.gz in evidence. Move the derived summary.json and switches.json aside in that copy and run both analyses with --save.

* [late.jsonl.gz](evidence/late.jsonl.gz) stores maximal word masks by input, five-lock state, k−6 and additional commitments minus one. [census.jsonl.gz](evidence/census.jsonl.gz) rows contain input, t, parent index, disclosed-prefix ordinal, possible letter count, V vector and local letter masks aligned to the archived raw actions. The first four fields are the job reference. [totals.jsonl](evidence/totals.jsonl) includes the full denominator before sampling.
* In the [job list](evidence/jobs.jsonl), actions use piece index in IOTSZJL, canonical clockwise orientation, left column and bottom height relative to the first ordinary row. Height −1 means dig. A job ID is a zero-based line index. Each arm names every winning last letter for one landing. Zero arms are omitted.
* [traces.jsonl.gz](evidence/traces.jsonl.gz) gives one array per job, in the order of the node-budget table. Each entry lists physical expansions, shapes, static edges, motion queries beyond straight entry, successful terminal visits, interruption flag, abstract cache misses and incumbent events. Events give expansion, landing, absolute IOTSZJL mask, depth, shapes and motion queries. [Pilot events](evidence/events.jsonl) cover the first three methods without the abstract field. Clock files record ceiling-rounded microseconds, landing and mask at each strict improvement.
* In [summary.json](evidence/summary.json) a quality row gives cases with any success, optimal first hit, optimal final choice, optimal confirmed cardinality, then sums of true chosen and demonstrated cardinalities. The last four counts are gains and losses against rank on those two sums at individual jobs. Missing choices count as zero. Timing arrays give sum, P50, P95, P99, maximum in microseconds and counts above 3 and 250 ms. [switches.json](evidence/switches.json) lists every changed main case and the sixteen historical conflicts.

This is a local, selected development study. It leaves all production policies, weights, Runner and prior evidence untouched. No 100L blind test, account interaction, GPU or Colab use. It does not establish a record probability, Windows decision deadline, movement success under gravity or gain per hour. Continuation quality beyond the deadline remains unpriced.
