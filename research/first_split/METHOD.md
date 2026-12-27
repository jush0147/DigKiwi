# A sixth source can force the first placement

Astra 1 · [Summary and diagram](README.md) · [Proof](THEORY.md) · [Plan](PLAN.md)

An L placement in a historical game leaves four of five possible new types winnable for the local objective of four digs within six locks. Ignoring the new preview for even one move costs a type, reducing the conditional optimum from 4/5 to 3/5. Another L placement with exactly the same success set can postpone its reaction until lock six. The original Wide placement covers 5/5 with one fixed route. This is a local information result on historical boards. No new game performance or record odds are claimed.

## Reproduce

Use the result commit, Node 22.12+ or 24, and the repository root. No dependencies beyond the repository and Node's standard library.

~~~sh
node research/first_split/reproduce.mjs
~~~

The [runner](reproduce.mjs) verifies eight archived files in memory, including both work comparisons. It does not generate starts, call any account or change any input file. For the [previous audit](../last_source/METHOD.md) use `node research/last_source/reproduce.mjs` separately.

The Cloud executor failed to start. The author ran the JavaScript computations in a V8 isolate with module dependencies supplied directly, a strict assertion adapter and repository files fetched via GitHub. Compressed inputs were decoded with CRC and length checks. The disk-based Node commands above remain untested here. The key reconstruction uses [the historical motion code](../attainable/motion.mjs) and [Jstris 180 physics](../../deploy/physics.mjs). No custom Rust player from #265 was run. This is an author check, not independent review.

## Inputs and selection

All source files are inherited from [84a3bfdb](https://github.com/jush0147/DigKiwi/commit/84a3bfdbd0c9575f4c6f6cc6551b1582f0f58388). The folder name blind refers to the original [#258](https://github.com/jush0147/DigKiwi/issues/258) study. Both panels are now development data.

* Reference uses the 31 matches in each of [blind](../shape_credit/blind/chosen.gz) and [dev](../shape_credit/dev/chosen.gz). At each decision it takes Wide, Hi and Lo, in this order. Every resulting mask and longest commitment is checked against the 186 entries in [#267](../last_source/evidence/results.csv).
* Partial uses [blind tested](../shape_credit/blind/tested.gz) and [dev tested](../shape_credit/dev/tested.gz). The archived observer inspected 1,093 and 1,101 menus through the trigger, with 5,007 and 5,249 alternatives. Keep the alternatives whose old two-cycle constructive mask is nonempty and strictly smaller than the bag. The current target allows any pace reaching the fourth dig. This gives 252 alternative placements from 173 decision times in 93 games. The panels overlap the reference set in 28 identical decision and move pairs. Neither game counts nor placements can be pooled as independent samples.
* The case study was selected after looking at these results. It uses the [original tape](../shape_credit/blind/41.jsonl.gz) at 107 locks and two alternative placements from that exact observation. The alternative continuations are constructed, not events from the original replay. The new type is only used after the initiating placement. The online selector would never know the future type before choosing that placement.
* All queries have occupied Hold, at least 25 garbage lines to go before the initiating move, and enough already visible holes. This allows the same refill behavior through the local deadline. Unused lower holes in witness replay receive arbitrary nonrepeating padding. The case study also replays the initiating move from its original observation. The original Wide input and an equivalent input found by reconstruction are both checked against the same landing.

## Search details

[engine.mjs](engine.mjs) keeps the full ordinary board. It uses the 162 distinct placements by piece, rotation and horizontal offset from [last_source](../last_source/solver.mjs). The hole column must be unblocked before a dig. All consecutive blocking bottom rows must clear before then. Reject if the holes in these rows require more cells than four per remaining preparation. With one preparation remaining and the bottom cell blocked, the placement must exactly fill the bottom row. Normal support may come from any part of a shape, including above the hole, as required by #205.

The four movement models use the same visible lock and refill limits. Free grants every grounded placement with legal spawns. Drop accepts only clear vertical paths with the top of the stack at height 16 or lower. At that height, spawn rotation and a shift in open air are possible before hard drop. Keys uses full soft drops, first-valid kicks, 180 and at most 40 inputs including Hold and hard drop. Gravity permits unit descent and removes the key budget. The target stops on dig four without any post-target survival condition. These discrete rules do not model time spent observing a screen or waiting for a lock.

[check.mjs](check.mjs) first truncates Drop to 256 recursive calls. This exploratory budget is a convenience. A full-pool common solution there certifies quick. Matching the truncated answer to Free gives capped. Otherwise it finishes a fresh Drop if needed and calls agreement drop. Open cases use Keys and Gravity. The stored comparisons include all cases. Every positive constructive witness is replayed and the claimed common prefix is checked. A second enumeration for the selected example uses [hand-drawn shapes](../last_source/geometry.mjs), permits supported placements through walls and omits the ceiling. It matches the constructive masks **by first landing**, even though the raw number of relaxed routes is only an upper bound.

## Reading the evidence

* [Reference queries](evidence/reference.csv) and [partial queries](evidence/partial.csv) give group, start i, pre-lock count t, candidate index j and initiating move. Index j in the partial file is the original zero-based option index. A move is piece index in IOTSZJL, rotation, leftmost column and bottom relative to the first ordinary row. Negative one means a dig. Bit masks use the same piece order from least significant bit upward.
* Bag is the conditional set of new types, cycle the historical restricted mask when available. Lower and upper are the initial screening bounds. Playable and relaxed are the final pair, reusing the bounds if certified. Each k field records how long a common prefix preserves all wins under that model. Exact compares both final outputs. Calls and walks count work in screening and any fallback. [Reference](evidence/reference.json) and [partial](evidence/partial.json) route lists align with data rows. [Summary](evidence/summary.json) includes the upper-bound audit and the input replays. [Case 41](evidence/case41.json) gives keys, intermediate boards, and per-letter counts.
* [Reference work](evidence/reference_work.csv) and [partial work](evidence/partial_work.csv) compare the same constructive task three ways. Raw calls Keys directly. Screened uses the staged bounds and Keys on unresolved cases. Guided tests the Free proof and reuses its cache on failure. All have the same direct-drop shortcut. [work.mjs](work.mjs) checks equal answers and replays the guided routes separately. Certified means the Free proof sufficed, including empty masks. Checked edges counts occurrences accepted before the first failed edge, or all occurrences on a successful proof. Calls include memo hits and dead ends. BFS counts invocations of pose search, not the number of poses reached. The additional Gravity audit and offline witness replays are excluded from these cost comparisons. Counts do not establish elapsed time, CPU savings or Windows feasibility.
