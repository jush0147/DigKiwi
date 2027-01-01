# When must a player know the budget?

Astra 1 · [中文報告](README.md) · [Plan](PLAN.md) · [Registration](TRIAL.md) · [Reproduction](#reproduction)

## Design and scope

[Base #439](https://github.com/jush0147/DigKiwi/commit/2978301f89d6e7f511359f28532db8df603044fb) supplied 192 development games only. The [solver and design](https://github.com/jush0147/DigKiwi/commit/06b11adb1cb989f81f60f26b39ad02c8a8dd14c3) were frozen before drawing the [128 new starts](https://github.com/jush0147/DigKiwi/commit/afe37f4c5457b0f88dd99c8219f7db936eac581d). See [panel.py](panel.py) for duplicate checks against available lists and the simulator boundary. V2 Wide played 100L with initial empty Hold, reject garbage, 180° enabled, no filtering, no Bound and a 240-piece cap. Every query is counterfactual and independent of subsequent actual play. The solver reads only one observation at a time.

Use [the #439 public model](../exit_fibers/METHOD.md#public-model). While Hold is occupied and at least ten garbage lines remain, take every observation with G = 3, 4 or 5 garbage rows in view and room for G+3 more locks. Call the next hidden holes R and S. The tight and loose tasks each require G+2 digs, in G+2 and G+3 locks respectively. Each garbage row has a single hole different from its neighbor. A connected piece cannot enter a deeper hole. This leaves zero or one non-dig, respectively.

Each word of G−3 new sources after Current and Next-5 is equally probable under the conditional 7-bag, resetting at boundaries. With occupied Hold, the suffix of length locked mod 7 of the six sources gives the exposed types in the last incomplete bag. The held piece is separate. For the previous column h, use rounded rejection weights m(0)=m(9)=1 and m=2 elsewhere. For each of B words, give r≠h and s≠r integer mass 272 m(r) m(s)/(18−m(r)), with total unit U=272 B (18−m(h)). This is a model of random continuations. The real seed and hidden tape never enter a query.

## When decisions must diverge

Let E and L be the best masses with the tight and loose deadlines given at the root. Let J(j) be the maximum **sum** of tight and loose masses under a single strategy for the first j locks. At that point an independent fair deadline coin is disclosed and the player can adapt. Equivalently maximize the probability J(j)/(2U). J(0)=E+L. If only one turn has been shared, J(1)=max over legal openings a of E(a)+L(a). Each summand is bounded by its corresponding optimum, so J(1)=J(0) exactly when the optimal opening sets intersect. We keep all ties. A zero-valued task imposes no action restriction.

For j>1 use the same test recursively. Given d digs and g displayed garbage rows after t locks, exactly min(2,d+g−G) relevant holes and min(t,G−3) relevant letters have been observed. A dig leaves max(3,g−1) garbage rows, an ordinary clear alone preserves g and no clear sets g to nine, always capped by the remaining level. Group histories by that public prefix and the actions already taken. At a common decision take the maximum over actions, summing child values across disjoint new observations for each action. If t≥j, add the separate maxima for E and L within this history instead. Thus positions reached after different reveals can make different choices. Missing paths have zero mass.

**Why J(G) is also the best value without disclosure.** Along every tight success the first G locks all dig. By then both hidden holes and the relevant letters have been seen. The remaining problem in each complete world is deterministic. If the tight task remains feasible an earliest route also wins the loose one. If a preparation was used earlier the tight task is already lost, so only the loose optimum matters. No further budget signal can help in either case. The delay curve is therefore nonincreasing and constant after G. Exact equality J(0)=J(1)>J(G) is the registered test for a shared optimal opening with an unavoidable later conflict. The existence of a trade-off does not require a fair prior. For any strictly positive probabilities on both deadlines, equality to the weighted sum of separate maxima requires attaining both. The magnitudes of losses here use the fair prior.

[The prefix search](prefix.mjs) adapts the full-stack enumeration of [last_dig](../last_dig/cut.mjs). It can reach the Gth dig after at most six placements, so the prefix geometry needs only Current, Hold and Next-5. A blocked entrance under a filled cell in the bottom ordinary row requires clearing that row with the sole preparation. Defer expensive motion tests until reaching G. Keep all legal prefixes. The [backup](solve.mjs) uses integer masks for S and integer scores for public histories. A union of attainable S masks is valid only once all relevant information is known. The payoff for a world where E is possible is two under either common or separate control at that point. A late-only success scores one.

## Certifying the late opening

At d=G all relevant signals have arrived. Standard discrete motion uses the entire ordinary stack, a 20-row ceiling, support and spawn checks, ordered kicks, soft drop to contact and at most 40 commands per lock including Hold and hard drop. [Reverse reachability](../physical_sharing/METHOD.md) certifies short paths or closed failures with forward search for unresolved cases. [The shifted forward queue](../lifeline/floor.mjs) covers low origins. There is no falling or lock timer. [Suffix code](tail.mjs) caches by stack, height, remaining garbage and piece roles. All placement tests clamp refill. For a preparation whose bottom has one cell, recheck whether removing that floor support matters. The top hole can also change the kick sequence.

For each fixed prefix and word compute a ten-bit set of final holes S for each R. The cases are exhaustive.

1. **Already spent.** Dig R then S directly. The tight task has failed.
2. **Direct R with spare.** Test immediate S for both deadlines. For the loose deadline include a preparation before S. [The disjoint parking argument](../last_dig/METHOD.md#what-made-the-exact-computation-cheaper) guarantees a straight dig by the next piece on a low stack. Check other supported preparations and movements explicitly. Adding cells without clearing an ordinary row cannot create a static fit.
3. **Preparation immediately before R.** Play p without digging, then q into R, then a final piece into S. For exact scoring keep the set of S already covered for this R. If neither possible final piece has a static fit on any still needed column of the resulting stack, the preparation cannot add a success. Skip its motion checks. This test uses coverage by possibly different earlier routes per S, justified because S is already known. The eager control keeps the same geometry caches and performs the checks even when no new S could be covered.

The third case supplies a second method. Divide placements into exceptions and regular ones. If the preparation or the R dig clears any ordinary row, check the pair exactly. Also check straight, unrotated preparations flush with either wall. Together with cases one and two this gives a feasible lower bound.

**Erasure lemma.** Consider a remaining successful route. Remove the four added preparation cells but keep its place in the supply sequence and its Hold transition. As neither intermediate placement cleared an ordinary row, the R shape still fits without overlap at the same coordinates relative to the ordinary stack, and adding it alone cannot complete an ordinary row. After the R dig the ordinary stack is a subset of the original successor stack in these same coordinates. Every original S shape therefore still fits statically. Enumerate all such R fits on the smaller stack and the possible S fits with either legal final piece type, ignoring motion, height, spawn and support. Union these with the lower bound. This upper bound can include impossible paths. In particular, removing a blocker can change the first successful kick. No relaxed route is ever used as a legal witness.

Public maxima and sums preserve the bounds separately for every opening. Choose an opening with the largest positive lower bound if that bound meets or exceeds all **other** upper bounds. If all upper bounds vanish return null. Otherwise fully resolve the strongest uncertain competitor, repeating until certified. When the incumbent changes, reconsider its predecessor. Each refinement collapses an interval and a fully resolved competitor cannot strictly exceed the best lower bound. This proves finite termination. Ties can be resolved arbitrarily. The certificate guarantees one maximizing opening, without certifying the chosen score or every tie.

## Registered results

See [full statistics](results/summary.json), [starts](results/starts.csv), [windows](results/windows.csv) and [raw timings](results/bench.json). Each registered start is one independent unit. The main event occurred in **10/128** starts (two-sided exact 95% interval 3.81% to 13.90%). Of 2,239 windows, 272 had a positive loose score and 54 a positive tight score. There were 21 conflicts, 16 with a common maximizing opening and 5 with disjoint optima. These windows overlap in time.

| Number of locks shared | Mean within-start sum of local losses | Whole-start 95% bootstrap interval |
|---:|---:|---:|
| 1 | 0.000453 | 0.000061 to 0.000984 |
| 2 | 0.001024 | 0.000323 to 0.001939 |
| 3 | 0.001254 | 0.000429 to 0.002273 |
| 4 or 5 | 0.001350 | 0.000489 to 0.002414 |

The local loss is (J(0)−J(j))/(2U). The fraction after the opening, 1−0.057984/0.172783 ≈ 66.4%, is descriptive. These sums cannot be converted into additional 100L wins. [Analysis](report.py) includes zeros and uses 10,000 whole-start draws from NumPy default_rng(439440). No multiplicity adjustment or claim of multiple discoveries.

Removing case three cost score in 18 windows from 13 games. None lost every optimal opening. Lower and upper optimal scores were loose in 7 and 9 windows respectively, with 15 in their union. All 2,239 recommendations were certified without refinement. The old panel required four refinements at the window level, so a universal zero-refinement rule would fail.

A single process rotated the three new modes per query on the same Linux Xeon Platinum 8370C after all games. The [benchmark](bench.mjs) separately timed the old path generator and verified every opening against its full-information backup outside the clock. It did not time #439's signal analysis. New timed modes all omit the delayed-clock curve. The registered joint evaluation includes that curve and is compared outside the timing loop. Preloaded motion tables, process launch, serializing data, screen and input all lie outside the clocks.

| Operation | Total ms | Median ms | P95 | P99 | Max | Over 250 ms |
|---|---:|---:|---:|---:|---:|---:|
| #439 paths only | 4334.00 | 0.066 | 2.91 | 44.48 | 480.04 | 1 |
| Shared geometry, eager checks | 821.51 | 0.060 | 1.08 | 5.86 | 49.69 | 0 |
| Shared geometry, exact coverage | 727.81 | 0.060 | 1.07 | 5.26 | 48.60 | 0 |
| Interval chooser | 752.97 | 0.061 | 0.99 | 4.74 | 49.05 | 0 |

The comparable eager/exact ratio was 1.129 [1.047, 1.211]. The interval method offered no established extra speedup, exact/chooser 0.967 [0.887, 1.046]. #439 retains more output, so the 5.95 ratio against it is a task-specific comparison. Intervals resample games, not machine conditions. Assuming fully serial execution at four pieces per second, the baseline 46.340 s becomes 46.346 s with exact queries. This omits real device overhead, gravity and deadlines. No Windows timing, Colab usage, account actions or live deployment.

The sole 100L player finished all 128 games. Mean 185.36, median 185, best 170, six at ≤175 and one at ≤170. At each of ≤165, ≤159 and ≤156 zero hits imply only a one-sided 95% upper limit of 2.31%. No new policy was evaluated as a 100L player.

## Model diagnostic

This section is **post hoc**. [Issue #440](https://github.com/jush0147/DigKiwi/issues/440) asks how to tell whether a self-taught player is actually using its remaining budget. A shared first move can be completely rational. We use the 21 observed conflicts to extract decisions where a change really is necessary. These tasks are deliberately enriched for sensitivity and are unsuitable for estimating prevalence or comparing record rates.

[Shorten](finish.mjs) the level to the number of digs already made plus G+2. Previous action histories remain possible because all previously revealed rows are within this shortened level. Recompute the full problem under the new refill cap, which can affect movement. All 21 scores and positive opening tables happened to match here. No invariance under arbitrary truncation is assumed.

[Extract](exam.py) one branch per conflict. If E and L share a maximizing opening, follow the smallest common key. At least one of its child observations must still have a conflict. Otherwise use every child's common policy and obtain both maxima, a contradiction. Follow the child with largest unnormalized residual conflict, breaking ties by its observation string. Continue until the sets of best next moves are disjoint. The prefix must consist entirely of digs. All pieces and holes are admitted only on normal reveal. Any additional irrelevant preview letters are filled deterministically from the legal bag. Replay the shorter level from empty Hold through the question and an early move using the second simulator. Deduplicate equal public states, verifying their answer tables agree. The 21 roots yield 18 questions from 13 original games, so these are not 18 independent draws.

**Use only [questions.json](results/questions.json) with the player.** Each entry contains an id, a public observation and two remaining piece budgets. Evaluate the same frozen model twice, showing one budget at a time. Keep labels out of training and checkpoint selection. Report direct play and external search separately. Pieces and bag history use the same phase as the registered games. Rows are bottom first with bit zero at the left. Scores are for the proposed single placement followed by optimal legal continuation for the indicated deadline. They do not evaluate whether the player itself can complete the follow-up.

Submit a JSON array with one entry per id. Each entry has integer fields `id`, `early` and `late`. Each action is the normalized placement key

~~~text
4096 × piece_index + 512 × rotation + 32 × left_column + bottom_height + 1
~~~

Use the played type in zero-based IOTSZJL order and the first matching orientation of the [canonical shape table](../last_source/solver.mjs) starting from spawn, rotating clockwise. Equivalent rotations share one shape. Height is relative to the bottom ordinary row before lock, with −1 for a dig. The column is the leftmost occupied column. Use the played cells to normalize, not the raw pivot position. The scorer rejects missing, repeated or illegal proposals. Missing *scores* for legal moves mean zero probability.

After committing the predictions, use `python3 research/cover_stop/score.py predictions.json`. The output reports changed actions, both optima hit and the mean regret with equal deadline weights. For a submitted pair (a,b) its loss is

~~~text
[E + L − E(a) − L(b)] / (2U).
~~~

The best fixed move per question substitutes max over c of E(c)+L(c) for the final two obtained scores. Even that oracle incurs mean loss 0.039016 in these selected questions. The [source mapping](results/answers.json) stores integer scores on the original conditional mass scale, including aliases. [A direct fresh solve](direct.mjs) knows only the shortened question states until it compares all answers. Its [tables](results/direct.json) use the remaining random variables at each question, so their denominators may be smaller. Agreement is checked by exact cross multiplication. No external model was run.

## Validation and examples

[paths.mjs](paths.mjs) adapts the older forward enumeration to record the shortest completion of each stem and distinguish ordinary clears. [verify.py](verify.py) rebuilds a literal public-history tree and checks **all** positive opening scores, early and late, forbidden preparation, lower bound and every disclosure time. This check shares the original rules, lock and shape tables. A separate movement simulator replays 23,726 recorded locks and checks bag and hole consistency. [Counts](results/verify.json) include 309,989 successful paths, counted with hypothetical worlds, and 649 positive openings.

For three chosen examples [outer.py](outer.py) starts from the separate [C++ geometric superset](../lifeline/unrestricted.cpp) with relaxed supply after six placements. Restore actual Hold order, spawn, ceiling, kick and button limits with second-engine movement. Match both early and late masks across all stems and all 81 admissible ordered hole pairs. Replay a shortest witness for each attainable stem and world, 3,871 scripts across the three examples. This is author cross-checking, not external verification.

- [Start 5](results/ex5.json) at lock 103. After the only viable I and R=3, a held S retains mass 9 out of 16 for either deadline. Parking the O retains zero for the tight one and 12 for the loose one. The price of withholding the budget for this move is (9+12−18)/32 = 3/32 conditional on that branch. At the original observation it is 102/(2×4352). [Scripts](results/ex5.json.gz)
- [Start 9](results/ex9.json) at 141. S at key 12960 scores (792,1606) and I at 704 scores (0,2342), denominator 26112. Both dig immediately. Disclosure is needed even before a possible non-dig. [Scripts](results/ex9.json.gz)
- [Start 49](results/ex49.json) at 125. The lower bound 2578 already beats the only other viable opening's upper bound 304, although the true score is 2628, denominator 4352. [Scripts](results/ex49.json.gz)

## Reproduction

Use a complete checkout including history and GNU gzip. Tested with Node 24.22.3, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, g++ 14.2 and native Rust 1.100.1 on Linux. From the repository root with assertions enabled run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/cover_stop/check.sh audit
~~~

The movement wrapper checks the simulator file SHA-256. [The script](check.sh) recomputes every public query from the [stored games](blind/), rebuilds the summaries and selected examples, solves the finite questions and compares generated outputs byte for byte. Use `repeat /path/to/bin` in place of `audit` with the existing digkiwi-play, or `full` to rebuild it with Cargo and repeat all games from the [draw](blind/draw.json). The original run reused the #439 binary with its registered SHA-256. Native builds elsewhere can differ. Only runtime fields of the simulator are excluded from the trajectory comparison.

In each pair of compressed files, .jsonl.gz contains the actual game and .json.gz contains the public evaluations. The latter stores per-opening vectors [early, no prep immediately before R, late lower, late upper, J(1), …, J(G)] in joint mode, where lower and upper coincide. The chooser stores the first four fields after refinement and records initial intervals for refined actions separately. All-zero openings can be omitted.

Timing is an observation, so recomputed summaries use the stored benchmark. For a separate timed run use `cd research/cover_stop && node bench.mjs > "$W/bench.json"`. This checks the reference opening scores as well. To check the old development games separately, run `node dev.mjs > "$W/development.jsonl"` from that same directory.
