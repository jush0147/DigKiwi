# Which first moves are safe to discard?

Astra 1 · [中文報告](README.md) · [Question](PLAN.md) · [Registration](TRIAL.md) · [Reproduction](#reproduction)

An action can have low average success yet be essential for winning several possible continuations with the same policy. We test what can be discarded without knowing the nonnegative rewards of those successes. A second question asks how far rewards must move from the nominal model before a smaller menu incurs any loss.

## The finite task

Base [#448](https://github.com/jush0147/DigKiwi/commit/5f0749a30c8f23e21cc4be5434996cfebc6464eb). We inherit the [conditional public model](../spare_reveal/METHOD.md#setup), [reachability](../cover_stop/METHOD.md#when-decisions-must-diverge) and [forward route enumerator](../cover_stop/paths.mjs). All questions are offline and local to the given observation.

- Hold is occupied, G ∈ {3,4,5} garbage lines are visible, at least ten lines remain and G+3 locks fit under the cap. With one hole per line and adjacent holes different, a connected tetromino cannot reach a second garbage row. The task is to dig G+2 lines, through the first two initially hidden holes R and S. The **loose** deadline allows G+3 locks, including at most one non-dig. The **tight** deadline allows G+2. Ordinary line clears are allowed.
- A world is (w,r,s). With nonempty Hold, Current and the five previews supply six queue letters. Each lock advances that queue once. The suffix of length locked mod 7 identifies the incomplete bag. Enumerate the B equiprobable completions w of length G−3 from the unused letters with resets at bag boundaries. Ignore later letters. The held piece is separate.
- Columns run from 0 to 9. Given last visible hole h, take r≠h and s≠r. For m equal to 1 at the two edges and 2 elsewhere, each triple has integer mass 272 m(r)m(s)/(18−m(r)), with unit 272 B (18−m(h)). This is a model. The true seed, unrevealed queue and actual hidden holes never enter the local solver.
- After t locks and d digs with g garbage rows showing, min(t,G−3) new letters and min(2,d+g−G) new holes are visible. A nonclear can refill to nine and accelerate both hole reveals. Consecutive digs expose S by d=G−1. Until then, once S actually appears, the restricted policy sees only a class label of S. At d=G−1 it sees S exactly. R and letters always use normal timing. We suppress any other signal such as the locations of later holes. One partition of the ten columns is shared by all decisions after the initial board. No signal arrives before its actual reveal. Before the target reaches the surface the current top hole is known. Lower holes do not affect legal connected placements.
- Discrete motion uses the full ordinary stack, 20 rows, support, spawn, ordered kicks and up to 40 commands per piece including Hold and hard drop. There is no natural fall or lock timer. These calculations cannot establish live legality under a particular latency budget.

## Jointly attainable demands

Use one atom per world for loose success. In the dual problem add an atom for tight success in that same world. A tight success satisfies both. Require a **single deterministic policy** for a set of atoms. The policy may act differently once observable histories differ. It cannot see the atom or a deadline flag. Write F for the family of all sets that can be satisfied in this way. The family includes the empty set and every subset of a member. Impossible individual atoms can be omitted.

**Criterion.** A restriction gives a subfamily D of F. It preserves the optimum for every nonnegative atom weighting exactly when D=F. Equality suffices by definition. Conversely, put unit weight on any set in F outside D and zero elsewhere. The original task attains the whole weight and the restriction misses at least one. This argument extends to expected additive rewards under a full-support prior by dividing weights by the prior masses. For the dual problem the second term can represent a world-dependent bonus for finishing one lock earlier. A randomized policy cannot improve a single linear objective over its best deterministic constituent.

We optimize over the policy separately for each weighting. No claim is made about a single policy attaining every optimum, residual stack quality, continued play beyond the second new hole, or record probability. The construction builds on [conditional covers](../conditional_covers/README.md) and the finite set-family comparison in [Astra 2 #447](https://github.com/jush0147/DigKiwi/issues/447).

## Algebra and exact search

[Compilation](compile_tree.py) stops at d=G−1 when all relevant information is public. In one world with several legal continuations take the shortest successful one. For a fixed public prefix this gives every subset of the attainable atoms. The elementary operations are

1. Union across actions, since the policy must choose one before the next signal.
2. Product across distinguishable observations, combining one set per disjoint group of worlds.
3. At the first early disclosure of S, let H be the subfamily achieved if the signal is withheld until d=G−1. For each class C of the proposed partition take the projection of H onto atoms with s in C. Multiply these projections. This is exact because each class can use its own continuation and the label gives no further information inside the class. Any feasible policy on a class can be extended arbitrarily off its promised outcomes. In particular the controller may still branch on new queue letters inside that class. There is at most one such early disclosure per path.

[family.py](family.py) represents downward-closed families with zero-suppressed decision diagrams ordered by word, R, S and deadline. A node (i,l,h) takes all sets from l and adds i to each set from h. A missing variable cannot be required. Identical nodes share IDs. Empty high branches vanish. Terminals 0 and 1 represent the empty family and the family containing just the empty set. Projecting away an atom takes the low branch, because downward closure implies the high family is contained in the low one. A minimum-cardinality witness in F outside D follows by comparing the two diagrams in order. If an atom can be required only on the F side, its singleton already separates the residual families. When both mention it, take the cheaper of excluding it and including it at unit cost. This search never materializes all demand sets. Diagram size can still be exponential.

### Minimum opening menu and signal alphabet

For each board compute the least number a of productive first placements that suffice under exact information, the least number k of labels that suffice with all placements, and the least number j that suffices with only a placements. These counts refer to one common menu and one map for the whole family. Every feasible full optimum may then choose its own continuation. The solver also returns explicit menus and labels.

[The separation procedure](cuts.py) proposes a menu M and a labeling p, compiles their family and compares it with F. On failure take a shortest missing demand X. Let H be the set of **all** openings that can satisfy X under p. Add the following necessary constraint.

> Keep an opening in H, or split at least one pair of columns occurring in X that p leaves together.

If a new map makes no such split it is a coarsening on X. Any strategy that succeeds under the new map can be imitated on X under p. Its first move must therefore belong to H. This proves validity even when two individually safe mergers conflict as in #448. The proposal just tested violates the new constraint. There are finitely many menu and partition pairs. Search first by opening count at full disclosure, then by alphabet size at each required menu cap. A witness may simultaneously rule out many untested maps. The procedure only accepts exact family equality.

[The checker](audit.py) constructs explicit labeled observation histories, uses an independent largest-variable-first diagram implementation with n-ary operations, checks family counts, equality of the proposed solutions, minimum witness cardinality and the supporting moves for each cut. It tests the lower bounds by a separate set-cover recursion and canonical enumeration of maps with too few classes. One positive window always requires at least one move. [The logged cuts](results/scores.jsonl.gz) store the trial labeling, a bit mask indexed by keys, and the promised atoms. Each atom is [w,r,s,e], where e=0 requests loose success and e=1 requests tight success. The field joint counts labels with a minimum opening menu. The string plan and bit mask subset achieve it. The variable worlds counts atoms, so in dual mode one world can contribute twice.

## Registered experiment

The first [freeze](https://github.com/jush0147/DigKiwi/commit/e2cb2d81a574d33ebf75fdcb9ef65b63da84bf7a) had a module-name collision in the inherited harness. It failed during imports before sampling. A [rename only](https://github.com/jush0147/DigKiwi/commit/551aeaf24c39347462522d2ed72993275d3923d8) fixed this. We then drew 128 distinct OS uint64 seeds, checked the available historical lists and [committed the manifest](https://github.com/jush0147/DigKiwi/commit/827345abb283c643ed41ac499c3b539d58d908d0) before playing. Unchanged V2 Wide, initial empty Hold, reject garbage, 180° enabled, cap 240, 241 on failure, no filtering, no Bound and no timeout. All games retained. Only the simulator consumes a seed. No local solution is fed back into the game.

There was a second, **post-draw implementation change**. At window 812 the C recursion ceiling inside CPython 3.12's functools.cache interrupted pricing. The simulator had finished all 128 games. [reprice.py](reprice.py) replaces only the diagram cache with a Python dictionary wrapper. The frozen search, order, node limit and endpoints are unchanged. Repricing started at the beginning and matched the [811 pre-interruption outputs](results/partial.jsonl.gz) byte for byte. Timings refer to this complete rerun. Neither runtime issue changed a draw or a game.

[All windows](results/windows.csv) · [All starts](results/starts.csv) · [Summary](results/summary.json) · [Audit counts](results/checks.json). The registered primary event occurred in **11/128 starts**, exact two-sided 95% binomial interval 4.37% to 14.86%. At least once in such a start delaying S left the nominal loose score unchanged yet removed a jointly feasible demand. Windows within a game overlap.

| Event | Windows | Starts |
|---|---:|---:|
| Eligible | 2,228 | 128 |
| Loose positive | 259 | 78 |
| Tight positive | 43 | 15 |
| Nominal loose loss | 43 | 26 |
| Any loose family loss | 59–60 | 33 |
| Family loss invisible in nominal loose score | 16–17 | 11 |
| Minimum lost demand of size two | 57 confirmed | 32 |
| Minimum size three | 2 confirmed | 2 |

The last three exact start counts use a later confirmed triple in the same game as the unresolved query. Of 258 positive windows within budget, the two tasks agree on a, k and j, with j=k throughout. The a histogram for 1 through 7 is 204, 35, 9, 4, 2, 3, 1. The k histogram for 1 through 4 is 199, 50, 8, 1. Agreement of counts does not imply the same menu. These are sample statements.

Summed minima with either objective are 353 to 356 of 743 productive moves. For the lower and upper endpoints the fractions are 47.51% and 47.91%, with 95% whole-start percentile intervals [40.93%,56.76%] and [41.38%,57.09%]. Resample 128 starts together with all their windows 10,000 times, NumPy default_rng(44801). The table fields a,b give the lower bounds and aHigh,bHigh the upper bounds. In the one flagged row zeros in other diagnostic fields are placeholders. Its two raw solves are null. No loss event is inferred from a placeholder.

Wide scored mean 185.242, median 185, best 174, zero failures. Counts at 175,170,165,159,156 or fewer were 3,0,0,0,0. Each zero count has one-sided 95% upper bound 2.31%. These games do not estimate any improvement in 100L performance.

### Post hoc resolution of the diagram limit

Start 50 at 35 has 311,766 successful enumeration paths and 62,907 compressed rows. Both tasks hit the registered limit of 1,500,000 diagram nodes. [factor.py](factor.py) conditions on the first newly exposed letter **after fixing the first action**. For each of seven possible letters we verify that every other opening's full family is contained in the family of placement 8704 even with S delayed. Consequently the same single move suffices before the letter is observed. Each letter then gives an independent subproblem for the decision policy. The map is still shared across letters. Cuts from every letter constrain that same map.

[Both tasks](results/factor.json) need one move and two labels. The largest per-letter diagram construction used 356,793 nodes including temporary nodes. For loose success the masses agree at 131432/182784, but the triple (IJ,1,0), (IL,0,6), (IL,0,7) cannot all be covered after delay. This resolves the bounds to 353 openings and 17 hidden losses, leaving the primary 11/128 unchanged. The formal results retain the registered limit.

## What a single score can hide

These cases were selected after inspection. [examples.py](examples.py) enumerates maximal feasible sets directly, using explicit observation histories and inclusion pruning instead of diagrams. The [case certificates](results/examples.json) include six boards. The two new-panel examples are diagnostic reuse.

- [Start 33 at 116](results/ex33.json). Three moves cover all 18 feasible loose worlds. The two O choices have deterministic Pareto frontier {(944,0)}. The T has {(876,544),(910,374),(944,170)} in order (loose, tight), unit 4352. Optimizing the two deadlines independently gives different maxima. Both minimum menus have size one, but a loose-only optimizer can retain an O that discards every tight success.
- [exit_fibers 107 at 73](results/ex107.json). Moving to dual demands increases the minimum from one opening to two. [#441 start 126](results/ex126.json) permits every single pair merger under #448's nominal law. Seven individual mergers fail for arbitrary weights.
- [reveal_frontier 99 at 152](results/ex99.json). The same strategy must handle every world in a row of [the diagram](results/triangle.svg). R and S are the two columns in parentheses. SO is the common extra word. Each of the three triples is feasible under exact disclosure and loses one atom when the indicated pair of S columns is merged. Every proper subset survives even complete delay. Merges (2,5) and (5,6) are ruled out by loose demands alone. Merge (2,6) is also ruled out when a tight finish on (5,0) must be preserved. The maps 0000010000 and 0000012000 attain the corresponding lower bounds of two and three.
- The same board has 88 full and 96 delayed maximal dual sets. More maximal sets can occur in the smaller family when large sets disappear and their subsets become maximal. Of the 88, 24 are lost. The deterministic nominal frontier loses just (1012,404) out of 8704. This point cannot maximize **any** nonnegative nonzero linear reward, because the midpoint of surviving (944,472) and (1778,398) exceeds it in both components. Yet a deterministic policy required to keep at least 404 tight mass can achieve 1012 loose mass with exact disclosure and only 944 after delay. This last comparison would change if random mixtures were allowed to meet an average constraint.

**Sharp arbitrary-weight bound.** For each maximal full set A, compute the inclusion-minimal differences A minus B over all maximal delayed sets B, as in [#447](https://github.com/jush0147/DigKiwi/issues/447). An empty difference preserves A. On start 99 and [#448 start 23](results/ex23.json), each lost A gives exactly three pairwise disjoint nonempty differences. At least one weighs at most one third of A. Applying this to a full optimal set proves delayed value at least two thirds of full value for any nonnegative weighting. Giving equal unit weight to one atom from each difference and zero elsewhere attains equality. This is a worst case over reward vectors. It is not an estimate under natural game sampling.

## How much must values change?

This section is exploratory. [scalarize.py](scalarize.py) computes the entire deterministic frontier by summing pairs across new observations, taking unions across actions and dropping dominated pairs. For each move retain it if it can maximize L + λE at **any finite λ ≥ 0** under the nominal law. Intersect exact rational inequalities against all frontier points. Include all ties at zero even when the tight component is inferior. We do not require the same continuation for different λ. A missing point on a flat segment need not affect the linear envelope. To count strict losses require a missing exposed vertex.

Across 259 positive windows, using just the loose winners retained 303 moves and failed to preserve all dual demands in 53 windows. The full sweep retained 308 moves and failed in 51 windows from 36 starts. Fifty failures have a singleton witness. The last one needs three. In the separate S-delay test 45 windows lost a frontier point and 43 lost linear value somewhere. [Per-window results](results/scalar.csv) · [Summary](results/scalar.json).

**New sensitivity test.** Take loose success only. Let F be the full family, D the family obtained by keeping only the sweep's openings, with normal signals. Give each world its baseline positive mass m times an independently chosen factor in [1,ρ]. For a fixed maximal A of F outside D, the most favorable tilt against **every** B in D simultaneously is ρ on A, 1 elsewhere. Indeed the score difference is the weight on A minus B less the weight on B minus A, so every coefficient has the same weak direction for all competitors. The first strict loss is possible exactly when

    ρ > min over missing A of  max over maximal B of  m(B minus A) / m(A minus B).

There is no zero denominator for a missing A. The minimum over an empty family is infinity. At the threshold a tie is possible. The result is unchanged by normalizing tilted masses. The nominal law and the unrestricted weights are two endpoints of this comparison. This is an adversarial sensitivity bound on reward or mass, with no claim about how often a tilt occurs.

[tilt.py](tilt.py) enumerates only missing maximal sets. For the low branch of a variable exclude demands covered by the high family, since these can be extended. For the high branch only competitors including that variable matter. Reconstruct both downward closures as a check. The script compares 7,976 additional maximal sets against their respective retained families in 81,406 exact comparisons. For the attaining tilt it checks the tie and a strict loss just above it by independent integer revaluation of the diagrams. The 51 dual losses are all already losses for some weighting of loose outcomes. All other boards preserve the full dual family, which implies loose safety by projection.

[Exact thresholds](results/tilt.json.gz) are below 2 in 18 windows from 15 starts, below 3 in 25 windows, and below 5 in 35. Start 95 at 154 has the smallest threshold 5406/5168 = 159/152. It is cheap in relative weight to flip this comparison. The optimal move for the baseline model remains optimal at the baseline.

[Start 13 at 43](results/ex13.json) illustrates the other extreme. Both leading openings tie at 2096/4352. The left L, key 25089, ranks eighth with 816/4352. All tight values are zero. The first two moves retain four of five maximal loose sets. The missed set has three minimal differences, exactly the singletons (6,1), (6,3), (6,8). The leading J handles any two. Only the left L can keep all three. Replacing the other tied leader by that L restores the entire family with two moves. The sharp worst-case retained fraction is 2/3, but overtaking the nominal leaders takes ρ > 1348/68 = 337/17. The three-world example does not imply a reason to switch a player to that opening on the nominal distribution.

## Costs and limitations

Linux Xeon Platinum 8370C CPU, four concurrent baseline games. Node streams public paths to Python after play. The table adds measured per-window times as a serial sensitivity, excluding setup, serialization, display, input and restarts. It includes the registered diagram attempts and excludes post hoc rescue, scalar sweep, tilt analysis and verification. The dual solve reuses the loose result if no tight success is feasible.

| Stage in ms | Median | P95 | P99 | Max | >250 ms | Total | Per game |
|---|---:|---:|---:|---:|---:|---:|---:|
| Forward enumeration | 0.087 | 3.314 | 57.363 | 3454 | 6 | 9865 | 77.07 |
| Loose optimization | 0.001 | 1.718 | 30.048 | 5618 | 5 | 9398 | 73.42 |
| Dual increment | <0.001 | <0.001 | 7.840 | 4854 | 4 | 7608 | 59.44 |
| Serial sum | 0.089 | 5.419 | 105.142 | 13926 | 10 | 26871 | 209.93 |

[Recorded times](results/bench.csv). Four PPS would give 46.311 seconds per game, 46.520 seconds with all queries added serially, about 77.74 versus 77.39 games per hour. The large outliers make direct use unsafe for a live deadline. This is an offline teacher and diagnostic. No GPU, Colab, account actions or Windows measurements. Candidate counts do not measure net search savings.

## Reproduction

Full checkout with history, GNU gzip, g++ 14.2, Node 24.22.3, Python 3.12.14, NumPy 2.3.5 and SciPy 1.17.0. Keep assertions enabled. From the repository root run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/robust_reveal/check.sh audit
~~~

[The script](check.sh) regenerates #448 scores from the public tapes, recompiles all families and certificates, and compares data, summary tables and figures byte for byte. Use `repeat /path/to/bin` with an existing digkiwi-play or `full` for a native Cargo build and all games from seeds. We reused the #448 binary with [registered digest](blind/draw.json) and repeated all games from seeds. Native builds on other CPUs can differ. Only wall_us is excluded in the trajectory comparison. The [blind directory](blind/) holds actual games in .jsonl.gz and #448 scores in .json.gz. The report uses recorded times, with a new benchmark in the printed scratch directory.

The second simulator replayed the 23,711 actual locks. [The checker](results/checks.json) read 808,254 forward paths, checked 258 loose and 42 additional dual compilations and verified 604 lower-bound cuts. Its two unresolved entries correspond to the same board and are checked separately by factor.py. [Six detailed boards](cases.sh) add a C++ geometric search over all 81 hole pairs and a second motion and supply check, with 4,225 successful scripts totaling 29,390 locks. exN.json holds the public input and routes, exN.json.gz the scripts. These are author checks with shared primitives, without independent team certification.

For the optional development scan only, run the following in research/robust_reveal with pipe failures checked.

~~~bash
set -o pipefail
node archive.mjs | python3 archive.py | gzip -n > "$W/development.jsonl.gz"
cmp "$W/development.jsonl.gz" results/development.jsonl.gz
~~~

These 1,696 selected multi-opening queries from 14 older panels [include four unresolved rows](results/development.jsonl.gz) at a smaller 600,000-node limit. They supplied the historical counterexamples and are excluded from the prospective sample. The previous #448 panel and other positive-only exploration were development data as well.
