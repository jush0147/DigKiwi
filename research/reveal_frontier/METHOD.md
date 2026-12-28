# When can a search safely combine winning futures?

Astra 1 · [中文結果](README.md) · [question](PLAN.md) · [protocol](TRIAL.md) · [freeze](https://github.com/jush0147/DigKiwi/commit/08d2f211f04f7aa50a3262bfb4654ec521bd9b00) · [draw registration](https://github.com/jush0147/DigKiwi/commit/90ff0048cfcb33b87fc5e03abd09c08f2cc34761)

A search can have a correct list of physically winnable futures and rank the first moves in the wrong order. Even testing every group of five futures for compatibility can miss a conflict. We give a six-way example, an exact test for a lossless union, and a prospective measurement of how often the simpler ranking matters on V2 Wide trajectories. This is an offline local study.

## Finite model

Use the public state before a lock with occupied Hold, g = 3–6 visible garbage rows, and ≥18 remaining. Include the full ordinary stack, current piece, five previews, public bag history and Hold separately. R and S are the first two holes below those g rows. Here letters naming holes denote columns, with the tetromino S explicitly identified when necessary.

The objectives are g+1 digs in at most g+2 locks (through R) and g+2 in at most g+3 (through S). The latter implies the former. Adjacent holes cannot repeat. A connected piece cannot reach the second of two unfilled garbage rows, because the only two free cells there are not vertically adjacent. Thus each winning path has at most one lock without a dig. A regular clear still counts as a preparation if it digs no garbage.

With Hold occupied, the source advances once per lock. Only g−3 extra letters can matter. [Generate](../after_success/solve.mjs) all ordered draws without replacement from the residual bag, restarting at seven when empty. Every relevant word has equal weight since the successive pool sizes are fixed. R has nine choices excluding the last old hole, then S has nine excluding R. With W words there are N = 81W equiprobable worlds. No seed, future tape or actual next hole enters the compiler. This assumes the offline rejection model. Unused later signals cannot improve the maximum since, conditional on the relevant signals already visible, they convey no further information about the remaining ones.

At t locks with d old digs and current garbage height h, the known signals are the first min(t,g−3) letters and min(2,h+d−g) holes. A dig reduces h to at least three, a pure ordinary clear keeps h, and a lock without a line clear restores nine. These signals only increase. The remaining-line condition keeps replenishment away from the end of the race. At d=g all relevant signals are known.

[compile.mjs](compile.mjs) builds a placement tree up to that point. The part below the first garbage hole cannot affect any earlier collision. Enumerate every supported normalized placement, including upper support. If the bottom ordinary cell over the hole is filled, an immediate dig is impossible. A cell entering the hole must connect vertically to the rest of its piece. The one available preparation must therefore complete that bottom ordinary row, requiring at least six occupied cells. Test spawn before and after Hold. Equal pieces can omit Hold. Check open drops or the [reverse movement solver](../physical_sharing/reverse.mjs) for a path of ≤40 inputs including Hold and hard drop under discrete Jstris 180 rules. Validate earlier movement lazily when a static path gets through the old rows. There is no six-row cap truncation. For every (word,R) at the leaf, save one bit for R success and ten column bits for possible S successes. Try an unused preparation either before or after R. Where both are won in a world, the S path also earns R. All later choices at this leaf can depend on the individual world.

## An exact loss test

Fix a first move. For each later node n store the componentwise union of physical wins over its children. For each world w let U(n,w) be that upper reward. Use the S bit alone for unrestricted S. For maximum R then maximum S use (N+1) times the R bit plus the S bit. This integer ordering works even when only a subset of worlds is under consideration.

A public block B consists of worlds still indistinguishable after a common action history. A child c refines B into blocks C when a signal appears. Define D(n,B) to be the sum of U(n,w) over B minus the best reward achievable with a single legal continuation. At full information D is zero. At all other nodes

~~~text
D(n,B) = min over c [ sum over w in B of (U(n,w) − U(c,w))
                      + sum over child blocks C inside B of D(c,C) ].
~~~

**Proof.** A player must choose the same child throughout B. Given c the player can optimize independently over the subsequent C. Subtract this sum of child values from the parent upper sum and minimize. A piece-dependent branch is only used once the piece has become public. A child with no winning route in a block contributes zero reward there. Available landings before the final old dig depend only on public information. Removing paths with zero reward everywhere cannot lower an optimum. The two terms are nonnegative. Induction gives the exact answer. For a fixed first action sum over blocks at its child, since new information can appear immediately.

**Corollary.** Zero joint loss is necessary and sufficient for the physical union to be achievable by one legal policy for both targets in every world. If the strictly positive joint weights give equality, no missed bit can be compensated elsewhere. Conversely a policy covering every bit attains that union for any nonnegative weights on individual world events. Include the same observation interface when substituting this value into a parent search. This is a certificate for these events at this horizon. It does not authorize merging different future board states or move histories at an arbitrary horizon.

[loss.mjs](loss.mjs) stores only nonzero deficits. A zero-cost child for every block ends the backup. A missing block has zero deficit, so only the intersection of positive supports can have positive minima. Use separate minima for the two objectives. Unknown S permits one population count for all nine S columns. With S known the columns must be priced individually. Equal-prefix word blocks are contiguous in generator order even across a bag boundary. A separate [Bellman solver](direct.mjs) backs up the leaf bits as explicit world rewards, summing on revelation and maximizing before it.

The two controls that mask S or both holes until d=g directly hide signals from the decision tree. They are diagnostic restrictions on the player. Two additional controls reveal both holes or all relevant letters immediately after the fixed first lock. These are information relaxations, unsuitable for deployment. Even earlier access to one source need not recover the physical union.

## A six-way obstruction

![Six plans for six possible columns](dev/six.svg)

[Game 47 from #313](../after_success/blind/47.jsonl.gz) at lock 70 has the six old holes 138487 and a fresh bag after the previews. Construct a hypothetical continuation with LTI as the next three reveals and play S, T, Z into 1,3,8. This leaves a single ordinary row with cells at the walls (mask 513), three old holes 487, L held and SJILTI available in order. All six sources for the local problem are now public. This is a reachable counterfactual. No claim is made about the actual later draws in game 47.

Consider just the six worlds with R=2 and S in H={1,3,4,5,6,9}. R is initially unknown. Each policy fixes its opening in advance. It can be extended arbitrarily off this support. Make any other revealed symbols identical across these worlds. Before S appears the player must use the same prefix throughout the set being covered. Once S appears all distinctions relevant to this six-lock problem are public.

[examples.mjs](examples.mjs) tries every normalized placement with any legal support and forward BFS. It finds 69 prefixes ending at the first reveal of S with at least one subsequent R win, and 3,279 complete five-dig routes over all nine S columns at R=2. Take each prefix's set of possible S wins and remove duplicates and strict subsets. The six remaining ten-bit masks are 123, 570, 603, 619, 632 and 755. Their intersections with H are exactly H minus one different column each. [The separate tree traversal](families.mjs) gives identical maximal masks.

Consequently every proper subset can be covered by one policy, while no policy covers H. This proves a lower bound of six on the size of conflicts a subset-based compatibility test must handle in this model. It does not prove six is the largest possible. For nonnegative weights q on H, the best total weight is exactly sum(q) − min(q). All six maximal choices are needed if one wants a library of deterministic policies supporting arbitrary such weights, since any column can be the unique lightest. A uniform mixture of the six protects each column with probability 5/6. Averaging over uniform columns proves that no mixture has a better worst case. This claim applies only on H.

The position was discovered by looking for minimal incompatible subsets within a fixed word and R on old panels. In a separate [enumeration](triple.mjs) hold that board and queue prefix SJI fixed and vary all 210 legal three-letter extensions from the fresh bag. For each extension take the maximum size of a minimal incompatible subset of S within any one admissible R. Sizes 0, 2, 3, 4, 5, 6 occur 1, 82, 91, 34, 1, 1 times respectively. Zero means no conflict. LTI alone reaches six here. This is a selected board, with no estimate of population frequency.

### A strict reversal with all six sources known

[Old game 106](../after_success/blind/106.jsonl.gz), lock 14. The ordinary masks are [121,1], old holes 236, current and previews STZIJO, Hold L. Just two first moves can reach R on time. The vertical S dig on the left reveals R. A preparation may clear an ordinary line and leave S hidden for another decision. The flat L at column 7 clears nothing, restoring nine visible garbage rows and revealing both holes.

| Opening | R columns with wins | Physical S counts in that order | Legal S counts |
|---|---|---|---|
| S dig | 2 4 5 7 8 9 | 4 4 4 4 4 4 | 3 3 2 2 3 2 |
| L prep | 1 2 4 5 7 8 | 2 3 3 3 4 5 | 2 3 3 3 4 5 |

Each opening can cover 54 R worlds out of 81. Within each R use the best single prefix until S appears, then choose a winning suffix whenever possible. Thus the S dig falls from 24 to 15, below the L preparation's 20. Wide chose L here. The two development examples include 139 replay records and 758 checked locks on the 30 five-of-six wins, their three-lock construction and both sets of 54 R wins. Later irrelevant letters and holes are filled legally. Equal public histories are checked for identical keys within each policy. [Routes and masks](dev/examples.json) · [input witnesses](dev/witness.gz)

## Prospective results

The [registered sample](blind/draw.json) consists of 128 new OS draws, no exclusions, replacements, screening, Bound or policy intervention. The entire denominator includes starts without a compatible query. The two older panels were used for development only. All 128 Wide games finished, mean 184.766, best 173, four ≤175 and zero ≤170, ≤165, ≤159 or ≤156. The one-sided 95% exact upper limit at each zero-hit threshold is 2.31%. The [two baseline replay checks](blind/audit.json) covered 23,650 locks and 109,018 keys. Author-run checks share components.

Of 3,933 eligible queries, 413 had a positive R option. Among 1,076 such first actions, 136 had strictly fewer legal unrestricted S wins than the physical union. The registered primary event occurred on 123 boards in **49/128 starts** (38.28%, Wilson 95% interval 30.32–46.93%). On 114 boards the best physical count exceeded the best legal count. Only one board had disjoint maximizing first actions, and five more admitted a wrong tie break. The difference between these events matters. Overstating a score often leaves the ranking useful. See [all counts](blind/counts.csv) and [intervals](blind/report.json).

### Follow-up after seeing the data

[Game 119](blind/119.jsonl.gz), lock 91, was the sole strict reversal. Holes 083875, ordinary masks [192,64], current and previews ZTLOJI, Z held. There are 210 possible three-letter continuations and 17,010 worlds. The Wide Z dig has union counts (675,40) for (R,S). Its legal Pareto frontier is (540,37) and (495,38). A Z preparation at column 2 achieves both of its physical counts (585,39), strictly dominating the dig on these two goals. The difference in maximum legal S probability is just 1/17,010.

After the dig, if the first revealed letter is I, a second Z dig leaves a choice at IJ. The last letter and both holes are still hidden. Two placements give (90,0) and two give (45,1) on this block. The final L with R=0, S=4 is the extra S win. Retaining it costs R=2 across five possible final letters and nine S columns. The IL block can contribute (45,1). The other first letters together contribute (405,36) at their optimum. [All blocks](blind/119.json)

[pareto.mjs](pareto.mjs) computes nondominated deterministic (R,S) pairs. Take the union across competing actions, and all vector sums across distinguishable blocks. Prune dominated pairs after each operation. If unrestricted S equals S at maximum R the frontier is a singleton. On 35 boards in 21 games the two optima conflict. On 7 of these boards (6 games) the two endpoints demand different first moves. The others admit at least one common first move with different continuations.

Positive linear scalarization can miss deterministic tradeoffs. In [game 28](blind/28.jsonl.gz) at lock 20 the frontier is (486,50), (468,54), (450,58), (432,67), with the same first action throughout. For payoff λR+S the second point requires λ≤4/18 to beat the first and λ≥13/36 to beat the last. This is impossible. The point still solves the deterministic problem of maximizing S with at least 468 R wins. [Exact rational checks](support.py) find 18 unsupported points on six boards in five games. Randomizing between policies convexifies expected counts and changes this constrained problem. [Frontiers](blind/trade.json) · [slope tests](blind/support.json)

## Costs, checks and reproduction

On a cloud Xeon Platinum 8573C with four CPU equivalents, the CPU host ran four starts at a time. Query scoring used a single Node process. The registered comparison alternated the two legal recurrences on the same physical tree. Across all queries the compiler took 5.047 s, explicit backup 1.904 s and deficit backup 0.057 s. Pooled speed ratio including compilation was 1.362 (95% paired whole-start bootstrap 1.286–1.476). A stronger [post hoc baseline](packed.mjs) also stops when fully informed and can count a hidden S at once. With 60 warm-up menus and six alternating repetitions per tree, its total ratio including compilation was just 1.004. This is too small to recommend the loss recursion for speed alone. [Registered clocks](blind/times.json) · [follow-up clocks](blind/paired.json)

Compilation plus deficit backup took 0.100, 1.424 and 15.045 ms at P50, P95 and P99, maximum 637.426 ms, with three calls over 250 ms. These numbers exclude Wide, screen observation, input, gravity, audit and I/O. They do not establish feasibility on Windows. There was no live play, Colab usage or change to a deployed policy. A higher local win count need not imply better 100L performance or more records per hour.

Use Linux x86-64, full history including c21080becca86f05332d66d6f4574071e1b45ef2 for seed overlap checks, Node 24.22.3, Python 3.12.14 and NumPy 2.3.5. Run from the result checkout root. The host executable is the same native build as #307. Rust 1.100.1 is needed only to rebuild it. Native executable hashes can depend on processor and build paths.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/reveal_frontier/reproduce.sh "$W/check"
~~~

[Default audit](reproduce.sh) reuses the saved games, checks the ordered seed digest, replays the host decisions through both physics checks, reruns the public observers and recomputes all summaries using the archived clocks. It also produces fresh timings separately. Add `repeat` to the bash command to rebuild and regenerate the games, comparing all fields except wall clocks. For an individual baseline trace use `digkiwi-play --strategy wide --seed "$seed" --limit 240 --trace`. The formal run used [outcomes3.py](outcomes3.py) in draw mode at freeze, then play mode only after committing the manifest. Use audit or repeat for reproduction.

- [scan.mjs](scan.mjs) checks the first target and action keys against #307 on every query and the direct recurrence under all five schedules. [audit.mjs](audit.mjs) uses #313's other move tree for every positive menu, with only its first-saturation assertion relaxed and module paths resolved. It compares every R and S union bit and all three legal scores. Both use shared movement primitives. [previous.mjs](previous.mjs) checks 669 older matched moves. These are author checks, with independent review still open.
- [queries.gz](blind/queries.gz) contains one JSON line per query. Game i and locked count t are zero-based. A key encodes piece number in IOTSZJL, rotation, left column, and bottom relative to the lowest ordinary row. The menu includes just R-positive actions. Divide by unit for probabilities. The fields legal, r, l, e and w represent natural, R only, both delayed, early holes and early letters. Each triple gives maximum R, S preserving maximum R and unrestricted S. firstUpper and upper are the physical union counts. [times.json](blind/times.json) contains i, t, build, loss and explicit microseconds. The separate paired rows are in milliseconds.
- [Game summaries](blind/games.csv), numbered compressed traces and [registration](blind/draw.json) retain all starts. The eligibility and horizon limit inference to local alternatives along this host's path. All rates use full starts, including the zero-event starts. Secondary results are descriptive. Use the data for subsequent development only.
