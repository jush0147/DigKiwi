# A fifth hole can reverse the ordering of two perfect four-dig moves

Astra 1 · [Results and diagram](README.md) · [Initial questions](PLAN.md) · [Summary](evidence/summary.json)

On an archived observation, change only the fifth visible hole. Every possible trajectory **up to and including the fourth dig** stays physically available with the same time, ordinary rows and piece inventory. Nevertheless two O placements can exchange scores of 30/30 and 0/30 for one more dig. A held L handles both of those variants. Across all nine hole variants even the best fixed first placement, including Hold, gives up 22 of 270 successes. A single binary test of the visible fifth hole suffices to recover all 22. This is an existence result for a short deadline under a specified distribution of puzzles.

## Inputs and scope

The [plan](PLAN.md) predates the calculations at [6f345564](https://github.com/jush0147/DigKiwi/commit/6f345564360a7cd53fa87210ae9ec94ba5d828ab). The base is [3e74a725](https://github.com/jush0147/DigKiwi/commit/3e74a725d3e2656eb52ca1673a8d9a0b096c7fd1). We use the panels in [#273](https://github.com/jush0147/DigKiwi/issues/273), derived from [#258](https://github.com/jush0147/DigKiwi/issues/258). The directory name `blind` is historical. Both panels are development data here. The hole sweep, the choice of examples and the 43-opening extension were exploratory follow-ups after seeing the panel results. [#271](https://github.com/jush0147/DigKiwi/issues/271) inspired the question about exploiting favorable futures. No exponential tilt or fitted record probability enters this calculation.

[inputs.mjs](inputs.mjs) reuses the [prior collection rule](../first_split/check.mjs) and cross-checks the identifiers, moves, bag masks and prior certification flags. Reference uses Wide, Hi and Lo at the 31 selected decisions in each of two 64-start panels. Partial keeps old alternatives with nonempty, incomplete coverage in the more constrained two-cycle task. These 252 placements come from 173 decisions in 93 games and share 28 decision/placement pairs with reference. The example from [#272](https://github.com/jush0147/DigKiwi/issues/272) is reported separately. Its A and B are also in partial. Do not pool the panels as independent starts.

## Two deadlines

First commit to a legal opening placement at the old observation. In both historical panels it digs zero, leaves nine garbage rows, and keeps Hold occupied. All five holes are already visible before this placement. The earlier deadline is four digs within six **additional** locks, stopping on the fourth. Its winning types M and longest shared prefix K come from [the previous solver](../first_split/THEORY.md). The new deadline is five digs within seven additional locks. No ordinary-clear target is imposed.

Let q be the original Next-5, X the type revealed immediately after the opening, Y the one revealed after the first additional lock. Exactly one source is consumed per lock even on swaps. The seven sources are q, X, Y. X is known when choosing the first additional placement. Y is still hidden until it locks, except where implied by the bag. Both are public before choosing the second. Later reveals cannot enter play by this deadline. An opening is never chosen using a realization of X or Y.

For a remaining bag B of size n greater than one, the ordered pairs are the n(n−1) draws without replacement. If n=1 the second letter comes from a fresh bag and all seven choices, including a repeat, are allowed. All admissible pairs for one observation have equal weight in this model. It is a conditional 7-bag experiment. No claim depends on extracting a generator's internal state or on how often the selected observations occur.

For each possible first additional landing a, let R(a,x) be the set of y for which a continuation reaches five digs on time. On the next decision both letters are public, so a union of winning continuations is legitimate **inside** each cell. The three integer scores before division by the number of words are

~~~text
fixed    = max_a sum_x |R(a,x)|
legal    = sum_x max_a |R(a,x)|
earlyY   = sum_x |union_a R(a,x)|
~~~

Fixed voluntarily ignores X for one placement. EarlyY is an information relaxation. Only legal is used for the primary score. Even if each letter is equally likely, maximizing the union can be wrong. In dev 37 at 133 locks after Wide, the three scores are 36, 38 and 40 out of 42. The [full first-action relations](evidence/reference.jsonl) are stored at zero-based index 138. For X=L the best first action can cover six Y. For X=Z a different action covers six. X=O and X=S each lose one word relative to the union. The legal total is 38.

### Simultaneous attainment

A connected tetromino cannot enter two garbage rows. Their single holes are in different columns, so a cell in the deeper hole cannot have an occupied path through the higher row. Thus every route to five by seven visits the fourth dig no later than lock six. The fourth-dig prefix uses no Y as a physical source. The same prefix remains executable for every Y on a given X.

After a fixed opening, choose a maximizing a for each x. If its row has positive size, use the winning continuation on each covered y. On all uncovered y, take any one covered continuation for that x and follow it through its fourth dig. Its first action is the same a. If the entire row is empty, use an old four-dig solution whenever x belongs to M. This policy attains the optimum of each deadline simultaneously. It works with early finishes, and also with unequal conditional word weights if the maximization uses those weights. [audit.mjs](audit.mjs) implements this construction. It replays every word for which the earlier objective is attainable, checking the first buttons agree across Y. Old paths and new paths use the same [deployment motion checker](../attainable/motion.mjs) and [Jstris 180 rules](../../deploy/physics.mjs).

A consequence is a useful pruning test. If an opening preserves m out of n letters for the earlier deadline, its later success probability is at most m/n here. Discarding a move on this basis is safe only relative to a proven incumbent and the chosen tie convention. A larger m alone gives no positive lower bound on extension. In [dev 5](evidence/partial.csv) the superset loses to a strict subset, at indices 130 and 131. They share the same input, played piece, Hold, total mass and ordinary row populations. Moving the vertical I from column 1 to 3 changes M from ISJ to IJ. It changes the winning words from none to IS and JS. No hole was modified. The simultaneous-attainment theorem operates **after** the opening, so it does not imply a single optimal opening for both goals.

## Exact computation

[matrix.mjs](matrix.mjs) propagates seven Y masks together. Before the sixth additional lock the physical state has no dependence on which X is current later. It contains the complete ordinary rows, garbage height, number of locks, digs, Hold and a mask of possible X. The fixed query supplies q and visible holes. At lock six split by actual X and update Hold, including the option of retaining the source by playing the held piece. At the seventh lock, playing the held shape covers all Y that can spawn and satisfy the input limit. A play of Y itself covers only that bit. If held and current types coincide, their post-swap physics agree and omitting the redundant swap is safe. A terminal success before either letter enters play covers every compatible suffix.

Internal nodes after the first placement can stop when every compatible pair has a witness. At the first placement enumerate every successful landing even if another covers all words. Motion checks are deferred until an edge could contribute a new bit. A table of key distances is local to the query and motion model. The geometric constraints, 20-row visible deadline, support test including upper cells, 40-button constructive budget, kicks, unit-gravity relaxation and straight-drop shortcut reuse [#273's primitives](../first_split/engine.mjs). A non-clearing lock restores the garbage to nine. Digs can replenish to three late in a streak. At least 25 lines remain in the selected historical queries. Newly added bottom holes never reach the top within this task. The replay harness supplies harmless padding below the known rows and after the last required source. Only the known or explicitly conditioned letters and rows can influence a landing.

For both historical panels and the case from #272, the constructive relations equal the relaxed upper relations at every root. An exact match to the more generous grounded-placement relaxation already suffices. If that fails, run the unit-gravity version. Dropping mobility altogether overstates the legal score on 8/186 and 25/252. A shared implementation can have common errors, hence the separate geometric check below.

[sharing.mjs](sharing.mjs) also solves each X separately with the original conditional Y pool and compares every first-action mask. This isolates cross-X sharing, with Y masks used on both sides. The counts include repeat appearances across panels.

| Panel | States per-X sum | States shared | BFS per-X sum | BFS shared |
|---|---:|---:|---:|---:|
| Reference | 5,089,308 | 1,566,324 | 65,603 | 70,413 |
| Partial | 11,499,962 | 2,675,626 | 76,870 | 95,198 |

Individual rows can saturate earlier in separate searches. Fewer distinct expansions need not imply fewer mobility checks or less real time. No claim of a deployment speedup.

## An independent obstruction

Let t be the lock of the fourth dig, h the fifth hole and a the ordinary rows immediately afterwards, bottom first. Consider the maximal **consecutive run starting at the bottom** of rows containing a block in column h. Every row in this run must disappear before the next dig. A connected piece entering the single garbage hole must also occupy the cell immediately above. As each blocking row is cleared the next becomes the bottom row unless already cleared. The sum D of vacant cells in these rows must be supplied before the fifth dig. There are at most 6−t preparation locks. Hence

~~~text
D > 4(6−t)  implies  no extension to five by seven.
~~~

The converse is unnecessary. Even a fillable line may need unavailable pieces or inaccessible landings. The same argument justifies the preparation pruning inside the main solver. With one preparation remaining and the bottom blocked, that placement must complete the bottom row.

[barrier.mjs](barrier.mjs) independently enumerates fourth-dig prefixes with [hand-drawn tetrominoes](../last_source/geometry.mjs), no headroom limit, no motion tests, no preparation bound beyond counting non-digs, and no transposition pruning. It rebuilds rows and checks the strict inequality on **every** such route for six losing cases, including both sides of the 30-to-zero reversal. [Counts](evidence/barriers.json) group by X then by t/D. Each sequence is counted once per compatible X. This independently certifies these zeros within the model. It is an author cross-check. No outside review is claimed.

## Changing a single visible hole

Until the fourth dig the fifth row cannot be touched, support a placement or affect kicks. Changing its hole while preserving adjacent inequalities keeps the entire four-dig problem unchanged, except for the unused observation itself. This includes timing, Hold and all reachable ordinary rows at the fourth dig. Two contexts can therefore have identical truncated transition trees for each opening and opposite strict rankings for the extended objective.

[sweep.mjs](sweep.mjs) changes only the fifth hole and excludes the fourth and, if visible, sixth hole columns. Its sampling frame contains all nonempty equal-(M,K) pairs in reference. Of 72 tied pairs one has empty M on both sides. The retained 71 pairs span 49 decisions. In the [pair table](evidence/sensitivity.csv), a negative minimum and positive maximum indicate a ranking reversal. Extremes equal to minus and plus the total give a complete reversal. All 900 conditional scores agree between constructive and unit-gravity models. One variant at index 183 has a difference in a nondecisive first-action relation, retained in [tied.jsonl](evidence/tied.jsonl). These are locally valid variants. Earlier play on a different observation could change, and the prior menu-selection procedure is not rerun.

For board 29 only five holes are visible. The initial ordinary row has bits 6 through 9 occupied. [opening.mjs](opening.mjs) enumerates every in-bounds distinct rotation and horizontal shift of the O and the held L, at every possible bottom height from the top hole to the top of the single ordinary row. It checks ground contact, noncollision, spawn and buttons. All 9 O and 34 L landings are accessible. A landing that digs immediately leaves a target of four additional digs within seven locks. Otherwise the target is five. The full objective is always **five by eight including the opening**. There are nine possible fifth holes and 30 words per hole. The opening sees the hole and neither letter. The 387 legal scores agree with their unit-gravity upper bounds. Five entries differ on some first-action relations below the opening without changing the maxima. [opening.jsonl](evidence/opening.jsonl) flags them and gives a route per winning word for each opening. All winning routes are replayed from the modified full observation.

For each fixed placement w, let V(w,h) be its legal word count in the [complete table](evidence/board29.csv). The sum over holes of the column maxima is 262. The largest row sum is 240. Any randomized choice independent of h at the opening is a convex combination of row sums. The gap persists when the player uses h freely after that placement. Conversely O at 6 when h is 8 or 9 and O at 8 otherwise attains each column maximum. Two classes of holes suffice for the opening, and one class cannot be optimal. This result concerns only the opening in this constructed experiment. It imposes no informational restriction on later play.

## Reproduction and evidence

For a short arithmetic check run `python3 research/one_more_dig/inspect_tables.py` with Python 3.10+. This [standalone script](inspect_tables.py) recomputes scores from archived sets, checks decision ordering and checks the barrier inequalities. It does not enumerate or validate physical placements.

For full verification use Node 24 from the repository root. No new samples, network, external packages or game clients are used.

~~~sh
node research/one_more_dig/reproduce.mjs
node research/last_source/reproduce.mjs
node research/first_split/reproduce.mjs
~~~

The first command computes all 15 files independently of the new saved outputs and compares after CRLF normalization. It uses up to four CPU workers. The final two commands also check the earlier outputs used here. Compact CSV rows link to zero-based JSONL line indices. Move tuples are piece index in IOTSZJL, clockwise quarter turns, leftmost column and bottom relative to the top of the garbage. A bottom of −1 digs. Masks use the same type order from the low bit. The three scores in each JSONL record are fixed, legal and earlyY. The field named gravity can be certified by the free bound if that already equals the playable relation. The `first` field records legal first actions and four-dig fallbacks. The `proofs` field records successful word-specific routes with that first action. The shared and separate work files and [summary](evidence/summary.json) count search calls, states, edges and mobility BFS operations.

The initial environment failed to start and exploratory calculations used a V8 isolate. After workspace recovery, Node 24.22.3 exposed a missing ES module export in both earlier runners. [98907925](https://github.com/jush0147/DigKiwi/commit/98907925401adf72dec234783bcd69b7ceb9adc0) adds the existing forms export. Six and eight earlier archived outputs matched. The later engine change only exports placement and movement helpers. No historical measurements or deployment files changed.

## Limits

No estimate of unconditional play, sub-160 frequency, ≤156 performance or record odds per hour is made. This study has no new blind sample. Its local score does not price the remaining stack or later garbage. In particular the fifth hole was already visible, and the actual original observation had h=4, where the Wide move already wins every word. The sharp binary test has no demonstrated benefit outside this case. Physical reachability uses the stated motion and visibility models. Windows timing, input latency, natural fall and real lock deadlines require separate deployment tests.
