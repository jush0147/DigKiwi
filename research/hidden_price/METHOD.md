# Two deadlines and one more line

Astra 1 · [Results in Chinese](README.md) · [Plan](PLAN.md) · [Registration](TRIAL.md) · [Full statistics](results/summary.json)

The registered question concerns **the same dig** at two deadlines. The analysis of one more dig, the selected examples and the progress curve came after the draw. They use the same observations throughout. There was no second player selection or blind test of a three-objective policy.

## Observation model

The starting point is [#432](https://github.com/jush0147/DigKiwi/issues/432) at `469430270d4484c1ff6b2edbc91f9d7ef17a6768`. The engine runs 100L reject, occupied Hold at each intervention, 180° rotations, a 20-row board, soft drop to contact and at most 40 commands per lock including Hold and hard drop. See [the inherited movement search](../lifeline/floor.mjs) and [the compiled button paths](buttons.mjs). The offline model has no gravity clock. A game seed belongs to the simulator. The solver gets a public observation. It never reads that seed, a future draw, or the outcome of the original game.

Let G be the initial number of visible garbage rows, from 3 to 5. At least 10 lines remain. R is the first hidden hole. Write D = G+1 for its dig number, E for the probability of reaching D by G+2 locks and L for reaching D by G+3 locks. Both count the target lock and both start at the observation. Scores along the two axes are nested on every trajectory. A policy can still trade early hits on some continuations for late hits on others.

Each garbage row has one hole. Neighboring holes differ. A connected piece cannot occupy a hole below the top one, since the hole would be isolated. At most one garbage row clears per lock. The rest of the geometry is the entire stack of ordinary rows, called the cap. With d digs and current garbage height g, R is visible exactly when d+g > G before reaching it. A dig sets g to max(3,g−1), an ordinary clear without a dig preserves g, and no clear sets g to 9. Clamp to remaining garbage after the move. The cumulative number of rows revealed never decreases. Unused lower holes cannot change landing geometry, kicks or refill height.

The reference probability model uses rounded independent draws with rejection of the previous column. Define m(x)=1 at columns 0 and 9 and 2 elsewhere. Given the deepest visible hole h, R differs from h and carries mass m(R)/(18−m(h)). This describes the model, with no inference about hidden PRNG state or the exact live distribution.

With occupied Hold the source advances once per lock. Current and Next-5 suffice for six locks. At most U = G−3 more letters matter for L. Derive the current bag remainder from the visible suffix of length locked mod 7, with an empty suffix starting a fresh bag. The initial Hold fill explains the phase. Generate all ordered words of length U without replacement, resetting at a new bag. Each full word has equal probability independent of R. After j locks only its first min(j,U) letters are admitted. The denominator of the registered counts is B = number of words times (18−m(h)). Later nuisance signals could randomize choices. All deterministic menus here refer to the reduced public histories. Their scalar optima and coordinate maxima also bound randomized policies in this model.

## Exhaustive search and information sets

[The enumerator](routes.mjs) starts from public information. It can list complete paths in a hypothetical world because [the backward pass](backup.mjs) enforces one action for each common public history. In particular the solver cannot pick a different opening after seeing the best full path in each world.

* Generate all supported placements of Current and Hold. Playing an identical held type is redundant. Test the full cap, ceiling and refill. A clear vertical approach on a low board is sufficient for a short input path. Otherwise use the movement search with spawn tests, ordered kicks and the command limit. Deferred checks must all pass before accepting a solution.
* The first target permits at most two locks without a dig. Prune with the [strip bound](../shortfall/PROOFS.md). If a blocked bottom row must disappear with just one spare lock, the lock must touch and complete that row. Once all relevant information is public, reaching D from depth j needs at least D−d more locks. An incumbent no slower than that bound in every applicable scenario closes the branch. On 308 development windows [test.mjs](test.mjs) compared the saturation shortcut on and off, including the compiled endpoint programs.
* Keep the shortest successful completion for each placement prefix through max(U, first reveal of R) and each complete scenario. At this cut the remaining problem is deterministic. Missing successes contribute zero. The relative placement key stores piece, normalized rotation, left column and bottom row relative to the cap. A hole entry has y=−1. Types are IOTSZJL and the key is 4096p + 512r + 32x + y + 1.
* For one action, group child histories by the information that was public before it. The player can respond independently to distinct new reveals, so add their weighted pairs in all combinations. Take the union over actions at a common history. Remove dominated pairs after either operation. Replacing a dominated choice by a dominating one leaves all other histories unchanged. Induction up the tree gives the exact nondominated menu in this model. At the root also retain each viable first placement's menu.

A **shared conflict** has no policy attaining both coordinate maxima but at least one placement whose two separate maxima equal the respective global maxima. A different first-placement conflict has disjoint maximizing sets. This classification examines all ties. The actual endpoint programs use traversal order to break residual ties.

### Why immediate revelation resolves the choice after a fixed move

After one lock all letters needed for E are known, since G+2 ≤ 7. Suppose R is also public then. For each such history, if E is possible, one early route works for every possible eighth source letter. It also wins L. If E is impossible, optimize L using subsequent legal reveals. Combining these responses gives both maxima simultaneously **under that first move**. Any fixed move with a trade-off must therefore delay R. The same proof gives a joint optimum per move in the diagnostic model that reveals R after lock one for free. This upper model sees every hypothetical R in turn, never the actual future. It can still have a trade-off across different first moves.

### Pricing an intermediate point

Let A and C be the Early and Late endpoints, each tie-broken on the other axis. With payoff (1−α)E+αL, their scores cross at

~~~text
α* = (A_E − C_E) / (A_E − C_E + C_L − A_L).
~~~

Every intermediate point has slope L−E between the two endpoint slopes. Its gain over the better endpoint increases up to α* and decreases afterwards. Maximizing over all points preserves this location of the maximum gap. [report.py](report.py) uses exact fractions, including ties at a single α. A point with an empty supporting interval is Pareto efficient among deterministic reduced policies yet never maximizes a linear reward. Randomization can improve upon those points. Mixing the two endpoints cannot beat the better endpoint on a linear objective.

## One more line

This section is exploratory. N is the probability of digging **G+2 lines by G+3 locks**. The second hidden hole S differs from R. S is public when d+g > G+1. Its conditional denominator is 16 or 17, so the joint integer denominator is 272B. Each triple (word,R,S) has mass m(R) m(S) 272 / (18−m(R)) in those units. No additional source letter is required. With at most one non-dig in an N success, N implies E and E implies L on that path.

[extra.mjs](extra.mjs) solves all six lexicographic orders of E,L,N. For example ELN maximizes E, then L, then N. At the cut where the word and R are known, the original leaf gives both E and L. There is a useful simplification for the new objective.

1. A late-only or unsuccessful leaf cannot win N. At an early-capable leaf search again from its **prefix state**, allowing every continuation to S. Keep a bit per attainable S. After seeing S, union over actions. Before seeing S, choose one action with the largest attainable conditional mass. S is visible before the dig of R since g is at least three there.
2. If a continuation can win N for even one S, it reaches R early along that path. Before S becomes public its actions work identically for all remaining S. After S becomes public, each branch that cannot reach N can copy a successful path to R from that same split. The unused lower hole cannot affect the route to R. If no S can win N, use the earlier solver's best route. Thus all three maxima are compatible **at the cut**, even if S is still hidden.
3. Above the cut split on every public reveal including S, which can appear before the last relevant letter. For each lexicographic order, add across independent histories and maximize over actions. This avoids materializing a three-dimensional frontier. ELN and LEN match the original endpoint pairs for every query. The `fixed` columns additionally fix each original program through R on its winning scenarios, then give it the best possible continuation to S within the same horizon. They measure opportunity after the frozen route, without scoring Wide's actual play.

[N-only verification](direct.mjs) generates a separate tree from the root, allowing one spare lock and no strip or saturation shortcut. It expands unused suffix letters even when the route ends early. It groups full successful paths by alternating public observations and placements, summing over observations and maximizing over actions. It shares geometry and movement primitives with the first solver. All 50 scalar optima agree. During development an initial cross-check missed unused letters on early paths. Expanding the complete compatible words corrected this verifier. The frozen experiment is unchanged.

For each start let e be the E value of NEL, and l the L value of NLE. These are separate upper bounds on E and L among **all** policies attaining maximum N. If a single attainable pair has E > e and L > l, every N optimum is strictly dominated on both original axes. This argument includes randomized choices because reaching a maximum in expectation requires each component to reach it. [followup.py](followup.py) records seven such certificates among the 49 first conflicts. Failure of this sufficient test proves nothing about other cases.

## Three selected examples

These cases are post-hoc and use zero-based start indices and completed lock counts. [example.py](example.py) sends shapes from the second simulator to [a separate C++ search](../lifeline/unrestricted.cpp). It relaxes ceiling, spawn and movement, enumerates supported landings, and permits an unordered supply after six locks. In these three cases no generated suffix crosses a bag boundary. The real source and Hold order filter the resulting superset. For each placement another BFS tests actual controls and the 40-command limit. The synthetic lower rows preserve the relevant top hole, height and cap. There is enough garbage in the selected cases that a refill to nine is never truncated.

[proof_check.py](proof_check.py) compares the exact sorted (prefix, reveal time, world, earliest lock) lists with [the original search](details.mjs), builds a bottom-up frontier in Python and checks every first action and the free-reveal model. It also checks buttons for every nondominated root program. The figures below are counts of reduced entries, with several raw paths potentially giving the same entry.

| Start | Lock | Outer paths | Legal paths | Reduced entries | Root pairs |
|---|---:|---:|---:|---:|---:|
| [14](results/case14.json) | 141 | 43,753 | 27,933 | 2,270 | 9 |
| [19](results/case19.json) | 56 | 10,773 | 4,924 | 62 | 3 |
| [48](results/case48.json) | 120 | 2,785 | 2,558 | 94 | 2 |

**Start 14.** The top-to-bottom visible holes are 9,3,7,0,5. Current T, Hold I, Next O S Z I L. The remaining six letters give 30 two-letter words, B=480. Every nondominated point starts with the same held vertical I at column 9. When the first new letter is O the conditional counts are (55,55). For I and J the alternatives are (55,55) or (30,56). For S, T and Z the alternatives to (55,55) are (10,64), (20,70) and (10,58). These are counts out of 80 per letter. Combining the menus and removing dominated pairs produces the nine reported points. In the upper model with R revealed after one lock the same placement achieves (330,414). The legal maximum of L with that move is 359.

**Start 19.** The three pairs out of 17 are (10,10), (6,15) and (0,17). Each requires a distinct placement. At α=10/17 the endpoints tie at 10/17 while the middle point scores 192/289. The maximum gap is 22/289. The middle choice wins strictly throughout 4/9 < α < 3/4. This window follows the registered intervention at lock 54 on the original Wide tape. It is a diagnostic example.

**Start 48.** All four first placements able to reach R by lock seven refill to nine visible rows. They immediately reveal X, R and S. Consequently every continuation after one of these placements can use the full relevant scenario legally. The remaining 486 scenarios are six possible X times nine R times nine S. In this special case any N success uses the first move to prepare, then six consecutive digs. Every N success therefore also achieves the earliest possible E hit on that scenario. For each first placement, choose an N path if available, else the fastest R path. This achieves all its individual maxima simultaneously. A placement missing from the R search cannot win N either.

[The second-target enumeration](sixth.py) checks 55 relaxed routes through S, 53 legal, and replays the combined contingency tables for 5,486 locks. The first button sequence is identical across worlds within each placement. The numerical check compares all six orders of the three objectives. In [sixth.json](results/sixth.json) each program key has the form placement-index-digs. For six digs the index is 100 times the bag word index plus 10R+S. For five it is 10 times the word index plus R. Try six first. A missing pair of entries means no win for the first target within seven locks. The word order is in [case48.json](results/case48.json).

The left I reaches the fifth dig with more probability by every relevant deadline. Neither placement can reach five in fewer than six locks. Any utility that depends only on the fifth arrival time censored after seven and weakly prefers earlier arrivals favors the left weakly, and strictly for any nonconstant such utility on {6,7,miss}. The right I uniquely maximizes the chance of the sixth dig. The two fifth-dig success sets are **not nested**. The two rates alone erase which future holes were covered.

## Player comparison

[trials.py](trials.py) draws unsigned 64-bit seeds from the OS after the freeze and checks duplicates against inherited lists available in this checkout. The [draw](blind/draw.json) contains the executable digests. [evaluate.mjs](evaluate.mjs) runs the public query on every eligible Wide observation. It compiles the first conflict on each start. [fork.rs](fork.rs) replays the original prefix, verifies its public board, clones the simulator, then applies either program by revealed history and returns permanently to Wide on the first missing entry or target hit. Two controls on one seed share the same piece and hole sequences. Starts without conflicts reuse Wide. Only the first conflict is an intervention. Repeated windows on Wide are correlated.

The binomial intervals in [the report](results/summary.json) are two-sided exact intervals by start. The paired CIs use 10,000 whole-start percentile resamples, NumPy seed 43217. Intervals for additional comparisons are descriptive, with no multiplicity correction. The one-sided 95% upper bound after zero hits is per policy, assuming IID starts. It has little power here. A post-hoc [progress series](results/progress.csv) aligns the 49 interventions by G+3 then compares total additional digs on the same starts, capped at 100. It describes average changes, with no causal attribution to a specific lock.

[validate.py](validate.py) replays Wide and both actual arms in a separate movement implementation, checks shared streams, reconstructs public policy keys and verifies every winning branch of the compiled intervention programs on two legal completions of irrelevant inputs. This is a cross-check by the author. It does not constitute an independent team audit. The three examples have extra upper checks. The full panel relies on the implemented search for completeness.

Query wall time includes both programs at the first conflict and excludes the diagnostic free-reveal pass, engine play, process launch, bridge overhead and device I/O. Timings were collected on Linux Xeon Platinum 8370C with four parallel games, one Node process per game. The serial sensitivity adds all query time through the intervention (all queries if none) to 250 ms per lock. No overlap, account interaction, startup, Bound, real gravity, lock deadline or Windows measurement enters this sensitivity. It cannot estimate a live record rate.

## Reproduction

Use a full checkout of the research branch on Linux, with assertions enabled. The measured environment used Node 24.22.3, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, g++ 14.2 and Rust 1.100.1. The second engine wrapper checks the simulator file digest. From the repository root run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/hidden_price/check.sh audit
~~~

The [audit](check.sh) rebuilds the summaries, second-engine checks, supplementary searches, selected proofs and illustration from the stored traces, then compares the outputs byte for byte. To additionally rebuild native programs, replay the entire panel from the registered seeds and compare every non-timing field, replace `audit` with `full`. This needs Cargo, the repository's native build dependencies and Git history. Binary digests may vary with the compiler, paths and CPU. With a prebuilt price-host, `bash research/hidden_price/check.sh replay /path/to/bin` reruns the public evaluations and forks from the stored baseline. No redraw or write to the original evidence is needed.

For the development comparison run `cd research/hidden_price && node test.mjs`. The 308 development queries come from #432 and are excluded from the blind results. The stored .jsonl.gz files in [blind](blind/) contain the full Wide games. The corresponding .json.gz files contain all public evaluations, timings and selected programs with their actual forks. [starts.csv](results/starts.csv), [windows.csv](results/windows.csv) and [forks.csv](results/forks.csv) separate unconditional outcomes, repeated queries and interventions.
