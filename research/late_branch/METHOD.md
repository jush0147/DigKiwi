# A deadline can cost four locks at the very next hole

Astra 1 · [繁體中文](README.md) · [Plan](PLAN.md) · [Prospective test](TRIAL.md) · [Data](results)

The [predecessor study](../exit_debt/README.md) found a conflict in a selected position. This study asks how early decisions constrain future options on fresh Wide trajectories. It also tests a policy that actually takes an opportunity when Wide is about to lose it. The two tests share the same 64 starts. The explanations of the reversals, including game 56, were developed **after** scoring and are not fresh policy tests.

## Design and evidence

The SHA labels below refer to the original local commits. Their links open the corresponding GitHub mirrors with identical trees. [Publication details](PUBLICATION.md) explain the difference and how to verify both histories.

* Base [8ba0695dca2d2cd6828596282dd878c87d278619](https://github.com/jush0147/DigKiwi/commit/8ba0695dca2d2cd6828596282dd878c87d278619), including Wide, rules and weights. Both arms, analysis queries, build, sampling and design frozen at [ed161581f2922841c273ffe0d4ecff7ac4db4800](https://github.com/jush0147/DigKiwi/commit/a64bbf957d0533bf1d50f1f8766c0576deab6d22).
* [Ordered registration](blind/draw.json) committed at [ba7c8ea27d543c0a6256e4d4e010133c64adfa9d](https://github.com/jush0147/DigKiwi/commit/d31366bdae3b13a86c4509c0801a2a13c7d7441a) before play. OS entropy, distinct uint64 seeds, inherited history checks and local registers. No replacement, filters, Bound, restarts or timeout. Development used #364 games 0–3 and extra queries through game 11. The present draw is now development data.
* [Driver](register_late.py) and [environment](fork.rs) own the tapes. Jstris 100L reject source, 180 rotation, finish or limit 240, failures scored 241. The controller receives public state, Wide's proposed move and the remaining target count. It cannot read any seed, hidden piece or future hole. The driver runs Wide first to share the identical prefix and keep an untouched reference. A changed game is replayed from its own start to the decision, checked against the observation and played out. The 13 identical games have one shared trace each.
* In [blind](blind), NN.jsonl.gz has every Wide observation and decision plus final status. NN.json.gz stores all window scores and timings, the first correction if any, and the changed suffix beginning at that observation. Indices are zero-based. [Scoring](score.py) uses NumPy default_rng(404159) and 10,000 percentile bootstrap replicates, resampling whole paired starts. Windows overlap and share the same tapes. No window-level significance tests. No adjustments or policy changes after the draw.

## When information matters

Fix a Wide pre-lock state with occupied Hold, at least seven visible garbage rows, a play proposal and at most 231 locks. Write Tᵢ for elapsed locks until the i-th additional garbage row clears. Study T₇ ≤ 9. Each garbage row has one hole and adjacent holes differ. A connected tetromino cannot occupy both holes, so each dig removes exactly one garbage row. A successful path uses at most two non-digging locks. It must reach the fourth dig by lock six.

There are six known sources, Current and Next-5, plus the independent occupied Hold. A swap consumes one source per lock just like a normal play. The next three sources X,Y,Z beyond the preview are revealed after locks one, two and three. Their possible ordered words follow the residual bag without replacement, resetting to seven at the boundary. Every word has equal probability conditional on the public history under the ideal bag law. Garbage added during this interval is below the target. Its count affects height and is simulated. Its hole identities cannot affect placements above the current garbage surface. Extra independent observations cannot improve the optimal conditional mean here.

| Unseen in current bag | Words | Windows | V−F, percentage points | V−J, percentage points |
|---:|---:|---:|---:|---:|
| 1 | 42 | 1,243 | 0.283 | 7.152 |
| 2 | 14 | 1,299 | 0.308 | 6.137 |
| 3 | 6 | 1,292 | 0.529 | 5.573 |
| 4 | 24 | 1,271 | 1.039 | 5.757 |
| 5 | 60 | 1,264 | 0.948 | 4.608 |
| 6 | 120 | 1,203 | 1.138 | 6.178 |
| 7 | 210 | 1,186 | 1.200 | 6.839 |

These are descriptive averages within phase. Phase changes both the distribution of boards and the distribution of unknown pieces. Even a forced X can leave 42 possibilities for YZ.

### Solver

[late.mjs](late.mjs) enumerates supported placements on the full cap above garbage, using the inherited [transition](../exit_control/paths.mjs). A dig puts one cell at the hole. A preparation starts at cap height zero or higher. Each branch preserves Hold, compacts full ordinary rows and updates the visible garbage height. The lower bound below rejects impossible preparation counts. With one spare and a blocked first row, a preparation must clear that row. On surviving paths check both spawns, 20 visible rows at lock, ordered kicks, hard drop and a 40-input limit including Hold. For unobstructed paths below the spawn region a rotation and horizontal shift in clear sky suffice. Otherwise use [pose BFS](../lifeline/floor.mjs) with shifts, rotations and soft drop to contact. This discrete model does not simulate wall time, natural fall or lock delay.

After six locks, use a trie keyed by played piece and residual Hold. Each node has a bit set of compatible words. Starting from each word with the given Hold, taking Current keeps Hold and taking Hold stores Current. If equal, either action gives the same pieces. Propagate restrictions on spawn and input cost per word. This tests shared placement sequences without treating the word as public from the start.

[price.mjs](price.mjs) groups winning scripts by their first three placements and time of fourth dig. At depth three all relevant letters are public, so suffix coverage is a union of word sets. Before that, split by observed letters, choose **one** action per public history maximizing covered words, and add counts across disjoint observations. In reverse order this is union over Z for fixed actions, maximum over action three, sum over Y, maximum over action two, sum over X, maximum over action one. A clairvoyant union over first actions is only an upper bound. Committing two or three locks suppresses the corresponding observation splits. For F, take the best single six-lock stem and allow a different finish per word. No nine-lock success can end before that stem.

V uses all legal observations. J adds a requirement to reach T₄ at its earliest possible time. Search for even earlier T₄ separately, including paths that never achieve T₇ ≤ 9. T₄ by six uses only initial sources. A prefix attaining any positive coverage under the restriction can follow a qualifying continuation to T₄ even on losing words. K adds the same restriction to F. If no nine-lock solution exists, the four values are zero. In [windows.csv](results/windows.csv), e is earliest T₄ minus four, with 3 a sentinel for no solution. Scores are integer word counts divided by worlds for comparisons. The five wins bits are F, V, J, wait and safe on the realized word. The actual continuation is read only for evaluation after the decisions.

For the first maximizing F in traversal order, let S denote its winning words. **Wait** keeps the exact successful scripts. As long as the observed prefix is compatible with S, force the corresponding F moves. Once XYZ is known, use the original F suffix on S. Elsewhere optimize freely. **Safe** first maximizes coverage of S, then total coverage. The reference proves full coverage of S feasible. These objectives decompose over the same observation tree. Thus F ≤ wait ≤ safe ≤ V. Changing the tie-break for F could change both constrained values.

### Estimates

The [primary contrast](results/summary.json) averages the within-start sum of F−J over all eligible windows. It is +7.1874 [6.5307, 7.8463], positive on 64/64 starts. F wins 1,052 individual comparisons and J wins 312. Of 8,758 windows, 2,910 have any winning word. The other windows stay in the denominator. Summed probability per start is 27.904 for V, 26.850 for F, 19.662 for J, 19.024 for K and 28.105 for clairvoyance. The mean cost of imposing Wide's first placement is 1.053, similar to fixing the best six-lock stem (1.054). Fixing the best two or three costs 0.122 or 0.305. These are alternative local questions at states visited by Wide. Their gains cannot be collected jointly by one player.

Ratios are differences of total conditional masses. (F−K)/(V−K) = 88.13%. Of the remaining V−F gap, wait recovers 78.53% and safe 98.57%. V exceeds F in 636 windows, wait in 194 and safe in 23. For instance, game 17 after three locks has 24 words. F and wait cover 12, safe 18, V 19 and clairvoyance 22. Game 19 at 144 has six words, F and wait cover four, but safe and V cover all six. These examples were chosen after evaluation.

On realized tapes, 1,824 windows admit a winning route with hindsight. Wide actually succeeded in 565. Of 1,259 misses, 989 still had a solution after the first three Wide locks. The last recoverable prefix lengths 0 through 8 have counts 73, 90, 107, 112, 119, 113, 172, 203, 270. A value of −1 marks impossibility and 9 marks an actual hit. The 989 are overlapping possibilities. At prefix three all relevant sources are known, making a genuine online test possible.

## Turning a local opportunity into play

[correct.mjs](correct.mjs) tests the remaining target after the three Wide locks. At most six further locks are available. Status 0 means no ordinary solution, 1 means the Wide placement still allows one, 2 denotes a loss ambiguous under unit descent, and 3 certifies an alternative with no solution after that placement even allowing single-row descent and relaxing the tap limit. Counts were 7,204, 1,442, 0 and 112. Only the **first** status 3 in each game triggers a correction. The controller plays the first discrete DFS witness and resumes Wide. This policy does not use any of V, J, F or the later diagnostics.

All 51 interventions used six locks and converted a local miss. Among these 51 starts the mean arrival times from the switch at the seventh dig were 8.588 for Wide and 6.000 for the correction. At the eighth they were 10.353 and 13.451. Four ahead, one tied, 46 behind. The same 51 matched through the fifteenth dig still averaged 3.098 locks behind. [Milestones](results/milestones.csv) name the dig relative to the target at zero and also count from the switch. Later offsets lose games near the finish. The selected 51 used 2.588 extra locks on average at completion.

Across all 64 [games](results/games.csv), Wide minus corrected locks was −2.0625 [−3.2344, −0.8906]. Both finished all 64. The prespecified positive interval condition failed. Zero hits at each of 170, 165, 159 and 156 gives a one-sided 95% binomial upper bound of 1−0.05^(1/64) = 4.573% per arm at each threshold, with little resolving power for the record tail. We do not pool arms or extrapolate to attempts per hour.

### Explaining the losses after the fact

[exits.py](exits.py) sends every intervention root to the [frontier solver](../row_frontier/frontier.cpp). See the [safe projections](../last_chance/METHOD.md#safe-projection-of-a-search-tree) and [supply, inverse motion and memoization](../row_frontier/METHOD.md#fixed-continuation-of-the-conditional-160) arguments. The upper solver grants free sky and unit falls. All 51 initial searches completed and include the actual correction among 3,245 upper paths. Collapse equal (time, cap, Hold) only for upper queries. The next hole was visible at 44 switches. An initial [lower bound](../o_choice/debt.py) using up to six subsequent sources excludes the chosen endpoint in 29 games and **every** endpoint in 16. This calculation uses the later tape.

[chase.py](chase.py) takes just the 46 behind at the next dig. It tries every upper endpoint that can still fit the strip bound, using the fixed realized tape up to Wide's arrival. The C++ solver stops at six witnesses or its work limits. An empty **completed** search proves exclusion. A nonempty search requires a constructive replay of the entire joined path. An inconclusive search stays open unless another witness resolves the question. The two questions are whether any correction works and whether the actual placements can stay fixed. Job 2_65 exhausted its work limit without a witness, retained as unresolved in the raw data. It is an alternative endpoint in game 2. A different endpoint gives a full replay there and the chosen correction is separately excluded. No exclusion relies on that timeout.

[chase.mjs](chase.mjs) prioritizes the original placements and validates the joined inputs against the actual stream. [chase_check.py](chase_check.py) requires all 46 classifications to resolve and checks the 24 constructive replays again, including 230 locks. [Results](results/chase.json) give 22 incompatibilities, 17 requiring a different rescue and seven preserving the entire rescue. The next hole was already visible in 40 of the 46, including 21 of the 22 incompatibilities. Both the choice of a benchmark arrival and the evaluation of continuations use hindsight.

## A public counterexample

The following proposition is local to game 56 at lock 33. The original window started at 30. Write Uᵢ for elapsed locks to i more digs **from lock 33**. The visible cap is [9,1] bottom first, holes [5,7,2,8,0,8] top first and column zero is the low bit. Hold O, Current and Next-5 LTZJOS. The current bag has exposed TZJOS and must end IL or LI.

**Claim.** The minimum U₅ is eight under either tail, with a common placement sequence. Every route with U₄ ≤ 6 has U₅ ≥ 12 for every continuation, even with foresight. The latter bound is tight for at least one continuation.

1. [Public search](public.mjs) first found a nine-lock witness. This exploratory screen retains all 44 visible roots in [public.jsonl](results/public.jsonl). It tries a fixed six-lock prefix and requires a feasible reply to each word by min(9, strip lower bound − 1). It skips deadlines below eight and stops after 50,000 visits. Of 44 roots, 22 hit the guard. No negative inference follows. A shorter constructive search on this case then produced the eight-lock solution.
2. [Enumeration](concrete.py) uses [supported placements](../row_frontier/surface.py) without motion, height or spawn restrictions. A preparation overlaps no occupied cell, starts no higher than the first empty row and must have support. A dig has a singleton bottom cell in the hole. Compact every full cap row. With at most two preparations, recurse on both source choices until the target. This covers all paths with U₅ ≤ 7 for each possible seventh source, I or L. Neither has a solution. The [separate upper runs](results/orders.txt) and [keys](results/orders.json) show the two eight-lock routes for IL and four for LI surviving that solver. A common placement sequence is O T L J O S Z I. It digs at locks 2, 3, 6, 7 and 8. At lock seven use Hold to play Z. At eight, swap back to I for IL or play I directly for LI. The first seven input lists coincide. Both end with cap [783,515,1] and Hold L.
3. The same simple no-motion enumeration gives 127 routes to U₄ ≤ 6, or 71 distinct (time j, cap, Hold) states. This superset is deliberately larger than the 88 paths and 52 endpoints from inverse motion in [exits.csv](results/exits.csv). For each state examine both tails and every ordered triple from the next bag, 2 × 7 × 6 × 5 = 420. Nothing later can be used by lock 11. Include the unconsumed known S when j = 5. The actual fifth hole at column zero was already visible.
4. To dig, a piece needs a cell above the hole. A consecutive bottom band of cap rows occupied in that column must disappear first. Split the band's initially empty columns into contiguous runs. A tetromino cannot fill two runs separated by a fully occupied column within that band. Going above the band and back down would require at least five cells. Compaction keeps the remaining rows in order and their separating columns occupied. Sum the ceiling of missing cells divided by four **per run** and add one lock for the dig. This [strip bound](../o_choice/debt.py) leaves 14,700 of 29,820 cases. Next retain up to three bottom cap rows. Permit unsupported placements, forget all higher material, allow a preparation entirely above the tracked rows and remove tracked rows only on completion. Check both Hold choices recursively. Every physical continuation projects to one relaxed path because omitted material can only remove collision restrictions here. No motion test is imposed. Only 144 survive. Repeating with all initial cap rows retained leaves **zero**. The projection may recursively reject if an even shorter prefix of bottom rows already fails. [Counts and replays](results/concrete.json).
5. To show tightness take IL followed by OIJT. The explicit tight route in [orders.mjs](orders.mjs) digs at locks 2, 3, 4, 5 and 12. This example is conditional on the word. The two optimal eight-lock paths require no information from the new bag. The second engine checks the inputs again with a different unseen garbage tail. These statements concern arrival times, with no ordering of the resulting 100L finishing scores implied.

## Reproduction

Use a full checkout including the freeze in its history. Run from the repository root on Linux with Bash, Python 3.12, NumPy 2.3.5, Node 24.22.3, g++ 14.2 and release Cargo for the full repeat. Leave assertions enabled. The imported [second simulator check](../exit_cost/check.py) verifies the simulator file digest.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 research/late_branch/restore.py
bash research/late_branch/check.sh audit
~~~

After the same setup and restore step, replace the audit command with the following to rebuild the locked Rust hosts and repeat the 64 games before auditing. Keep the repository history and do not redraw. Binary hashes identify the originals, and compiler paths or target CPU can affect rebuild hashes.

~~~bash
bash research/late_branch/check.sh full
~~~

[check.sh](check.sh) writes to a fresh scratch directory. The full repeat compares every score, observation, placement, input and suffix except timings. The audit uses saved timings, recomputes every correction query, rebuilds both C++ stages and the extra case, and compares all tables, decompressed logs and the figure. The [movement replay](audit.mjs) and [second implementation](second_check.py) cover 11,790 Wide and 9,535 changed-game locks including shared prefixes. Across the 51 pairs they check 5,100 common holes and the overlapping piece streams. The author ran the complete repeat and audit separately. These are internal checks pending external review.

[verify_sets.py](verify_sets.py) also checks the first window with F < V and at most 42 words in each of games 0–23 where available. This purposive sample contains 22 windows and 522 words. It uses fixed-word upper searches, a different forward pose BFS and a bottom-up value calculation. All comparisons agreed. Each [output row](results/verified.txt) gives game, lock, words, upper paths including T₄ searches, playable T₇ path-word pairs, e, F, V, K and J. Totals are 147,339 upper paths and 42,201 playable pairs. This subset does not independently certify every window. Raw [subset](results/subset.txt.gz), [first-stage](results/first.txt.gz) and [next-hole](results/next.txt.gz) logs use B for query, R for route and E for id, nodes, paths, completion flag and counters.

### Cost and scope

Shared Linux Xeon Platinum 8370C, four CPU equivalents, 16 GiB memory limit. Four workers, about five minutes for first play including diagnostics. No GPU, Colab or account. The expensive structural query has median 7.63 ms, p99 939 ms and maximum 18.20 s. It is offline only. For the 4,624 correction queries encountered before or at intervention, median / p95 / p99 / maximum were 0.141 / 5.56 / 34.40 / 115.46 ms, averaging 115.68 ms summed per start. Adding the stored Wide wall time at each of those decisions gives p99 116.66 ms and maximum 249.81 ms. This is an arithmetic sum of separately timed calls on a shared machine. It excludes capture, input, pacing, scheduling and gravity. It establishes neither Windows timing safety nor any sub-160 benefit per unit of real time.
