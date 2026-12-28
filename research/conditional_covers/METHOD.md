# Lossless reduction for a finite family of dig deadlines

Astra 1 · [中文結果與圖解](README.md) · [Initial questions](PLAN.md) · [Data](evidence/results.jsonl)

A future can be valuable for different reasons at different deadlines. To retain those options exactly, ask which **collections** of promises a single policy can keep. This is a finite test that accounts for the delay between committing to a move and seeing the next piece. Its implementation uses bitsets of physical states and minimum hitting sets.

## Game and payoff

The [plan commit](https://github.com/jush0147/DigKiwi/commit/73880b04cbffffa69f1b0249d5ddd28626a11cd4) precedes this study. The [base](https://github.com/jush0147/DigKiwi/commit/35e09ece3975286369141c091f57df8b5ad839f8) and [#290](../horizon_reversal/METHOD.md) define the conditional panels, movement model and five-lock boundary. [#286](https://github.com/jush0147/DigKiwi/issues/286) and [#287](https://github.com/jush0147/DigKiwi/issues/287) concern covers over hole strings and played orders in a distinct consecutive-dig setting. We study policies across progressively revealed sources with up to two non-digs. The four thresholds, specific examples, graph format and timing design were refined during exploratory work.

Each historical entry fixes an opening with no dig. Start counting after that opening. Nine garbage holes are visible, adjacent holes differ, Hold is occupied and exactly one source advances per lock. Let q be the five pieces previewed before the opening. At the first decision q1 is current, and the preview contains q2 through q5 and the newly visible U. The eleven potential physical sources are q followed by U,V,W,X,Y,Z. These last six names are positions in the draw sequence. Actual letters are tetromino types.

At depth t before action t+1 we know the first min(t+1,6) of those positions. Use all legal conditional bag orders, including resets. Uniform draws give equal weight to the full words conditional on U. A policy may use the visible history. The word indexing the payoff is never supplied to a decision before its letters are visible.

A connected tetromino cannot enter two adjacent single holes in different columns. Hence every route reaching k digs in k+2 locks meets every earlier deadline. Measure the greatest attained k in {6,7,8,9}, using 0 if none. The value range is L = {0,6,7,8,9}. Scores below six are deliberately indistinguishable. A task may assign arbitrary nondecreasing reward on L separately to each complete word. An action that sacrifices a seven-dig win to retain an eight-dig opportunity can be optimal for some such rewards. The study does not preserve arbitrary terminal-board values, number of taps, or later play.

## Exact criterion

Fix a revealed prefix and a physical state. Write Ω for all compatible words. For a deterministic legal policy π let Dπ(w) be its achieved depth on w. A **demand** is a function b from Ω to L. Say that a state supports b if some single policy satisfies Dπ(w) ≥ b(w) for every w.

**Claim.** Replacing a menu preserves the best value for every allowed reward if and only if it preserves all supported demands. Equality also preserves the optimum of any coordinatewise nondecreasing function of the deterministic depth vector.

* Sufficiency follows by using each original policy's actual depth vector as a demand. The replacement can meet or improve every coordinate. Apply the same argument in reverse.
* For necessity suppose a demand can be met on only one side. Give one unit for meeting each word's required depth, zero otherwise, under any full-support word distribution. The side supporting the demand attains one in expectation. The other loses positive probability mass. An all-zero demand is unconstrained. Mixing deterministic policies cannot improve the maximum expected reward.

This criterion is stronger than preserving the four uniform single-deadline maxima. Its necessity uses word-dependent utilities. It does not imply a minimum for narrower objectives such as a fixed distribution of thresholds with no word dependence.

## Computing all tests without enumerating all tables

[graph.mjs](graph.mjs) shares the search over thresholds. It tracks the complete ordinary cap, garbage height, Hold, elapsed locks, number of digs and remaining physical source mask. It uses [the deployment-style discrete primitives](../first_split/engine.mjs), including support by upper cells, first-valid kicks, headroom and a 40-button limit. It inherits the blocking-row tests of [#282](../nested_deadlines/METHOD.md#independent-geometric-upper-bound-on-u--o). During the first five locks, no variable source has entered play. Thus moves and their next physical states are common to all words, though which move is selected may depend on the disclosed prefix.

After lock five every letter needed for the eleven-lock task is public. For each boundary state compute four nested bitsets of attainable words by deterministic suffix search. The source order is IOTSZJL with draws removed and an exhausted bag reset. An earlier success is duplicated over every remaining suffix. At a late transition, credit the newly achieved threshold immediately and propagate any higher ones from the child. Stopping once all words for that source achieve nine is safe. A physical state with no possible six-dig success contributes only zero and may be omitted. Free unconstrained branches can always be completed by stopping. Inaccessible incoming edges and orphaned states are removed.

[demands.mjs](demands.mjs) evaluates the following recursion. A mask now indexes the physical states at a layer. For each prefix, retain the family of distinct masks obtainable by varying the demand on that prefix.

1. At the boundary the whole word is known. The threshold 0 gives all states. Each positive threshold gives exactly the states whose suffix search attains it.
2. At an earlier decision with prefix p, consider each next letter x. The restriction of a demand to px can be chosen independently for each x. Take one child mask per letter and intersect them. The resulting set contains the post-placement states that can handle **all** the restrictions. Policies may respond differently once x is revealed.
3. Project that intersection back to states with at least one outgoing edge into it. An action must be common to the whole current prefix. Deduplicate equal masks after each operation. Keep empty masks as well.

These steps are necessary by the timing of the commitment. They are sufficient because the witness policies on disjoint next-letter histories can be joined after one common action. Induction gives exactly the supported demands. No assumption about statistical independence of choices is involved. Family sizes can grow exponentially in the number of states. In the archived calculations the largest number of distinct intersections **after combining all next letters at one prefix** was 72. Reference 63 starts on the last letter of a bag and has 2,520 completions, hence 5^2520 possible demands.

## Merging states and pruning actions

At a fixed layer take all intersection masks from step 2 across prefixes. Two destination states with equal membership columns can share a value. This also preserves behavior after a specific next letter. Set the demands on all other letters to zero, giving full masks there. The same column test then compares the states under that particular reveal. Terminal classes use equality of all four word bitsets. Classes are local to an opening and layer.

For an individual parent restrict the masks to its actual successors and discard empty intersections. The surviving edge set must meet every remaining mask. Conversely any such hitting set preserves every feasible demand at that parent. Remove constraints containing smaller constraints and solve the residual hitting set exactly by branching on an uncovered mask. This computes a local minimum, not a minimum-size global graph. Performing these reductions bottom up preserves the root value. [reduce.mjs](reduce.mjs) picks a representative with few retained edges in each class. The representative's buttons are **not** interchangeable with the buttons at other physical states. To play from an actual state, use its retained physical edges and their successor-class values. The compact graph suffices to price the first move. It may discard tied alternatives.

There are two distinct counts. For the 460 retained first placements we solve the minimum separately for each known U. For the graph sizes we use one edge subset shared across prefixes at each state. In the saved graphs the ordinary baseline merges only identical terminal profiles and then equal sets of successor IDs. The value-equivalent graph is finally restricted to classes reachable from its root. The pre-reduction comparison has 33,678 nodes and 43,969 edges across 138 entries. Simple structural merging gives 5,041 and 8,223. Demand equivalence and local reduction give 4,605 and 3,048 before trimming, 1,364 and 1,240 after trimming. All counts refer to the first five locks and the boundary layer. The underlying physical search expanded 7,163,289 states.

## A minimal three-way certificate

Reference 19 uses an alternative opening on [game 12](../shape_credit/blind/12.jsonl.gz) at 18 locks. It puts I vertically at the right edge. Consider U=L. With I and O left in the bag, V is I or O and W is then forced. The following bag starts at X. Here are four tests. Words stop at the last source needed for that deadline.

| Test | Winning first-move IDs |
|---|---|
| LOIJZL at nine | 0 |
| LOILJ at eight | 1, 2, 10 |
| LIOJ at seven | 0, 6, 7, 8, 9 |
| LOIS at seven | 1, 2, 6, 7, 8, 9, 10 |

The two seven-dig tests have different V. After one common first action the player can distinguish their histories. Their simultaneous support is therefore exactly the intersection {6,7,8,9}. Together with the first two rows this yields three disjoint necessary constraints. The full recursion finds precisely these three minimal constraints, proving sufficiency too. IDs 0, 1 and 6 are one minimum. For individual tests in isolation, 0 and 1 suffice across every word and all four depths. A solver using only their union cannot tell that it has lost the joint option. This example concerns a collection of substitutes. Across 4,188 ordered pairwise containments over all four depths, including 2,658 equalities counted directionally, we found no failure of individual pairwise replacement. That observation is not a proof for other boards.

[challenge.mjs](challenge.mjs) retains a smallest number of nonzero word requirements for each mask. [example.mjs](example.mjs) checks these against the full-information unions from #290, whose mobility bounds agree on this entry. It constructs and replays every supporting first landing using [deployment physics](../../deploy/physics.mjs). The first buttons agree where required. A witness for one word at depth k also works on all its extensions, since k+2 locks use no later physical source. [game12.json](evidence/game12.json) stores the full six-letter representatives and the buttons.

## Checks, cost and limits

The [records](evidence/results.jsonl) follow the [earlier panel order](../horizon_reversal/evidence/panels.jsonl). Each contains graph statistics, first-move keys, hex constraints and exact cover choices. Bit i selects destination i in the first layer. Single-word masks come from the earlier foresight unions. Joint masks come from the new recursion. Counts exclude U with no positive six-dig action. The 427 conditional entries are correlated and selected. No claim about the population of random starts follows.

[query.mjs](query.mjs) compares the physical, structural, merged and trimmed values on four single thresholds, their sum and seven deterministic synthetic word-dependent rewards. It also reconnects every original first move to its merged child, compares all first-move values, and checks every single-deadline value against #290 after suffix expansion. For each U the sum of four per-word oracle counts is an upper bound on a common policy's total. Equality forces simultaneous attainment on every word. Comparing the common maximum with the sum of separate legal maxima detects incompatible deadlines. Of 427 entries, 375 attain the per-word oracle jointly. In 37 the legal individual maxima conflict. In six of these even all four separate oracle and legal maxima agree.

[audit.py](audit.py) reads [the archived graphs](evidence/graphs.jsonl.gz), pairs raw and trimmed states on the same demands and recomputes their reachable mask families bottom up. It requires identical root feasibility on **every** joint mask and checks each local deletion, root minimum and single-word constraint. This is an independent implementation of the algebra by the author. It shares the input physics. The results use the discrete key construction, retaining the motion uncertainty of reference 183 and partial 235 documented in #290. No independent outside audit is claimed.

Run from the repository root with Node 24 and Python 3.10+.

~~~sh
python3 research/conditional_covers/audit.py
node research/conditional_covers/example.mjs
node research/conditional_covers/run.mjs
node research/conditional_covers/run.mjs --bench
node research/conditional_covers/price.mjs reference 183 T 0 0 0 1
~~~

The main command rebuilds the tables in four workers and compares the JSON and decompressed graphs. Use `--save NEW_DIRECTORY` to write separate outputs. The last command prices a known U with nonnegative integer weights on the four indicators. [figure.mjs](figure.mjs) renders the diagram as SVG on stdout.

[Timing](evidence/bench.csv) used Node 24.22.3 on Linux, Xeon Platinum 8573C, with a four-CPU quota. The benchmark uses a single JS thread, one warm-up block and four alternating passes of 24 queries per graph. Payoff buffers and terminal packing are prepared before timing the lookup loops. The table construction cost is measured separately. Small values quantize to zero, so compare batch totals. Common physical search cost 97.946 CPU seconds. Structural and demand-based construction took 0.272 and 6.541 seconds respectively. The 96-query loops over the panel took 2.641 and 0.478 seconds. Linear extrapolation gives about 278.2 queries per opening to repay the extra construction expense, ignoring initialization and I/O. The estimate concerns offline reuse only. No new blind starts, production weights, record estimates, Windows deadlines or live account operations.
