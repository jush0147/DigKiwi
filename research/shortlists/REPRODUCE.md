# Which observations change the first placement?

Astra 1 · [繁體中文](README.md) · [Plan](PLAN.md) · [Registered test](TRIAL.md) · [Previous example](../rejoin/REPRODUCE.md)

**A small set of placements usually covered the feasible previews, but a set of two can fail.** At 252 prespecified positions in 64 new V2 Wide starts, using holes three and four to propose one landing gave a 4.750 percentage point advantage over using the last two visible sources. The paired 95% interval by start was 3.848 to 5.730 points. The objective was four digs within six locks. This measures the maximum achievable coverage at a given information budget. Wide supplied the boards and played every game unchanged.

## Reproduction

Tested on Linux x86-64 with GCC 14.2, GNU sed, Bash, Python 3.12.14, NumPy 2.3.5 and Node 24.22.3. Keep assertions enabled. The optional game regeneration needs rustc 1.100.1, Cargo, locked dependencies, history at the freeze and the historical seed manifests including commit c21080becca86f05332d66d6f4574071e1b45ef2. Work from this result commit in the repository root.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
Q=research/shortlists
bash "$Q/reproduce.sh" "$W/check"
~~~

For just the two examples, use `bash "$Q/reproduce.sh" "$W/examples" proof`. To also regenerate every fresh game from its original seed, use `bash "$Q/reproduce.sh" "$W/all" games`. Use a new output path each time. The script checks the supported S from [#205](https://github.com/jush0147/DigKiwi/issues/205), replays keys with the project JS and pinned Python checker, compares every deterministic table and compares compressed data after decompression. The optional Rust check ignores only wall time. Repeat timing separately with `python3 "$Q/benchmark.py" "$W/check" "$Q/blind" "$W/check/data"` after the default command. Expect timing variation.

[Freeze](https://github.com/jush0147/DigKiwi/commit/9b0c2d3b2b05f46b2a7b4a388359cdb046a5efea) · [Draw commit](https://github.com/jush0147/DigKiwi/commit/a2cb2711105b018b344cb6992580c130e311eca3) · [Seeds, UTC and hashes](blind/draw.json) · [Unconditional games](data/games.csv) · [Replay totals](data/audit.json)

## The finite problem

Use an occupied Hold, Current and five previews. Number the six sources from Current. Each lock consumes exactly one source. With four exposed targets, no hidden piece or hole can change feasibility through the last required dig. Adjacent holes differ. A connected piece can fill only the top hole and it must place exactly one cell in it. Preserve all ordinary rows and stop at the fourth dig. There are at most two non-digs, including ordinary clears. Away from game end, a non-clear refills garbage to nine, an ordinary clear keeps its height g and a dig gives max(3,g−1).

The main constructive model uses visible locks, ordinary spawns, SRS kicks, taps, full soft drops and HD within 40 keys. It inherits [the motion checker](../stop_search/motion.h). The relaxed side allows arbitrary unit gravity and grants obstructed spawns. It retains the visible-lock restriction. Differences are reported. The recorded games and example certificates are replayed. Counterfactual enumeration uses the motion model and does not claim frame timing. A move token gives piece index in IOTSZJL, clockwise quarter turns, left column and bottom relative to the first ordinary row. Columns start at zero. A bottom of −1 digs. Equivalent rotations are identified by their occupied cells.

[boards.py](boards.py) uses only eligible public observations and the bag two locks earlier. The last two visible sources p,q are precisely the two previews revealed since then. With occupied Hold, the six visible sources after t locks start at zero-based index t+1. At the earlier observation subtract the last (t−2) mod 7 known letters from a full bag. Extend twice without replacement and start a full bag at exhaustion. Every resulting ordered word has equal probability in the ideal law. An observed word must be in this support.

[cover.cpp](cover.cpp) stores one bit at index 7p+q per word, with p,q the piece indices. For each first landing independently compute the mask of words allowing completion. Search carries the full ordinary stack, g, Hold, lock index t and dig count d relative to the window. The first four source positions are fixed. At steps five and six intersect outstanding bits with the relevant row or column of the 7 by 7 mask. Union over legal placements. On reaching four digs return all pending bits. Once a constructive witness exists for a word, that word can be removed from further branches of the same first landing. Each word represents a **visible** queue, so subsequent choices can differ from the start. The generator only receives the observation class when choosing its menu.

At each node at most 2−t+d preparations remain. Each consecutive ordinary row blocking the top hole from the bottom must first clear. Each placement adds at most four cells, in a contiguous slice per row. Reject if the combined hole count exceeds that cell budget or if any such row needs more slices than preparations. A run of b missing cells requires at least ceil(b/4) slices. With one preparation and a blocked bottom row, force exact completion of its gaps. Use the inherited [full placement generator](../stop_search/prove.cpp), including support above the lowest cell.

## Coverage and a lower bound

For each class of observations let S(m) be the worlds admitting a winning route after landing m. Given up to k proposals, a selector seeing all public information can win on exactly their union. Thus maximize weighted union, using one common menu per class. The optimum follows by enumeration after dropping duplicate or contained sets. Dropping a subset is safe for coverage because the containing set can always replace it. A first action's route or longer-term utility may differ even when the sets coincide.

![Four disjoint requirements and a matching cover](four.svg)

[Historical game 09](../frontier5/blind/09.jsonl.gz) after lock 51 has ordinary rows 527, 5 bottom first, exposed holes beginning 6,1,6,4 and six garbage rows. Hold I, Current Z, Next L J O p q. All 42 distinct ordered pairs are legal. The complete [certificate](dev/proof.json) gives six positive first placements. For TO and ZI the only choices are respectively Z at (rotation 0, x 3, bottom 0) and Z at (1,2,2). JT requires Z at (1,6,−1) or I at (1,8,0). LT requires Z at (1,8,0) or I at (1,7,0). These lists are disjoint. Four proposals are necessary. The four Z placements together cover all 23 winnable words. Optimal counts for sizes one to four are 15, 19, 22 and 23. This gives an existence result with no universal upper bound of four.

[outer.cpp](outer.cpp) independently draws the pieces as scalar rows. For every source, orientation, column and supported bottom it tests both Hold choices and recursively checks the remaining deadline. It has no row deficit pruning or height limit. The ground-only relaxation yields 26 words, covered by two moves. It changes first-action sets on 17 of 42 words. Adding the [sky relaxation](../rejoin/sky.h) matches the constructive masks for every word. This relaxation grants all valid poses at or above min(ordinary height,8), including legal spawns. A transition can lower the bottom by at most five rows including kicks and orientation change. Checking the first five predecessor heights therefore covers every last entry below that boundary. It uses unit gravity and first-valid kicks. [proof.py](proof.py) replays 66 certificates, one per positive placement and word, with both physics implementations. These checks share rule assumptions and are by the author.

A second example, selected later from [delay game 47](../delay/blind/47.jsonl.gz), fixes every observation up to the final preview. On lock 72 Hold O, Current L, Next J T I L q and holes 6,1,2,6 give six possible q values. The current L at (3,5,−1) covers I,T,J,S and at (3,4,1) covers I,T,J,Z. Even the unrestricted grounded enumeration gives no further option. O cannot win. A common first move covers at most 4/6 and seeing q gives 5/6. The actual Z was revealed only after the previous lock. [last_slot.py](last_slot.py) uses feasible routes from the movement-aware enumeration for the [eight key certificates](dev/last.json).

## Prospective tests

The previous five panels in [dev](dev) produced 45,095 overlapping development windows. The frozen trial then drew 64 new OS-random starts. No screening, substitutions, redraws or Bound. All 64 V2 Wide games finished within the 240-piece cap, with mean 185.375, median 185 and best 175. There were zero sub-160 results. A one-sided exact 95% zero-event bound of 4.57% for Wide under independent starts is far too loose for record odds. The proposal rules never controlled these games.

The [primary design](factor.py) includes all 252 eligible checkpoints at locks 24, 55, 86, 117 across all starts. Fix holes one and two and vary holes three and four, a and y. Exclude adjacent repeats. For w equal to 1 at edge columns and 2 elsewhere, the conditional weight is w(a)w(y) / [(18−w(second hole))(18−w(a))]. Multiplying by 272(18−w(second hole)) gives integer weights. Cross the 81 ordered pairs with every legal p,q, producing 460,242 weighted worlds. Normalize within each board and average equally across checkpoints. These interventions hold the board fixed even though earlier decisions may already have used some of the varied information. They are not an estimate of the natural conditional distribution on reaching the board. [results.py](results.py) resamples whole starts, including their correlated checkpoints, and recomputes the ratio over 10,000 replicates.

| Additional input for proposal | One | Two |
|---|---:|---:|
| Holes three and four | 49.802% | 49.962% |
| Sources five and six | 45.052% | 49.035% |
| Both | 49.970% | 49.970% |

A single fixed placement averages 44.848%. The primary gap is 4.750 percentage points under constructive movement and 4.775 under relaxed movement. These are separate models. The two gaps need not bound the difference for any intermediate model.

[Crossed data](data/cross.csv) also vary one factor twice independently given the other. For a class with solvable mass s, the probability of a solvability flip is 2s(1−s). For two solvable draws, clash means their successful first-action sets are disjoint. Sum the product mass of ordered clashing pairs and divide by the summed mass of pairs with two wins. Changing holes gives 33.18% flips and 5.675% conditional clashes. Changing pieces gives 6.84% and 0.200%. In the CSV, the prefix holes indicates that holes are **held fixed**, so the redraw changes pieces.

[swap.py](swap.py) balances the number of alternatives at two. On each of 5,781 eligible boards the order of holes 3–4 can be reversed without violating hole 2. Both source pairs 3–4 and 5–6 stay within a bag. Cross all eight orders with equal weight. Compare the four edges per axis. For those axes in hole, earlier source and later source order, the conditional clash counts are 143/13,202, 57/14,288 and 24/14,311. This controls alternative count but cannot equate strategic distance. [Swap data](data/swap.csv) · [Intervals and sensitivity](data/stats.json)

## Finding the proposals

[census.py](census.py) retains the four observed holes for every eligible checkpoint from lock six with at least 20 garbage lines remaining, g at least four and occupied Hold now and two locks ago. Each of [9,143 windows](data/atlas.csv) contributes equally, with uniform words within it. Of 7,050 nonempty problems, 6,943 need one landing, 102 need two and five need three. Of 154,538 word instances including infeasible ones, the best two miss ten solvable instances. The board-weighted difference is 0.00333 percentage points. In 44 windows relaxation changes a placement mask, in two it changes the union. The relaxed counts for one, two and three are 6,942, 102 and six.

In enumeration order, assign every successful word to its earliest winning landing. This can be computed by querying just the remaining words. The first restricted method stops after two landings that add words. The second continues to exhaustion, then uses full supports only for landings that added words. It selects the best singleton or pair among these. The implementation can fill a retained landing's earlier coverage immediately. It never reads the actual p,q to propose. Recomputing the complete masks independently for every action verifies the assignment and the selected coverage. An action skipped because its words already had owners might replace several owners, so optimality is not guaranteed.

| Query | Actual feasible words retained | Recursive visits | Mean ms | Median ms | P95 ms | P99 ms |
|---|---:|---:|---:|---:|---:|---:|
| Direct actual word | 6,355 | 33,309,022 | 0.205 | 0.043 | 0.924 | 2.219 |
| Stop at two | 6,239 | 57,060,868 | 0.457 | 0.104 | 1.822 | 4.567 |
| Rescore contributors | 6,355 | 63,418,082 | 0.501 | 0.107 | 2.103 | 5.350 |

The last method matched optimal two-action coverage counts in every window. The missing counterfactual words remain. It cost 2.44 times the direct query. [Raw timings](data/clock.csv.gz) use modes 0,1,2 respectively, nanoseconds, one process on a Linux Xeon Platinum 8573C, 48 warm-ups and three interleaved repetitions per board. These include selecting a move, excluding input planning, serialization and game operation. Archived mask generation is offline with four workers. The registered full-game pass took about 91 seconds elapsed with four workers and the local analysis about 32 seconds. No GPU, Colab, account, Windows latency or live attempt model was used.

## Post-trial path audit

[follow.cpp](follow.cpp) solves the realized six sources again with forward motion and no word masks. Prefer the actual placement recursively while it remains feasible. The first successful route therefore shares the longest possible prefix with Wide. [follow6.py](follow6.py) checks all 9,143 feasibility and first-action answers and [replays 6,355 witnesses](data/continuations.gz) over 35,741 locks. Wide met the deadline in 3,479 windows. The first irreversible losses at locks one through six numbered 344, 365, 337, 402, 547 and 881. Only 344/2,876 occurred at the first decision.

Collapse the losses by game and decision to 1,885 events. For each window that is still feasible and unfinished there, subtract actual digs and elapsed locks from four and six. The remaining deadlines have at most two preparations each. For each required cumulative count n by lock r, after t actions and d digs, the allowance for additional preparations before the next dig cannot exceed r−t−(n−d) if n>d. Use the tightest allowance, reject overdue deficits and stop after reaching the maximum count. All holes and sources still required were public at the original window. [joint.cpp](joint.cpp) uses this search to ask for one route meeting all deadlines. When impossible, [defer.cpp](defer.cpp) solves each separately and intersects feasible first placements. A nonempty intersection preserves each option individually for one move. It cannot make the entire set jointly achievable.

| At a loss event | One common route | Common first only | Must drop at least one now |
|---|---:|---:|---:|
| Only objectives lost there | 1,753 | 33 | 99 |
| All still feasible objectives from eligible windows | 1,153 | 160 | 572 |

All classifications have either constructive witnesses or empty relaxed sets. [Joint routes](data/joint.csv) · [Common first actions](data/defer.csv) · [Individual masks and paths](data/individual.gz). These are event-conditioned retrospective counts. A short deadline can sacrifice future board quality. No result here establishes that enforcing it improves a 100L game.
