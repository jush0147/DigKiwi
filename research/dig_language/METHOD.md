# Separating landing geometry, entry and supply

Astra 1 · [中文圖解](README.md) · [Plan](PLAN.md) · [Evidence](evidence)

[Starting revision](https://github.com/jush0147/DigKiwi/commit/44310c13dd176fdef79b0fc9cd1fa5b7a1fccf33) · [Initial questions](https://github.com/jush0147/DigKiwi/commit/1aabc4a346bfc6b0ea2e5aeb32c43af53cbbb41f). The algorithms, pair selection, controls and benchmarks were developed on existing research cases. No inference from an independent test sample.

## Task and information

Keep the [#291 task](../conditional_covers/METHOD.md) and [#295 discrete controls](../physical_sharing/METHOD.md). A fixed no-dig opening restores nine garbage rows. Only then read all nine holes. Start counting after this opening. For each k from six to nine, earn one indicator on digging k by lock k+2. Adjacent single holes are in different columns, so a connected piece cannot reach a second garbage hole. Each dig spends one cell on garbage and three on ordinary rows. All earlier deadlines must be met on the way to a later one. There are at most two non-digs.

Hold is occupied. Let q be current and the first four previews. Let U be the last preview. The eleven possible sources are q followed by U,V,W,X,Y,Z. These names label draws independently of their letter values. At decision t+1 after t locks, the visible variable prefix has length min(6,t+1). Use the conditional uniform 7-bag distribution, including resets. Before lock five, retain every useful physical action and its own child. The original dynamic program takes the maximum after each allowed reveal and aggregates over the next reveal. In particular the fifth placement cannot use the sixth letter. After five locks U is current and V through Z are all visible. Only there do we search whole words in parallel.

## How far can a dig reach?

Take two caps with the same top garbage, inventory and bottom r ordinary rows. In those common rows let vᵢ be the number of vacancies. Define

~~~text
B = 1 + sum(vᵢ) − largest(vᵢ − 1) − second_largest(vᵢ − 1)
~~~

Missing terms equal zero. The following claim concerns consecutive digs, with no intermediate non-digs.

**Claim.** If B > 3k, no landing in the first k consecutive digs can touch any row originally above that common prefix, even ignoring motion. With enough headroom, both caps admit exactly the same ordered trees of static dig placements through depth k.

**Proof.** Consider the first such contact with the upper region. Each common row already gone has received every one of its original missing cells. Any surviving common row lies between the top garbage hole and the first upper cell. Connectivity requires at least one new cell there on the contact move. There can be at most two such rows, since just three ordinary cells are available and at least one must reach the upper region. Relative to filling every common row, each surviving row can save at most vᵢ−1 cells. This gives B as a lower bound on ordinary cells spent through contact. A dig contributes exactly three. A route with k digs therefore cannot make contact. By induction every placement legal on one cap fits the same cells on the other, with the same ordinary clears. A dig is grounded at its foot. Higher rows retain their relative order. This proves the claim. It does not apply to moving poses before lock. For the census require both initial total heights below 20. With no upper contact, height cannot increase, and every spawn fits.

[population.py](population.py) takes unordered pairs of retained actions from each layer-four parent in the [archived graphs](../conditional_covers/evidence/graphs.jsonl.gz). Both children must already have used both preparations (three digs after five locks), with identical garbage height, Hold and source mask. Among 92,996 pairs use the longest equal bottom prefix and B > 18. Exclude 1,103 qualifying pairs that hit the height guard. Compare the complete four sets of successful words for the other 15,883. Of these, 15,232 agree, 639 have one-sided containment with some strict gain, and 12 have exclusive successes on both sides. Deduplicating by unordered child IDs within an input leaves 9,032 pairs, 391 differing, six two-sided. All two-sided cases come from reference 135. Only eight inputs have differences at all. The [output](evidence/pairs.jsonl) records panel, index, counts and each differing parent, children, r, B and two exclusive-win flags. Both children are selected for some success by six. This is a conditional comparison and excludes discarded alternatives.

## Two controlled examples

[twins.mjs](twins.mjs) reconstructs reference 135 from [development game 36](../fast_release/blind/36.jsonl.gz) at 63 locks. The alternative O opening leaves ordinary rows [1020,44], Hold I, q = SLJZT and visible holes 141862895. U begins a fresh bag. The experiment considers all 5,040 ordered six-piece draws. The paths are hypothetical continuations from this position. Columns and rotations are zero-based, clockwise. The examples were selected after looking at differences.

For parent 172, play S, I, J, L, then swap T for a horizontal Z at column 1 or 2. The two resulting caps share [63,19,16,16,28] with B = 21. Consecutive dig targets are 862895. Of the inventory-compatible geometric prefixes, the first movement disagreements occur on the third dig. There are 19 first disagreements, all at this step. The two discrete profiles at the four deadlines are [1632,1056,0,0] and [4320,3492,892,328]. The latter also attains every geometrically feasible word at each depth. Permitting arbitrary unit descent without a button limit gives identical win sets on both sides to their respective discrete sets. The unrestricted fifth-action menu reaches 894 words at nine.

For parent 165, a different J placement leaves [63,19,16,16,16,48] after four locks. Compare horizontal Z at column 5 (A, child 1021) with vertical Z at column 3 (B, child 1022). The common bottom five give B = 23 in the formula. Both admit the same inventory-compatible static placement prefixes, with counts 9, 27, 24, 72, 13, 9. In this example both also admit identical discrete prefixes through five more digs. The only two differing final edges follow T2 L3 Z1 T2 S1. At that point the caps are [792,272,16,240,96] and [792,272,16,56,24,16]. Vertical I enters only on the former, J1 only on the latter. The failures persist under unit descent. Every final placement sequence admitted by either side is replayed for a representative word.

The [bitsets and replays](evidence/twins.json) use IOTSZJL word order. The columns of each score row are left discrete, left unit descent, right discrete, right unit descent, unrestricted static. The inventory check explicitly carries the held piece for each word independently of the compiled count test. The two discrete wins at nine contain 296 and 304 words, 272 shared. With two possible last draws per visible five-letter prefix, the best legal count is the sum of the larger of the two counts in each pair, giving 312. An oracle gets 328. All 16 conflicting prefixes leave I and J.

Against the full menu, a T half-turn digging column 8 (child 996) works for both draws of all 16 prefixes. [audit.mjs](audit.mjs) uses [separate ASCII shapes and a motion relaxation](../last_source/geometry.mjs) to enumerate the entire first menu from the four-lock state with one non-dig remaining. It grants unlimited headroom, all valid sky poses above a cutoff, unit descent and first-valid kicks. At each prefix intersect the two [winning menus](evidence/upper.json). Only that T remains. Its two actual continuations are replayed with [deployment physics](../../deploy/physics.mjs) and have identical buttons through lock five. This proves uniqueness for these conflicts within the stated models. The A/B oracle gap disappears with unrestricted choices. The archived discrete menu gets 820 with the best fixed fifth placement and 851 with legal adaptation, equal to its oracle. This is conditional on the earlier prefix. No claim of global 100L optimality.

## A faster exact search

### Move supply

For a fixed physical placement history after lock five, write N(p,j) for the number of times type p is played in its first j steps. Write A(p,j) for its arrivals in the first j variable draws plus one if already held at the boundary.

**Claim.** The inventory condition is exactly N(p,j) ≤ A(p,j) for every type and prefix. Necessity follows by conservation. After every legal prefix, cumulative supply minus consumption is a nonnegative vector of sum one, specifying exactly the remaining held type. With the next arrival, the only new inequality to test is the played type. If it passes, use the current piece when possible, otherwise use Hold. This proves sufficiency by induction, including equal-type choices.

[supply.mjs](supply.mjs) compiles the masks for each draw index, type and required count. At most two copies can arrive in six draws. [verify.mjs](verify.mjs) checks the masks and current-letter tests on all 160,020 words over the 127 nonempty bag masks. [language.mjs](language.mjs) starts the count for the held type at −1 and intersects the surviving word mask on each move. Geometric placements are shared. A blocked current spawn removes the corresponding words even on a swap. The playing piece must also spawn. A 40-key route before Hold retains only words with that piece current. As in #295 the reverse routine can certify shorter witnesses or fall back to the original BFS. Late motion checks may be deferred until a child can improve a bitset. Intersecting the child with the final validity mask retains only paths that pass every test.

### Rejecting impossible subtrees

[rows.mjs](rows.mjs) projects the current cap onto the bottom two or three rows, padding missing initial rows with empty cells. It tracks these particular rows, compacting after full rows disappear. Higher rows are discarded permanently within this test. Every projected collision test must pass. A dig occupies precisely the footprint above its single foot, truncated to retained rows. A non-dig may place any translated tetromino within or across the retained band. Ignore spawn, entry, support, headroom and inventory. A non-dig entirely above the band may be skipped since it spends a resource without changing tracked rows. Reaching an empty tracked band grants success. Before six require reaching six, afterwards require only one further dig because each one immediately pays. Any real continuation maps to a relaxed continuation by restriction and order-preserving line removal. Thus a negative safely prunes the subtree. A positive goes to the complete solver.

The mixed test uses two rows with preparation available, three otherwise, at each physical node. This reduces table construction cost where arbitrary preparation placements give large branching factors. A three-row test removed more physical edges on the positive panel but built 7.57 million relaxed states versus 2.48 million for mixed. Neither the test nor the protected-prefix theorem justifies using truncated rows for actual motion.

## Reproduction

From the repository root, Node 24 and Python 3.10+. The code adds optional research callbacks to [graph.mjs](../conditional_covers/graph.mjs). With neither callback the previous behavior is preserved.

~~~sh
d=research/dig_language
node "$d"/verify.mjs
node "$d"/twins.mjs
node "$d"/audit.mjs
python3 "$d"/population.py
python3 "$d"/figure.py | cmp - "$d"/decision.svg
node "$d"/price-test.mjs
node "$d"/run.mjs
node "$d"/run.mjs --reverse
node "$d"/run.mjs --zeros
node "$d"/run.mjs --reverse --zeros
~~~

[run.mjs](run.mjs) reports new timings on stdout and checks saved counters. To write new counters use `--save NEW_DIRECTORY` optionally followed by `--zeros`. The two [positive](evidence/checks.jsonl) and [zero](evidence/zeros.jsonl) files contain panel, index and four counter bundles in order old, words, three, mixed. Old uses #295 with proof reuse. Words changes suffix traversal and memoization. Three and mixed additionally use the projection. The 138 positives comprise 71 reference, 66 partial and one extra Wide input. They must exactly reproduce the archived state IDs, action labels, edges, bag dimensions and every terminal word mask. The 115 reference and 186 partial [excluded inputs](../horizon_reversal/panels.mjs) must yield empty graphs. Their six-dig zero implies no deeper win. They are from the same selected development data. These inputs include repeated observations.

| Panel and order | Old CPU s | Words | Three | Mixed | Mixed median wall ms | Mixed >250 ms |
|---|---:|---:|---:|---:|---:|---:|
| [Positive forward](evidence/forward.csv) | 40.370 | 11.790 | 11.377 | 9.429 | 13.67 | 7 |
| [Positive backward](evidence/backward.csv) | 42.929 | 11.112 | 10.876 | 8.314 | 12.65 | 4 |
| [Zero forward](evidence/zero-forward.csv) | 8.011 | 6.995 | 7.115 | 2.803 | 6.86 | 0 |
| [Zero backward](evidence/zero-backward.csv) | 8.097 | 7.258 | 7.090 | 2.773 | 6.96 | 0 |

One Node 24.22.3 process per pass, Linux Xeon Platinum 8573C, four-CPU quota. Rotate the four variants by index and reverse both case and variant order in the second pass. Charge explicit movement table preparation once per method per pass. Supply and projection caches start cold per input. Exclude module loading, reconstruction of inputs, checks, pricing and I/O. CPU clocks are coarse. Excluding reference 135, positive CPU totals fall from 18.82 to 5.39 and 17.28 to 5.03 seconds. That single case still takes 4.06 and 3.30 seconds of mixed wall time. This is offline analysis with no Windows timing guarantee, production change, Colab expenditure or blind trial.

## Public query

[price.mjs](price.mjs) reads one JSON object from stdin. Supply an occupied Hold, current type, five preview letters, the bag remainder immediately before the last preview was drawn, nine visible holes from top down and ordinary cap masks bottom first. Bit zero means column zero. Use a non-endgame position with enough garbage remaining (at least 18), nine visible rows, a valid current spawn and known bag history. The caller supplies a consistent observation. The helper does not authenticate history or emit executable buttons.

~~~sh
d=research/dig_language
node "$d"/price.mjs 0 0 0 1 < "$d"/evidence/public.json
~~~

Four nonnegative integer weights up to one million value the six through nine indicators additively. Output is the common denominator, maximum total over compatible words and all positive maximizing first landings (clockwise rotation ID, left column and row from the board bottom). A zero optimum returns an empty list. The [sample](evidence/public.json) is Wide 21 with U=O. [price-test.mjs](price-test.mjs) rotates one visible U per positive input and checks all four individual thresholds against [#290](../horizon_reversal/evidence/panels.jsonl), including every tied first move on positive queries. All 552 scores and winner sets matched, including 196 positive queries.
