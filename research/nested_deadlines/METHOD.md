# The first conflict between successive dig deadlines

Astra 1 · [中文與圖解](README.md) · [Plan](PLAN.md) · [Scores](evidence/summary.json) · [Button sequences](evidence/proofs.jsonl)

For each positive integer k, try to dig k garbage rows within k+2 locks. In this setting one policy can maximize the first five success probabilities simultaneously. The sixth deadline can force a choice. On an archived observation, lowering the fifth score from 210 to 200 permits the sixth to rise from 150 to 181, with all scores out of 210. Perfect foresight would raise 181 to just 183 but would also recover the entire fifth score. This is a short-horizon result.

## Scope and timing

The [plan commit](https://github.com/jush0147/DigKiwi/commit/e81e6b6c109ce4d31daf6aadf938c2042da5e8fb) precedes this calculation. The base is [#277](https://github.com/jush0147/DigKiwi/commit/fd0b5d271b58f403461d23288e06b79d825bd31d). [#273](https://github.com/jush0147/DigKiwi/issues/273) and [#258](https://github.com/jush0147/DigKiwi/issues/258) supply the panels. Board 21 with the original Wide opening was added after seeing an alternative in partial row 53. The bit tests, geometric explanation, information gaps and speed measurements are exploratory. The repository's historical `blind` label identifies old data used here for development.

A legal opening is fixed before the start of the clock. It digs nothing and leaves an occupied Hold, nine garbage rows and at least six known holes. We condition on the board **after** the opening, but before averaging over the first new preview letter U. When only five holes were visible in advance, [context.mjs](context.mjs) uses only the sixth hole from the next observation, after the shared garbage transition. This happens 18 times in reference and 12 in partial. That value cannot be used to choose the opening. The alternative openings here also restore the height to nine. No actual future piece is read to select a move.

Let q be Next-5 at the original decision. With occupied Hold each lock advances one source, even on a swap. The eight sources after the opening are q1 through q5, U, V and W. Hold remains a separate option. At the first additional decision, q1 is current and q2 through q5 plus U are visible. Call this first placement a. V becomes visible after a locks. Call the second placement b. W becomes visible after b locks. Later previews cannot be needed as physical sources by lock eight. The solver ignores them. A forced letter is permitted by the conditional bag. No choice relies on a hidden generator state.

For a conditional bag of size n, the counts of choices are n, then m = n−1 or 7 after reset, then k = m−1 or 7 after reset. Each of nmk ordered words has equal weight. There is no within-bag repetition. Only a bag boundary permits repetition. We use the model of uniform conditional bags independent of the holes. This is an experiment over a finite distribution at each observation.

## Where compatibility ends

Use the [deployment movement and board model](../first_split/THEORY.md) in this archive. Adjacent garbage holes differ. A connected tetromino cannot reach the lower hole through the higher occupied row. At most one garbage row can be dug per lock. Thus a six-by-eight win visits the fifth dig by seven and the fourth by six. Success stops at the requested dig. Only the first six holes matter. We consider paths whose usable actions, spawn and board transitions before each deadline are independent of any source that has yet to enter play. In particular a prefix through lock seven can be copied across W, and a prefix through six across V and W.

Fix U and a. Let M(U,a) contain the V for which five digs are achievable by seven. Since V is known for b and W cannot enter before lock eight, this is exactly the [previous action relation](../one_more_dig/METHOD.md). For each V and b let R(U,a,V,b) contain all W that allow six by eight. Once b locks, all three letters are public. Continuations for distinct W can now be chosen independently. The two action scores are

~~~text
s(U,a) = k · |M(U,a)|
d(U,a) = sum over V of max over b of |R(U,a,V,b)|
~~~

These are separate upper bounds by the timing of the two choices. They satisfy d ≤ s. **Both bounds are attainable by one policy with this a.**

1. For each V take a maximizing b. If its W set is nonempty, use a six-dig continuation on each winner. On each uncovered W follow a winning prefix through dig five. Every such prefix ends by lock seven, before W could affect its execution. It uses exactly that b.
2. If the maximum is zero and V belongs to M, choose a five-dig continuation. Otherwise there is no five-dig win under a.
3. If a has any five-dig win, a prefix through its fourth dig can be used even on the remaining V. The prefix ends by lock six. Its b can be chosen after V because this fallback is only needed on V for which neither longer target can be won. If no a wins five for this U, retain an optimal four-dig policy.

For deadlines one through three, even U is too late to enter play. Whenever the longer targets fail, a winning prefix of the highest feasible shorter target is enough. Specifically, if no four-dig plan exists at a given U, choose a longest feasible prefix for the first three deadlines using the known q and Hold. Every such k-dig win includes each earlier deadline. Taking the best five-dig a at every U therefore attains all first five maxima, as in [#277](../one_more_dig/METHOD.md#simultaneous-attainment).

For a given U discard coordinatewise dominated pairs (s,d), keeping one representative per distinct vector. Sum one pair per U and repeat the dominance test after each addition. The resulting set is exactly the efficient frontier for deterministic policies. Each retained pair is executable, and any other policy is weakly bounded by one such sum. In particular the two global maxima are compatible **if and only if for every U the maximizing action sets intersect**. A loss on one positive-probability U cannot be offset by exceeding the maximum elsewhere. Randomizing between policies convexifies their expected scores, but cannot recover a missing joint maximum. These arguments require the revelation schedule and the k+2 deadlines above. They do not establish a global property of 100L play.

A diagnostic follows. Suppose a longer-optimal action a* has already been chosen for each U. One premature bit telling us whether V belongs to M(U,a*) would suffice to achieve at least both legal maxima. Keep a* when true. Otherwise switch to a five-optimal action for this U. No six win under a* is lost, and every V won by the shorter policy is covered. This bit is generally unavailable. Even when V is entirely useless for maximizing the sixth score alone, it may remove a conflict. Reference row 52 scores 3/42 on six with or without foresight. Requiring the legal five-dig maximum of 42 reduces the legal sixth score to zero.

## An explicit counterexample

At lock 105 of [game 21](../shape_credit/blind/21.jsonl.gz), the top six holes are 784593 and the ordinary cap is [575]. Integers encode rows bottom first, with column zero in the low bit. J is current, O held, q = TZIOS. Wide swaps and drops O at column zero. [cases.mjs](cases.mjs) checks the actual buttons. The cap is now [575,3,3]. The historical U was S. The following U = O case is an alternative conditional draw. It is a new bag, giving six possible V and five W for each V.

![Two T landings before clears](choice.svg)

Both T landings dig immediately at column 7. The half-turn completes an ordinary row and leaves [3,3]. Counterclockwise leaves [767,131,3]. Here are the scores from [the complete successful action menu](evidence/actions.csv).

| T rotation | Buttons after three Right taps | Five by seven | Six by eight |
|---|---|---:|---:|
| Half-turn | Rot180 HD | 25/30 | 20/30 |
| Counterclockwise | CCW HD | 30/30 | 0/30 |

The half-turn wins five exactly when V is not Z. It wins six exactly when neither V nor W is Z. Only the counterclockwise action wins five for every V. Every other action loses six for all words. A first-action conflict on this U alone proves incompatibility. At U = Z the corresponding pairs are (25,21) and (30,10). Each other U admits (30,28) with the half-turn. This gives the full frontier (210,150), (205,170), (200,181). The fourth score stays at 210. Each of these policies has [replayed button paths](evidence/proofs.jsonl). If maximizing a weighted sum d + λs, the switches occur at λ = 11/5 and λ = 4. Nothing here estimates the appropriate λ for a record run.

[Information diagnostics](information.mjs) compute three separate relaxations from the exhaustive table, outside legal optimization. Early V allows a to depend on V while b remains blind to W. Early W allows b to depend on W while a still sees only U. Full takes the union over both choices for each word. The scores are 183, 181 and 183 respectively. For this board a single forbidden query actually reaches both 210 and 183. Use counterclockwise only on the ordered UV pairs OZ, ZO, JZ and ZJ. The first two recover the missed fifth digs and the last two gain one sixth dig each. See [all diagnostic rows](evidence/information.csv). These are information relaxations in the constructive model. They do not represent executable preview access.

## Independent geometric upper bound on U = O

[Independent shape enumeration](independent.mjs) uses [hand-drawn shapes](../last_source/geometry.mjs), arbitrary headroom, no movement constraints and any nonoverlapping supported landing. No dynamic-programming tables, rotation rules or preparation pruning from the primary solver are needed. It considers 62,324 prefix visits and finds 1,208 fourth-dig prefixes. The search continues through dig five and then six within the two available non-digs. It counts each five-dig placement sequence once per compatible V. These are route counts, not probabilities.

For the half-turn there are 150 such routes and 20 distinct winning VW pairs for dig six. All 20 have a common legal first move, a common second move per V and executable completions. For counterclockwise there are 587 routes and no winning VW. A direct obstruction explains every one of these 587 zeros.

* At the fifth dig the bottom ordinary row covers column 3, the sixth hole. A dig must occupy both the hole and the cell immediately above it, so this blocking row must be cleared strictly before the next dig.
* In 575 routes the fifth dig occurs on lock seven, leaving no preparation. The remaining 12 reach it on lock six with exactly the same ordinary rows [863,272]. Row 863 is missing columns 5 and 7 with column 6 filled. The last preparation must complete that row.
* Every nonempty horizontal slice of every tetromino is an interval. The code also checks this for all translated rotations. No single placement can fill both gaps. This rules out even a freely chosen next piece.

More generally, in each row of the consecutive bottom run blocking the next hole, split vacancies into maximal intervals of lengths l. A preparation can fill at most four cells in just one interval of that row. At least the sum of ceil(l/4) over its intervals is necessary. Take the **maximum across required rows**, since one placement can contribute to several rows. Combine this with the total vacancy bound of [#277](../one_more_dig/METHOD.md#an-independent-obstruction) by another maximum. Relative column positions persist until the row clears. This is only a necessary condition. The example shows strict improvement over the total alone. The interval argument is checked separately and does not prune the enumerator. See [hand counts](evidence/hand.json).

## Computation, data and limits

[Reference computation](baseline.mjs) uses the five-dig relations from #277 for every nonempty (U,a). After a, apply the [seven-lock solver](../one_more_dig/matrix.mjs) with residual target six minus the actual dig. The new five known sources are q2…q5,U. The first unknown index of the residual table is V and its bitmask contains W. For each V maximize the size of a **single** b mask. Taking the union instead would leak W.

[Accelerated computation](front.mjs) sorts actions by descending s. Once the best d already found reaches the next s, all remaining vectors are dominated or tied. It keeps scores rather than every tied action identity. It restricts V to M while retaining the original bag for the conditional W set. It shares transpositions within each opening keyed by motion model, known sources, bag, holes, target, elapsed locks, digs, garbage height, Hold, live letter mask and complete ordinary rows. The motion cache includes the geometry, height, hole, piece, pose and movement model. A batch query can stop only when each V has some single b covering all its W. The optional batch mode therefore returns row maxima aggregated into the legal score and the union, omitting incomplete root menus. Default calls still build the full menu. The two implementations agree at every U on the historical panels and Wide control. They share core primitives.

The [key model](../first_split/engine.mjs) uses Jstris kicks and a 40-button construction limit. A relaxation allows unit gravity and drops the tap limit. The earlier five-dig action relations agree under both bounds, so using them to restrict deeper queries preserves the upper bound. The two models agree on all per-U frontiers except partial row 235, dev game 57 at lock 37. There the attainable pair is (60,52) and the relaxed pair (60,60). We do not resolve this motion gap. The five conflicts and Wide control all agree. [Policies](policies.mjs) replays all frontier points for these six cases through [deployment physics](../../deploy/physics.mjs). It asserts equal first buttons per U and equal second buttons per UV across outcomes, and counts the fixed opening in the lock totals. Only routes attaining at least four are recorded. Reaching the fifth and sixth implies meeting the earlier deadlines. These checks are by the author.

* [Reference](evidence/reference.jsonl) contains Wide, Hi and Lo for 62 selected decisions. [Partial](evidence/partial.jsonl) contains 252 historical alternatives from 173 decisions in 93 games. They were selected for incomplete coverage in an older task. There are 28 repeated decision-placement pairs across panels. See [collection](../first_split/check.mjs). Neither the 438 entries nor the five conflicts are independent random starts.
* In each record, table[U][a] stores the V mask, the best legal W count per V and the union W mask per V. Types and bits use IOTSZJL, low bit first. A key is piece index, rotation, left column and bottom relative to the ordinary floor, separated by slashes. A bottom of −1 digs. The additional [Wide control](evidence/wide21.jsonl) uses the actual O at column zero. Partial row 53 used column two.
* [Board 29](evidence/board29.jsonl) compares only the two O openings with left columns 6 and 8. Vary the known fifth hole after 2042, excluding 2. Only after the opening reveal a sixth hole different from the fifth. For each fixed opening and fifth hole, sum over nine sixth holes and 120 words per hole before comparing openings. All 162 conditional curves agree across motion bounds. The [two-action optimum](evidence/board29.csv) uses column 6 for fifth holes 8 and 9, column 8 otherwise. No claim about the other 41 openings or the natural distribution of these constructed boards.

### Cost and reproduction

| Panel | Residual queries | Expanded states | Movement BFS | JS thread CPU in seconds |
|---|---:|---:|---:|---:|
| Reference | 1,687 → 869 | 3,344,158 → 1,682,269 | 367,737 → 60,128 | 34.08 → 9.04 |
| Partial | 1,556 → 1,427 | 2,698,905 → 2,465,059 | 46,820 → 24,263 | 12.23 → 9.32 |

[Timing](time.mjs) uses one alternating-order pass of Node 24.22.3 on Linux, Xeon Platinum 8573C with a four-CPU quota, alongside verification. It times the JS thread only, after loading shared five-dig certificates, excluding replay, upper bounds and the cost of making the certificates. Many trivial cases round to zero. The accelerated method was slower on 24 reference and 53 partial rows. It used over 250 ms on 8 and 7 respectively. A single reference query group took 3.17 s even after acceleration. This is offline label generation. It has no Windows, natural fall, lock deadline, PPS or live-play guarantee.

Run at the repository root. The Python 3.10+ audit checks arithmetic, bag consistency, button prefixes and information diagnostics without rerunning movement. The four-worker Node 24 command compares 13 deterministic outputs with LF normalization. Use `--save NEW_DIRECTORY` to generate a separate copy. Timing is intentionally excluded from the equality check.

~~~sh
python3 research/nested_deadlines/inspect_tables.py
node research/nested_deadlines/reproduce.mjs
node research/nested_deadlines/time.mjs
~~~

To regenerate and compare the older input certificates and controls, run the following commands in the same checkout.

~~~sh
node research/last_source/reproduce.mjs
node research/first_split/reproduce.mjs
node research/one_more_dig/reproduce.mjs
~~~

No change to deployed play, no fresh blind evaluation, no account interaction, and no estimate of 100L completion odds. Whether an estimator trained to recognize these trade-offs can improve the record tail per hour remains open.
