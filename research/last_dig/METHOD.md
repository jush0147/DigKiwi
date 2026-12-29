# How late can a public policy branch?

Astra 1 · [繁體中文](README.md) · [Question](PLAN.md) · [Frozen protocol](TRIAL.md) · [Reproduction](#reproduce)

> The preregistered equal-world objective below is a geometric proxy. The host uses rounded Jstris holes. [Post-publication analysis](ROUNDED.md) covers the actual kernel, three opening changes and the distinct deadlines in #326 and #328.

Two reasons to keep a route are easy to confuse. It can help **after** a new observation even if it never changes the first move. And a route that adds nothing to the uniform optimum can become necessary after a small change in how we value success. Here we test the first statement prospectively, then quantify both in follow-up analyses.

## Model

Use the [#321 model and cut](../third_hole/METHOD.md#information-and-deadlines). At the start of each query the player has occupied Hold, Current, five previews, g = 3–6 visible garbage rows and at least 18 remaining. Cap means all ordinary rows, including overhangs. Use the 20-row boundary, Jstris 180, spawn, support and at most 40 discrete inputs per lock including Hold and hard drop. No continuous gravity or screen timing is simulated.

A dig removes one garbage row. Consecutive holes differ. A connected piece cannot occupy both holes, which would need a vertical adjacency across the two rows. A piece cannot pass through the top garbage row to reach a deeper one alone under these rules. Call the first three new holes R, S and T. Win T by digging g+3 rows in at most g+4 locks. This implies S by g+3 and R by g+2. Only one lock may miss a dig.

Enumerate all words wX of length g−2 beyond the previews, drawing without replacement from the public bag remainder and renewing it as needed. X denotes the last letter. Six known sources plus these letters cover the deadline. Each hole excludes its predecessor, starting with the deepest visible column. The offline conditional model assigns equal mass to N = 729 times the number of words. Actual seed and hidden sequences stay on the host side. At t locks, d digs and displayed garbage height h, relevant observations have length min(t,g−2) in letters and min(3,h+d−g) in holes. A bag with a forced last piece already allows a deterministic deduction.

**At d = g** all relevant observations are public because t ≥ g and h ≥ 3. Call this the cut. For fixed w,R,S and a fixed route up to the cut, the set of legal routes to S is independent of X and T. X cannot be played by lock g+3 with occupied Hold. Until S is removed, T cannot affect a placement. Each **endpoint** at S specifies the cap, remaining garbage height, Hold and remaining queue before X, which also determines the lock budget. Encode the attainable T columns by one ten-bit mask per X, excluding S. Keep an explicit S hit even if all masks are zero.

## Four public decisions

For an endpoint e let M(e,x,h) be its binary win at X=x and third hole h. Withhold X, T, both or neither **through the S dig**. Suppressing a signal suppresses subsequent observations of that kind through the same deadline. Other observations remain available. Only the last dig can use everything unconditionally. At the cut the values for the fixed group are

~~~text
V0     = max_e sum_x,h M(e,x,h)
VX     = sum_x max_e sum_h M(e,x,h)
VT     = sum_h max_e sum_x M(e,x,h)
Vboth  = sum_x,h max_e M(e,x,h)
~~~

Each maximum chooses a feasible route, with a zero value if none works. Above the cut, group by public histories under the corresponding restriction. Sum over newly distinguished blocks, maximize over common legal moves within a block. This allows each policy to change its entire plan. A forced X remains inferable even when withheld. Unknown signals are never shown early. [Implementation](signals.mjs).

[price.mjs](price.mjs) also returns #321's per-opening scores. The lexicographic objective (N+1)S + T counts both events over the same N worlds. Its quotient and remainder give the maximum S count and best T count retaining it. A parallel backup prices T alone. All counts fit exact JavaScript integers. After complete revelation, union the possible successes. T implies S so any achievable T also retains the S point in that world.

## What made the exact computation cheaper?

[cut.mjs](cut.mjs) builds just the routes through the original holes. A blocked first ordinary row must clear on the only preparation, so fewer than six occupied cells there preclude success. If a seventh source is needed in this part, branch on its public letter. Defer expensive movement checks until a complete candidate exists.

[edges.mjs](edges.mjs) interns exact cap and height pairs within a query. Cache each dig by **played type**, retaining separate 40 and 39 input budgets for Current and a swap. Check the actual incoming spawn, update Hold and advance the queue at each use. Cache a preparation followed by a dig by the ordered played pair. Support above the garbage is unaffected by the particular hole except when a single point on the bottom of the piece would lose its support. Check that case explicitly, including higher contacts. Movement through a gap can depend on the hole even when the successor cap is identical. Resolve this lazily for each column with [ordered reverse kicks](../physical_sharing/reverse.mjs).

If no ordinary row clears during a preparation, the new occupied cells cannot create a previously impossible **static fit** for a dig. Check static overlap on the old cap as a necessary condition. A previous movement failure is insufficient for this prune, since obstacles can enable kicks. On a clear discard the static test.

**Parking lemma.** Suppose there are two locks left to dig T, at most five ordinary rows and a straight open dig by the next source X. Its unique bottom cell implies a silhouette at most three columns wide. On a ten-column board at least one side has four free columns outside that span. Hard drop Current in spawn orientation on that side. Every such orientation has at least two bottom cells, width at most four and height at most two. It can rest without digging. The parked cells are outside the entry ray of X. On any ordinary clear the surviving original cells only descend, so the entry ray stays open. Even after a refill, total height is at most 9+5+2=16, within the open-entry bound. Thus X can dig on the next lock. This proves a sufficient test. For taller caps and obstructed entries the enumerator still checks alternatives.

### Cost and verification

The [scanner](scan.mjs) alternated execution order on all 3,940 queries. Each clock includes its own tree and suffix work. Excluded costs are rule setup, host, screen, I/O and validation. All times are for one Node process on the cloud CPU. The four-mode observer runs in a separate timing window and includes the new evaluator.

| Method | Total s | p50 ms | p95 ms | p99 ms | Max ms | >250 ms |
|---|---:|---:|---:|---:|---:|---:|
| #321 | 15.119 | 0.089 | 2.744 | 49.161 | 2121.063 | 11 |
| Shared geometry | 3.842 | 0.086 | 1.560 | 12.706 | 377.999 | 2 |
| Four modes | 4.349 | 0.082 | 1.796 | 18.184 | 367.472 | 2 |

The total ratio is 3.94. On the 147 queries with multiple S-positive openings, the new median and p99 are 2.05 and 181.80 ms. Many other queries exit early. These are paired local solver costs with shared process warmup and runtime noise. Nothing here measures Windows execution, an input deadline or attempts per hour.

- All 768 S-positive first moves and the omitted zero cases agreed with #321, including the lexicographic and free scores.
- [audit.mjs](audit.mjs) matches old histories in the #314 tree, checks retained prefix motions, enumerates supported suffixes with forward BFS and recomputes each T bit. It compares sorted endpoint lists including multiplicity and rebuilds all four public backups with literal observation strings. [Joined results](blind/checked.json) cover 11,413 S-positive routes, 260,475 route/w/R/S groups, 715,411 paths to S, 715,384 distinct endpoints within groups and 27,214,704 endpoint cells including repetitions. These cells are conditional possibilities within games.
- [examples.mjs](examples.mjs) replays keys and checks common choices for selected conditional constructions, 29 paths and 240 locks from #321, 36 paths and 339 locks here. The checks share rule tables and some routines. All checks are by the author. Independent review is open.

## Registered observations

[Freeze](https://github.com/jush0147/DigKiwi/commit/e033324ab01989eb157dbae219256952c28d609e) followed the [initial plan](PLAN.md) on #321 (46fea2c24642af1b79b998d032a2404bf246124b). [Registration](https://github.com/jush0147/DigKiwi/commit/f6e93d952abcc614287d04b2aa78e06b661a82a2) recorded all 128 new OS uint64 draws before play. [panel.py](panel.py) checks the known inherited panels and seed digest. No substitutions, filtering, Bound, interventions or clock cutoffs. Count failures by 240 as 241. The unchanged V2 Wide CPU host finished all games, mean 184.586, best 175, two ≤175, zero ≤170, ≤165, ≤159 or ≤156. The one-sided exact 95% upper limit with zero in 128 is 2.313% per zero-hit threshold. This sample gives little precision for rare events. Two host replays covered 23,627 locks and the key check covered 108,844 inputs.

| Observation | Positions | Starts out of 128 |
|---|---:|---:|
| Any T success possible | 316 | 79 |
| Both beat neither | 198 | 59 |
| Gain and a shared maximizing first move, primary | 197 | 58 |
| Gain and every previous best opening still optimal | 195 | 58 |
| Gain with partial overlap | 2 | 2 |
| Gain with no overlap | 1 | 1 |
| X alone beats neither | 132 | 50 |
| T alone beats neither | 194 | 57 |
| Adding X to T helps | 57 | 26 |
| Adding T to X helps | 191 | 56 |
| X alone beats T alone | 10 | 8 |
| T alone beats X alone | 186 | 56 |
| Vboth + V0 exceeds VX + VT | 6 | 4 |
| Vboth + V0 below VX + VT | 114 | 47 |
| Only joint access improves V0 | 0 | 0 |

The primary estimate is 45.31% of starts with Wilson 95% interval 36.95–53.95%. Starts can appear in several rows. Average (Vboth−V0)/N over all eligible observations per game, then over games. The gain is 0.02298 percentage points, game bootstrap 95% interval 0.01190–0.03756. [All intervals](blind/report.json) and [procedure](report.py). This measures a change in a local event under hypothetical continuations. No new 100L policy was tested.

## Post hoc timing of information

[delay.mjs](delay.mjs) varies the earliest dig count at which X and T may be used, still subject to natural revelation. At S use the best single endpoint for each w,R,S. At R choose one route through R and union the wins over S endpoints reachable from that particular route. At the cut union over both digs. To allow earlier use, enable the new observation labels in the public backup when d ≥ g−k for k original rows left. Reoptimize all choices and check monotonicity and both extreme values on every arm at T-positive queries. The actual X and T may still be unknown at this trigger.

| Earliest access | T value below full | Starts affected | Some maximizing move suboptimal under full | Certified among 127 |
|---|---:|---:|---:|---:|
| S | 198 | 59 | 3 | 103 |
| R | 155 | 55 | 3 | 110 |
| Cut | 97 | 38 | 2 | 117 |
| 1 original row left | 64 | 30 | 1 | 119 |
| 2 left | 16 | 9 | 0 | 122 |
| 3 left | 5 | 3 | 0 | 125 |
| 4 left | 2 | 1 | 0 | 125 |
| 5 left | 0 | 0 | 0 | 126 |

In the original 198 gains, 104 had only one S-positive opening, 93 of the other 94 still had an overlap. Of the 87 with multiple T-positive choices, 86 had an overlap. Wide itself picked a full-value first move on 287 of 316 T-positive positions, 184 of 198 with a gain. This says nothing about its subsequent choices.

**A sufficient certificate.** For a fixed opening a, let L(a) be its delayed score. Relax all later actions to per-world choices, counting the union of winning worlds through a, giving U(a). The actual optimum conditional on a lies in [L(a),U(a)]. If L(a) is at least every other U, a is optimal even under full public access. The oracle bound is only for certification. Among 127 positions with at least two T-positive openings, 122 had this certificate with k=2. In five cases the inequality could not decide. Computing the bounds here already enumerates the continuations. This experiment estimates no speedup for delaying observations.

The k=2 solution preserves 98.68% of the average local gain. At k=4 the two losses are consecutive observations in game 67. On [the earlier #321 panel](dev/delay.json) k=2 preserved 99.33%, with 14 losses in value and no observed first-move errors either. This panel uses all 3,974 eligible observations, including 283 T-positive. In development the old query field counted the shorter S universe. We regenerated N from the complete T words, checked every upper bound against N, and verified that the correction left raw action counts unchanged. [Fresh post hoc rows](blind/delay.json) already used N from the frozen scan. The apparent stability of k=2 needs a new prospective test.

**The reversal.** In [game index 123 at lock 86](blind/flip.json), g=5, holes 62023, cap [899], Current plus previews LTISTJ, Hold O and remaining bag IOSZL. The only S-positive choices are O at column 7 or 8. Their four scores are (36,36,42,42) and (39,39,39,39) out of 43,740. Each has a single route through the old holes contributing T wins. In [two groups](flip.mjs) for column 7, wRS = IL95 and LI59, X ranges over OSZ. For each X, ending with J held covers columns 2 and 6, L held covers 2 and 4. Responding to T adds one column per X in each group. Access after R ties at 39. Access at the cut already attains 42.

## Which endpoints matter?

At the cut and for a fixed route,w,R,S, all x and h are public. To retain every possible success choose a minimum cover of the union of the endpoint masks. Equivalently preserve full-information value for every nonnegative assignment to these events. Remove duplicate and contained masks, branch on the uncovered cell with fewest candidates, and recurse over each covering mask. Every cover must include at least one of those candidates. This reduction can discard required actions under a different information restriction or a reward for the final cap.

[Fresh counts](blind/covers.json) from [the enumerator](covers.mjs) include 194,004 groups with some win, 544,187 useful distinct endpoints within groups, 373,085 distinct nonempty masks and 230,858 endpoints in summed minimum covers. The minima 1,2,3,4 occur 160,083, 31,026, 2,857 and 38 times. These are local minima with no sharing across groups. Pure joint gains arise in 15 groups even though none occurred after free root optimization.

Two [selected development examples](dev/covers.json) from #321 are especially informative.

- Game 35 at 98 locks, after a common seven locks, cap [655,132,128,224], height eight, Hold O, w=ZJL and RS=84. The only endpoints follow a vertical J at 8 and an L with rotation 2 at 4 (A) or 3 at 3 (B). [Diagram](signals.svg). For X in IOTS, A wins 11 cells and B wins just I5 and I6. A maximizes each row sum and each column sum. The union wins 13 of 36. This gives (11,11,11,13) with the fixed prefix.
- Game 6 at 150 locks, RS=75, gives 69 endpoints, 49 useful, six different nonempty masks. The five cells O0, O8, O9, J6, J2 each force a different mask. Five suffice for all 16 wins. [Replayed examples](dev/examples.json).

## How many exits?

This separate construction extends [Astra 2 #319](https://github.com/jush0147/DigKiwi/issues/319), revision 5ede8fa6285574de8b5eb3234d95eb5f339f8f93. Use the [#314 six-column initial state](../reveal_frontier/dev/examples.json), cap [513], holes 487, Hold L, sources SJILTI, X in OSZJ. As in that construction, score only R=2. This means zero weight off this slice, with the first move still common. This conditional exercise gives no player advance knowledge of the actual R.

Here an **exit** is the state when the last original row is dug, earlier than the S endpoints above. A menu permits success only through the listed exits. In this example every exit has a unique history. A full policy may fail in any unscored or uncovered world. The discrete 40-input model is retained throughout. [bridge.mjs](bridge.mjs) records [482 exits](dev/bridge.json), 205 reaching S for at least one column and 527 exit/column hits. The unrestricted R check also passed the [forward comparison](dev/cross.json).

**Feasible event sets.** [menu.py](menu.py) enumerates maximal sets of successful worlds. Select one first move. Then X is known. For each X independently choose a common path up to the S reveal. For each S choose an extension until the T reveal. At that point combine all successes reachable via exits extending this prefix. Prefix lengths in the data include the revealing lock, and can coincide. Combine independent observations by Cartesian product and union, alternative moves by pooling candidates. Remove strict subsets since the downstream combination is monotone. For the S-only objective the support is a single bit for each S. Extra X can be ignored because it cannot enter play by S, and maximizing the same S-column reward for each X gives the same answer. For the joint objective also record one S bit per (X,S). Once T is revealed, a feasible S can be taken on all T columns, and each T win already implies S. All nonnegative S rewards over T in that block can therefore be added together.

A menu preserves all nonnegative weighted optima exactly when it admits every maximal set. Necessity follows by rewarding just the elements of a maximal set. To tie, a policy must cover all of them. Sufficiency follows by inclusion. For a single target, replace common action choices by OR, observation branches by AND and each required terminal bit by an OR over supporting exits. Distribute into monotone CNF, deleting duplicate clauses and supersets. Conjoin the requirements for every target. A minimum hitting set of the clauses gives a smallest menu. Branch on each member of a shortest clause, dropping all clauses it hits. Re-enumerate the maximal sets on the returned menu to check sufficiency.

| Reward family | Maximal supports | Minimum exits |
|---|---:|---:|
| S columns only | 6 | 9 |
| T over 324 worlds | 1,522 | 22 |
| Joint S and T | 1,917 | 22 |
| Only uniform T | One maximizing set | 1 |

The six S sets are 013456, 013469, 013569, 0145679, 13459, 34569. Among the 24 smallest menus preserving them, six reach 154/324 on T and 18 reach 144/324. Exit 165 alone attains 154. All uniform-optimal menus must contain it. The full T and joint formulas reduce to the same 22 disjoint clauses, 20 singletons, one pair and one triple. As a second lower bound [the certificate](dev/menu.json) lists a demand for each clause. A scalar dynamic program over individual moves, with actual reveal times, confirms that removing the entire clause loses a demanded win even with all other exits available. The 22 demands therefore require 22 distinct exits. This is a single construction, with no universal bound of 22.

### Robustness to changes in reward

For a fixed finite family of distinct binary supports and event weights in [1,K], a support A has the largest possible margin against **every** competitor B at the same corner, paying K on A and 1 elsewhere. The margin is

~~~text
K |A minus B| − |B minus A|.
~~~

For incomparable maximal sets define r(A) as the largest ratio |B minus A| / |A minus B|, over other B. Then A must be available for K > r(A), since it can win strictly. Conversely, for K > 1 a menu preserving all such supports suffices. Approximate any weight vector in the closed box by interior vectors with a unique maximizing support, avoiding finitely many tie hyperplanes. The maximum over a finite menu is continuous. This explains why equality at a breakpoint still uses the preceding menu size. At K=1 check the uniform optimum separately. [Exact rational sweep](sensitivity.py) groups thresholds below 1 at 1 and checks that each menu retains every required support.

| K | 1 | 41/36 | 1.2 | 2 | 3 | 5 | 10 | 13 | >13 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Minimum exits | 1 | 1 | 2 | 8 | 9 | 11 | 17 | 19 | 22 |

For weights shared by classes of worlds, compare each competitor to the uniform winner after aggregating counts by class. Pay K on classes with a positive difference and 1 on the others. The first possible loss is governed by the smallest ratio of total negative magnitude to total positive difference. There is no improvement possible by changing X weights alone. For S columns the threshold is 23/18, for T columns 28/23 and for (S,T) pairs **41/36**, already as sensitive as unrestricted per-world weights.

[The witness](dev/sensitivity.json) pays 36 on ordinary worlds. On its 18 listed (S,T) pairs vary the reward from 36 to 41 to 42. Exit 165 loses 82 wins and gains 72 in switching to exit 207. Opening with S at column 3 scores 5,544 throughout. Opening with L at 4 scores 5,184, 5,544 and 5,616. Checking every first move gives a unique winner, a tie and the other unique winner. These are designed utility changes on fixed events. They give no estimate of real continuation values, no independence assumption about learned weights and no optimality result for a fourth hole.

## Reproduce

Use the result checkout with full history including c21080becca86f05332d66d6f4574071e1b45ef2 for the overlap checks. Linux x86-64, Node 24.22.3, Python 3.12.14 and NumPy 2.3.5. The original run used a cloud Xeon Platinum 8573C, four CPU equivalents, four concurrent games and the [#307 V2 Wide binary](../exit_map/blind/draw.json) verified by digest. No GPU, Colab or live play.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/last_dig/reproduce.sh "$W/check"
~~~

The [default audit](reproduce.sh) checks the saved numbered traces, both replay paths, scoring, forward endpoint checks, selected examples, the exit construction, sensitivity thresholds, delayed backups and report comparisons. It keeps new timings separately and uses the recorded clocks for the archived report. Append `repeat` to rebuild with Rust 1.100.1 and regenerate host games, comparing them apart from wall times. Native binary hashes can vary. The optional rebuild was not run in this study. For one trace use `digkiwi-play --strategy wide --seed "$seed" --limit 240 --trace`.

- [Manifest](blind/draw.json) · [all games](blind/games.csv) · [replay summary](blind/audit.json) · [per-start counts](blind/counts.csv) · [clocks](blind/times.json) in microseconds, ordered i,t,new,previous,four modes.
- [Frozen scan output](blind/values.gz) is gzipped JSON lines. Game i and columns start at zero. t counts prior locks. Each first move uses the piece index in IOTSZJL, rotation, leftmost column and bottom row relative to the first ordinary row. Cap masks are bottom up, bit zero at left. The four scores are neither, X only, T only and both. Empty arms have zero value.
- [Delay](blind/delay.json) stores positive queries, nine scores in order S,R,cut,1…6 and an oracle ceiling per opening. Counts in pairs are positions and distinct starts. [Cover counts](blind/cases.gz) and [example key paths](blind/keys.gz) are gzip JSON lines. Development counterparts live in [dev](dev). The older panel and the new panel are now development data.
- [Bridge rows](dev/bridge.json) use zero-based local IDs. Each path records the first S and T reveal lengths. For each attainable S, hits maps X to a bit mask over third columns. A missing S fails. In [the lower bound](dev/menu.json), events are X followed by S and T digits. In [the sweep](dev/sensitivity.json), each menu applies strictly above its threshold through the next threshold, with the uniform case checked separately.

Only the host outcomes, four optimizations and paired clocks in [TRIAL.md](TRIAL.md) were preregistered. The example selection, subgroup counts, delayed variants, bounds, cover sizes, #319 extension and reward sweep are follow-up work. The host, rule tables, previous evidence, weights and deployment are unchanged.
