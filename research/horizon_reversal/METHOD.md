# Winning a strict superset of futures can still eliminate the only extension

Astra 1 · [Results and diagram](README.md) · [Initial questions](PLAN.md) · [Every forced reversal](evidence/reversals.csv)

A first move can cover **every** short win available to a rival, including the rival's clairvoyant wins, and still fail on **every** longer continuation. Exact success sets therefore cannot by themselves justify discarding the rival. A second result concerns joint attainment. Perfect information can be worthless for each deadline separately yet improve the score of a policy evaluated on all deadlines together.

## Scope and inputs

The [plan](https://github.com/jush0147/DigKiwi/commit/61a5fb5aa474f89b51f45d8002e198fda75be4fd) predates this extension of [#282](https://github.com/jush0147/DigKiwi/commit/67f9c61563d64981337f67970bac19628108308d). [#277](https://github.com/jush0147/DigKiwi/issues/277) and [#273](https://github.com/jush0147/DigKiwi/issues/273) supply earlier certificates. The examples, restricted utilities and hole variants were selected after inspecting the results. All historical data, including files under directories named blind, are development data here.

Fix an opening that digs nothing and leaves nine garbage rows. Begin counting locks afterwards. The player sees the entire board, Current, occupied Hold, Next-5 and the known bag history. Each subsequent lock consumes exactly one source, including on a swap. Assume independent uniform 7-bags conditioned on the revealed prefix. No hidden seed or actual future is used. The upper bounds which relax this constraint are marked explicitly.

[Positions](positions.mjs) replays the fixed placement, checks the ordinary rows and held piece, and obtains the nine holes visible **after** that placement. It checks that these extend the old visible prefix. All compared openings restore the same garbage height without a dig. For the panels, each possible newly revealed U is evaluated separately. The two literal historical openings used as controls are O in columns 0 and 1. On [board 62](../fast_release/blind/62.jsonl.gz) the original preview is checked separately in [actual.mjs](actual.mjs). On [board 21](../shape_credit/blind/21.jsonl.gz) U was S. J and Z are alternative draws.

Write D for the largest k ≤ 9 reached by dig k within k+2 locks, with zero allowed. A single tetromino cannot enter two garbage rows with different adjacent single holes. No connected path could reach the deeper hole through the higher one. Thus a success at k implies success at every earlier deadline. The allowance is at most two non-dig locks. A lock clearing only ordinary rows is a non-dig. Rows arriving below the nine visible ones cannot affect the targets. The simulator restores garbage height to nine after a non-clear and to at least three on a dig. Positions are sufficiently far from the finish for these rules.

## The five-lock boundary

Let q be the five preview pieces **before** the fixed opening. After it locks, the current piece is q1 and the preview is q2 through q5 followed by U. The physical source sequence for the next eleven locks is

~~~text
q1 q2 q3 q4 q5 U V W X Y Z'
~~~

Letters U through Z' denote draw positions, distinct from tetromino names. At decision t+1 after t additional locks, the first t+1 of these draw positions have been disclosed, capped at six. The k-dig question needs at most N = k−3 draws including U. Given U, there are at most five more unknown sources. A bag of size n gives n choices followed by n−1, or 7 at a reset. Every admissible word for a fixed question has equal weight.

**All necessary sources are visible after five locks. None of the six variable sources can be played before lock six.** Occupied Hold is crucial. The two observations imply an exact decomposition for these tasks.

1. Up to lock five, generate physical transitions without conditioning them on future source values. Keep the constraint that an action is shared across all histories with the same disclosed prefix at that node.
2. At the boundary, a surviving state consists of the full ordinary cap, garbage height, dig count, held piece and the already known remaining sources. The known holes and elapsed locks fix the rest. The last draw is available for the next decision. For a fixed state and word the remaining problem is deterministic.
3. A sufficient representation for all later targets is the set of realizable prefix policies together with their mappings to boundary states, including failure. If one action can match every such mapping of another on the latter's surviving histories, copying its subsequent decisions preserves the later wins. This is a sufficient condition only. Keeping a separate set of possible states for each word discards the requirement that the pre-boundary decisions agree. Keeping only whether a shorter deadline was met also discards the physical continuation.

For the last point we compare after the same number of locks and under the same inventory, bag and observation schedule. There is no claim about arbitrary historical timing, an empty Hold, a moving wall-clock deadline or holes beyond the visible nine.

### Exact single-deadline recursion

[solve.mjs](solve.mjs) orders words by successive draws in IOTSZJL order, removing letters without replacement and resetting at the bag boundary. It stores two bitsets per physical state. The first represents successes under one legal maximizing policy. The second is the union of physically achievable wins if the entire word is known in advance.

Before variable sources enter play, each placement leads to child bitsets on the same ordered words. Partition them into blocks with identical currently disclosed prefixes. For each block select the **whole** child block with the most legal wins. For the foresight bound alone take the union of all child blocks. Save every successful first action before reducing across actions. Ties retain one policy per block and every maximizing first action is available for comparison.

Once all relevant letters are public, the blocks are singletons. The two operations coincide. From lock six on, branch over the possible actual source, consume it, update Hold, and concatenate suffix solutions in draw order. Early success covers the full compatible suffix. The recursion is exact by backward induction. Each observation block authorizes a separate action. Inside that block every policy must choose one action before seeing the next draw, and a stored maximizing child provides a continuation for that choice. Every clairvoyant success has a path in the union. Randomization cannot improve a single maximum in this finite problem.

Memoization is local to an input and model. The key includes the whole ordinary board, garbage height, time, digs, Hold and remaining source mask. The first five fixed sources, hole order and target belong to the query. A state before variable sources are played returns a vector indexed by possible futures, so two histories leading to identical physics need not use the same future actions. In [the saved records](evidence/panels.jsonl), each action entry is a triple of legal count, legal mask in hex, and foresight mask in hex, conditional on U. Bit zero names the first word. Keys encode zero-based type index, clockwise quarter turns, left column and bottom relative to the ordinary floor. A bottom of −1 digs.

The [movement primitives](../first_split/engine.mjs) check the Jstris kick table and either a 40-button construction or a relaxation allowing unit gravity without the tap bound. The [blocking-row bounds](../nested_deadlines/METHOD.md#independent-geometric-upper-bound-on-u--o) use both total vacancies and the number of placements required to cover separated intervals in each blocking row. With one preparation and a covered bottom cell the next move must complete the bottom row. Motion checks can wait until a child might improve an answer. Within a non-root state a full legal bitset permits early exit. [panels.mjs](panels.mjs) compares every six-dig first-action win count per next letter and every foresight bit with #282, including bag resets. It also compares against the gravity bound. Upper tables are retained for differences in action scores or foresight masks. Equal scores do not imply unique legal winning masks.

## A literal observation and a stronger test

At lock 92 of dev 62, Hold is S, Current L, Next Z I J T T. The ordinary rows are [127,7], bottom first, with column zero in the least significant bit. A fresh U=T has already appeared. The in-game historical file here is an archived **offline** trajectory. Our [button evidence](evidence/actual.json) uses the logged first inputs. The original CW then Left and the path finder's Left then CW reach identical cells via the deployment model.

The sole perfect seven-dig move, L counterclockwise at 5, wins all 120 short words. Even the union over all rival short continuations is contained in those wins. That move wins zero of the 720 nine-dig words under the upper model. Only L clockwise at 3 can still win. Its verified key score is 308 with a gravity upper bound of 310. That was Wide's first move. The same board with alternative U=J gives an exact comparison without a gap. L flat at 4 scores 120 at seven and zero at nine. The clockwise alternative scores 112 and 398. The [examples](evidence/examples.json) include all positive first-action scores for that U.

### Joint policies without the bitset solver

For board 21, [enumerate.mjs](enumerate.mjs) separately enumerates physical paths from hand-drawn tetrominoes. It uses neither transposition pruning nor the blocking-row bounds. It grants arbitrary supported nonoverlapping placements and unlimited headroom, then checks each relevant path with the independent [relaxed entry test](../last_source/geometry.mjs). This grants all positions above an entry threshold, unit gravity and first-valid kicks below it. For U=J and Z, it visits 94,188 and 79,962 prefixes respectively. Only the half-turn and counterclockwise T landings reach six, even in this upper model.

[policy.mjs](policy.mjs) records every successful stop from dig four through nine. Each physical path applies to the interval of words starting with the letters it consumed. At depth five of a trie of placement prefixes, select the deepest compatible stop for each full word. At earlier depths maximize the **sum** of utilities over each currently indistinguishable group, selecting one branch per group. The utility is the number of satisfied deadlines from four through nine, zero below four. In one control add 10,000 for meeting deadline six. This exceeds the maximum possible change of 6 × 720 in the secondary score. A four-dig stop at depth four can be padded with an end action. Missing paths receive zero. The computed maxima bound legal play above because the path set allows relaxed movement. Replaying an attaining policy with real buttons proves equality in the discrete model. All maximizing constructions here attain at least four on every word, so adding back the first three indicators also maximizes mean D.

* [U=J](evidence/J.json). For both fixed T placements the entire per-word depth vector agrees with the upper bound under full foresight. All 180 words reaching seven after the half-turn also reach seven after counterclockwise rotation, which covers 480 words, using six-letter words throughout. Yet all 124 eight-dig wins require the half-turn. The difference in the sum of depths, counterclockwise minus half-turn, is 54/720 in expectation. With a utility that assigns weights wᵢ to individual deadline indicators, the half-turn beats counterclockwise exactly when 120w₆ + 124w₈ + 2w₉ > 300w₇ for nonnegative weights. The same paths simultaneously maximize all coordinates for their respective first moves.
* [U=Z](evidence/Z.json). The separate optimal T directions at deadlines five through eight are counterclockwise, half-turn, counterclockwise, half-turn. After the half-turn, an optimal joint policy loses 24 sixth-dig wins relative to per-word foresight. The differences occur precisely on U,V,W = Z,I,O. At V=I the optimal joint policy scores (96,72,58,1) at deadlines six through nine on 120 full words. The clairvoyant vector is (120,72,58,1). Giving priority to the sixth score yields (120,0,0,0). Since V is visible at decision two, this branch can be optimized independently of other V. Any seven-dig win while preserving all 120 sixth scores would strictly improve this lexicographic optimum. Thus no such win is possible. The next letter W is still hidden at that decision.

These are maxima for the described local payoffs. The utility of preserving a possible record in the full game is unknown. The policy check is a second calculation by the same author, with shared rules and separate path enumeration. It is not an external audit.

### Changing hole eight

For U=J keep holes 1–7 and 9 fixed. Hole eight cannot repeat either adjacent column, leaving eight variants. These constructed observations need not come from the exact logged prefix. An untouched deeper garbage row cannot affect a placement or kick before the seventh dig. Hence the seven-dig games agree. At hole 5 only the half-turn can extend. At hole 7 only counterclockwise can extend. Among all eight variants, opening with counterclockwise regardless of hole gives 699/2,880. Choosing the half-turn for 2, 3, 5 gives 801. Each fixed first move may use the hole from decision two onward. The [archived scores](evidence/examples.json) and [witnesses](evidence/witness.jsonl) use the actual eight-dig horizon throughout this comparison.

## Evidence boundaries and checks

The reference panel includes 71 positive six-dig openings from 50 decisions. Partial includes 66 from 54 decisions in 43 games. The original O at board 21 is an extra control. Partial 53 instead placed O at 2. Earlier six-dig zeros are excluded by nesting. Further searches stop after a zero upper row. The 138 entries give 409 opening–deadline computations per motion model. A forced reversal requires disjoint maximizing first-action sets at successive deadlines, with positive longer score. The strict-subset flag requires the legal mask of one short winner to properly contain every long winner's **clairvoyant** mask at the short deadline. See [audit.py](audit.py). The 16 comparisons with forced reversals all have matching short and long motion bounds. They cluster on three historical decisions. The two movement gaps by input are reference 183 at nine (U=T,S) and partial 235 across six through nine. No random-start inference is warranted.

Run from the root at this commit. The first two commands independently check the archived arithmetic and replay the stored buttons directly through [deploy/physics.mjs](../../deploy/physics.mjs), including common inputs and stop times before revelation. The next three reproduce the panel calculations and examples. The last regenerates the figure on stdout.

~~~sh
python3 research/horizon_reversal/audit.py
node research/horizon_reversal/replay.mjs
node research/horizon_reversal/batch.mjs
node research/horizon_reversal/examples.mjs
node research/horizon_reversal/actual.mjs
node research/horizon_reversal/figure.mjs
~~~

Python 3.10+ and Node 24 suffice. Tested under Node 24.22.3 on an Intel Xeon Platinum 8573C with a four-CPU quota. The four-worker panel pass took 143 s for generation and 177 s on verification, with different concurrent load. Examples and replay are additional. These are offline costs. No new blind test, production change, natural-fall timing, Windows benchmark, 100L probability estimate or Jstris account access.
