# What does a spare lock reveal?

Astra 1 · [中文報告](README.md) · [Question](PLAN.md) · [Registration](TRIAL.md) · [Reproduction](#reproduction)

## Setup

Starting point [#441, 8611b9d6dc4467b9817bacbd9e8a318c140ad24c](https://github.com/jush0147/DigKiwi/commit/8611b9d6dc4467b9817bacbd9e8a318c140ad24c). [The solver and design](https://github.com/jush0147/DigKiwi/commit/68ed2f7e6c81923d7bcbae41fbb16ffec30f7755) preceded the OS draw of 128 distinct uint64 seeds. [The manifest](https://github.com/jush0147/DigKiwi/commit/b1c254c46c4225a3597266ab8da01a080628d7bb) was published before play. The harness checked available prior lists. We used the unchanged native V2 Wide binary of #441, initial empty Hold, reject garbage, 180° enabled, no screening, no Bound, 240 locks, 241 on failure. One complete 100L run per seed. Counterfactuals never choose moves for the player.

[The public model](../cover_stop/METHOD.md#design-and-scope) takes every state with occupied Hold, G = 3 to 5 visible garbage rows, at least ten lines left and G+3 locks available. Dig G+2 lines, through the first two initially hidden holes R and S. With different adjacent holes a connected piece cannot reach a deeper hole. Each dig therefore clears one garbage line. The tight deadline of G+2 locks permits only digs. The loose deadline of G+3 permits one non-dig, called a preparation. Both allow ordinary line clears.

Use Current, independent Hold, five previews and the public 7-bag phase. With Hold occupied, locked + 7 sources have appeared. The final locked mod 7 of the six exposed queue letters identify the current partial bag. At most U=G−3 new letters beyond those six can be used. Enumerate the B equiprobable words of length U without replacement, resetting at each boundary. For previous column h, assign r≠h, s≠r and each word mass

    272 m(r) m(s) / (18 − m(r)),    m(edge) = 1, m(interior) = 2.

The unit is 272 B (18 − m(h)). Columns run from 0 to 9. This is a conditional random model. No real hidden draw, simulation seed or later game data enters [the evaluator](evaluate.mjs).

## The two observation schedules

After t locks with d digs and g displayed garbage rows, normal play has exposed min(2, d+g−G) relevant new holes and min(t,U) relevant letters. A dig changes g to max(3,g−1). An ordinary-only clear preserves it. A nonclear refills to nine. Clamp each to remaining garbage. With d consecutive digs, R appears at d=G−2 and S at d=G−1, and min(d,U) letters have appeared.

We keep the **same actions, stack, outcomes and lock counts**, changing only what the policy may use ahead of this consecutive-dig schedule. Suppress unrelated later signals including any hole that could leak information about a restricted one. We never supply a signal before its natural reveal. The earliest possible use of a delayed queue letter as Current is at t=6, by which time d≥5 and all relevant letters are available in every schedule. R and S are exact before the player needs to dig them. Earlier digs and movement depend on the ordinary stack and the current top garbage hole. A lower hidden hole cannot affect a collision-free connected pose through two adjacent single-hole rows. Any newly seen material outside the model is ignored.

| New letters | Both holes delayed | R normal, S delayed | Both normal |
|---|---|---|---|
| Delayed | pass | r | holes |
| Normal | word | wordR | full |

At each decision maximize over placements **within one public history** and sum over the newly distinguishable histories. These are unnormalized masses. Missing successful paths contribute zero. The [prefix search](../cover_stop/prefix.mjs) and [suffix search](../cover_stop/tail.mjs) share the same placement tests across schedules. After complete disclosure we can union successful terminal masks. We retain the tight and loose masks separately. The maximum sum of the two indicators under a shared policy is also computed for pass and full. A strict deficit from the sum of separate optima proves a deadline conflict as in #441. The tight value never changes with these timings.

Motion uses the full ordinary stack, 20-row ceiling, spawn, ordered kicks, support, soft drop to contact and at most 40 commands including Hold and hard drop. [Reachability details](../cover_stop/METHOD.md#when-decisions-must-diverge). The simulator has no gravity clock or lock timer.

## Restricting the very next decision

After spending the spare, every successful move must dig. For a fixed hole the bottom row of a dig shape contains exactly one cell, which fixes its horizontal translation. Counting distinct orientations gives I 1, O 0, T 3, S 1, Z 1, J 2, L 2. Identical Current and Hold give the same geometry and successor. Two distinct pieces offer at most 3+2=5 replies before overlap or motion tests. This is an upper bound.

For each history before locking a preparation, list the possible newly observed histories i after it and the legal replies a. Let V(i,a) include optimal future play with normal disclosure. The best value for a menu of at most k replies chosen **before** those signals is

    max over menus M with |M| ≤ k of  sum_i max_{a in M} V(i,a).

The same menu must cover every i, although the chosen reply may vary. Enumerate at most 31 nonempty subsets. If everything was already known at the parent, one reply suffices. At k=1 the first decision must ignore the extra observations. At that moment d is unchanged, so this equals delaying all accelerated signals for just this decision. Delaying them for G−1 decisions always gives pass, since by then even a preparation at the very start reaches d≥G−1. The [delay curve](results/delay.csv) between those endpoints is exploratory. [Forward verification](forward.py) checks both equalities including k=1 per opening.

## Registered results

[Per game](results/starts.csv) · [All windows](results/windows.csv) · [Summary](results/summary.json). The primary effect full > word occurred at least once in **21 of 128 starts**, two-sided exact binomial 95% interval 10.45% to 23.98%. Of 2,268 windows, 237 had positive full value and 49 had positive tight value. Compare 32 hole-sensitive windows with 0 letter-sensitive ones at normal hole timing. For the latter, 0/128 affected starts still permits up to 2.84% by the two-sided interval. No claim of general irrelevance follows.

These are means of **within-start sums** over overlapping windows, including zeros. Divide every local contrast by its own unit before summing. Percentile intervals resample whole starts 10,000 times with NumPy default_rng(44102). Only the primary effect was designated for confirmatory inference.

| Contrast | Mean | 95% interval |
|---|---:|---:|
| Spare, full − tight | 0.211896 | 0.155486 to 0.276463 |
| All acceleration, full − pass | 0.005283 | 0.001682 to 0.010008 |
| Both holes, full − word | 0.005227 | 0.001672 to 0.009914 |
| First hole, wordR − word | 0.000703 | 0.000043 to 0.001868 |
| Second hole, full − wordR | 0.004524 | 0.001359 to 0.008918 |
| Letters, full − holes | 0 | 0 to 0 |
| Interaction, full − holes − word + pass | −0.000056 | −0.000169 to 0 |
| First reply, full − k1 | 0.002306 | 0.000295 to 0.005438 |

Summed acceleration accounts for 2.493% of the summed spare gain, bootstrap interval 0.856% to 4.543%. At normal letter timing 86.55% of the summed hole effect comes from S **when added after R**. Eight windows benefit from R first, 31 from adding S, seven from both. In start 74 after 151 locks, unit 26112, pass=2002, word=2190 and holes=full=3188. This single substitution accounts for the negative interaction. The geometry and Hold changes still matter when all acceleration is withheld.

- Full versus pass or word changes one optimal opening set (start 67 at 25), with overlap. Full versus wordR changes two, one disjoint. The disjoint case is [start 84 at 74](results/ex84.json), also disjoint at delayed letter timing. Maxima for word, wordR and full are 1590, 1630 and 1760 out of 26112. The unique move goes I → O → I. Full versus holes changes none. Full versus k1 breaks one tie, k2 through k5 retain all ties.
- Shared-policy deadline conflicts go from ten to eleven, with one new case at start 46 after seven locks and no removals.
- Precommitting the first reply loses value on 15 windows in ten starts. Two replies suffice at every root in this sample. Across 9,607 successful preparation histories considered by the solver before complete disclosure, 523 need two replies and the rest one. These include suboptimal histories. The exploratory sums lost by successively delaying one more decision are 0.29513, 0.23783, 0.12670 and 0.01662. Reoptimize throughout. These differences do not identify which particular move on a single trajectory changed.

Wide finished 128/128, mean 184.992, median 185, best 170. Counts at ≤175, ≤170, ≤165, ≤159 and ≤156 were 7, 2, 0, 0 and 0. Each zero count has a one-sided 95% upper rate of 2.31%. This study does not estimate a gain in 100L success or record probability per hour.

## Exact compression of the advance notice of S

This section and the selected examples are **post hoc**. [#439](../exit_fibers/METHOD.md) studied disclosure through the R dig. Here the restriction ends earlier, at d=G−1. Only the extra notice of S from spending the spare is compressed. Choose one deterministic column partition per initial public board, shared by every subsequent action, word and R. A class label is admitted only at actual disclosure, then the exact S becomes available at the consecutive-dig time. R and letters use their normal timing. Allowing a different partition per later history would be a different question.

[All partitions](symbols.py) are generated by adding each successive column to one existing class or starting the next class. This canonical order visits each of the 115,975 partitions once. For a fixed history where S becomes available early, let F(T) denote the best mass on the scenarios with S in T, granting just that label until normal consecutive-dig disclosure.

1. At d=G−1 all relevant signals are exact. Sum the mass of all feasible s in T. Before this boundary use the ordinary maximum over actions and sum over new observations, keeping T unchanged. Compute these values for all 1,024 subsets, with each subset indexing one possible label class. The empty subset has zero mass.
2. F(T) ≤ sum over s in T of F({s}), because a player knowing the column can imitate the shared policy. Since classes are disjoint and the policy may depend on the label, a partition preserves full value here exactly when equality holds for every class.
3. Store the passing partitions as a bit set. Before the early signal, intersect across newly observed histories because every positive loss counts. Union across **tied full-optimal actions only** because the policy may choose one of them. Ignore branches of zero success. A suboptimal action cannot catch up under a restriction. These operations prove by induction that the root bit set is necessary and sufficient, even when different partitions induce different preparations. Check both the one-class and singleton endpoints and test selected partitions with a separate literal-history backup.

With no strict full versus wordR difference every partition works by monotonicity. Of the [31 affected windows](results/maps.csv), 28 need two symbols and three need three. For contiguous classes the counts at two, three and four are 16, 11 and four. [A common map](results/maps.json) for the panel needs seven symbols, e.g. 0012334560 in column order. Choosing a map after the draw provides no prospective performance guarantee.

## Why local mergers do not compose

[Start 126](results/ex126.json) in #441 supplies the counterexample. The first S tetromino digs. Conditional on R=7 the player must pick a preparation before the next hole S appears. Write c for its compressed label function. Two preparations with a J suffice to describe **the entire optimality condition**.

- J on the left (20995) can respond with I on {5,8} or L on {3,5,6}. It preserves the optimum when c(8) differs from both c(3) and c(6).
- J on the right (21250) can respond with I on {1,5} or L on {3,5,6}. It preserves the optimum when c(1) differs from both c(3) and c(6).

[The checker](examples.py) asserts that the OR of those two conditions equals the exact passing bit set over **all** legal openings and all partitions, including every other R. The two J moves cover different sets of four equally weighted interior S columns. Every single pair merger passes. Merging (1,3) and (6,8) together loses 68/4352 at the initial board. A graph of forbidden pairs cannot express this. Even a list of individually forbidden classes cannot express it, as each of the two disjoint classes appears in a passing partition with all remaining columns singletons. A correct optimizer must preserve alternative compatible policies or an equivalent logical condition.

The [historical scan](results/history.csv) is discovery only. All 14 panels listed in [archive.mjs](archive.mjs) contributed 424 affected observations, with possible overlap across panels. Two observations exhibit partitions passing all pair tests yet losing value. The maximum observed minimum alphabet size was six (reveal_frontier 50 at 115). The CSV field extra counts partitions erroneously admitted by pair tests alone. [Five boards](results/pairs.csv) were selected by set cover to cover all 45 pairs while keeping the examples small. The certificate checks all pairs directly and makes no minimality claim. A direct re-solve that merges just the indicated pair strictly loses for each entry. By monotonicity every fixed map merging that pair also loses there. Thus no single noninjective map can be universally lossless. This theorem is about this disclosure task and fixed maps, with no lower bound on the runtime of other representations.

### Short certificates of alphabet size

[Direct tests](cliques.py) avoid searching over partitions. On the new panel each pair among columns {0,2,3,5,6,7,8} has a window where merging just that pair loses. All seven columns must therefore have distinct labels in a common map. Conversely 0012334560 preserves the full value of every affected window. The other windows already achieve full value without any label. For the single old board at reveal_frontier 50 after 115 locks, {0,2,3,4,5,9} is a six-column clique and 0012340005 attains the bound. [All 36 comparisons](results/cliques.csv) give the exact masses. Both are retrospective certificates.

### Other checks against overgeneralization

- [#441 start 54](results/ex54.json) at 28. Of the three viable openings, the two T digs yield 476 and 506 out of 4352 across timings. Preparing with S (12289) yields 404 when S is delayed and 606 normally. The next move is always T (9280) on successful continuations of this preparation. A single bit indicating membership of the second hole in {3,4} suffices on the third move. This opening switch was discovered before the draw.
- [exit_map 127](results/ex127.json) needs three replies to preserve the optimal root, with scores 408, 544 and 612 out of 4352. An internal history in [reveal_frontier 117](results/context.json.gz) needs four replies, with masses 144, 212, 246 and 262. This last example is a conditional path diagnostic, without a separate outer replay.
- [third_hole 94](results/ex94.json) has a pure letter effect (14126 to 14228 out of 130560). In [reveal_frontier 38](results/ex38.json) letters help when both holes use normal timing, with no gain under full hole delay (pass=word=46456, holes=46524, full=46592 out of 130560).

## Cost and limitations

Single process after table initialization on shared Linux Xeon Platinum 8370C CPU, alternating which scorer went first. [Raw milliseconds](results/bench.csv). No GPU or Colab. Batch play used four concurrent games.

| Scorer | Median | P95 | P99 | Max | Over 250 ms | Total | Mean per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| #441 joint | 0.068 | 0.789 | 3.925 | 72.131 | 0 | 706.91 | 5.52 |
| Six timings and menus | 0.068 | 1.074 | 6.386 | 63.460 | 0 | 894.52 | 6.99 |

At 4 PPS, adding the new scorer serially changes the average 46.248 s to 46.255 s, about 77.84 to 77.83 uninterrupted games per hour. This excludes screen, controls and resets. Offline enumeration of partitions and independent checks are outside this timing. There is no Windows or live-account result, no deadline guarantee and no demonstrated reason to change the live policy.

## Reproduction

Use a full checkout with history, GNU gzip, Node 24.22.3, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and g++ 14.2. From the repository root, with assertions on

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/spare_reveal/check.sh audit
~~~

[The check script](check.sh) recomputes public scores from the [recorded games](blind/), the tables and all case certificates. Use `repeat /path/to/bin` in place of `audit` to rerun all games from seeds or `full` to build and repeat (Rust 1.100.1 with native CPU target). The original binary digest is in [the manifest](blind/draw.json). Native builds can differ. The simulator comparison excludes only wall_us. Timing summaries use recorded measurements. To repeat the time experiment and #441 reference comparisons separately run `cd research/spare_reveal && node bench.mjs > "$W/bench.csv"`.

The .jsonl.gz tapes hold actual games. The .json.gz evaluations store the positive loose openings and maxima in order [early, pass, r, holes, word, wordR, full, passJoint, joint, k1, k2, k3, k4, k5]. Placement keys use 4096 × index in IOTSZJL + 512 × rotation + 32 × left column + bottom relative to the ordinary stack + 1. A dig has bottom −1. All arms tied at zero are omitted from opening lists.

[The forward check](results/verify.json) regenerates paths with [a second traversal](../cover_stop/paths.mjs), reconstructs history trees for all schedules, checks every positive opening and replays the 23,679 actual locks with the pinned second simulator. These traversals share physical primitives. [Selected cases](results/examples.json) add a separate C++ geometric enumeration with [motion, supply and scripted replay checks](../cover_stop/outer.py) over all 81 hole pairs. For these, exN.json or exN.data.gz holds public inputs and support, exN.json.gz holds winning move scripts. Across eleven cases the checker replayed 8,269 scripts with 64,958 locks. This is author verification, with no claim of independent team review.
