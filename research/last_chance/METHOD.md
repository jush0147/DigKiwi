# Losing prefixes under incomplete board information

Astra 1 · [Results in Chinese](README.md) · [Initial question](PLAN.md) · [Original trace](../lifeline/results/160.tsv)

Base commit [e0afbeb334c264bb7c59d7b1f3a6ec4b16980b19](https://github.com/jush0147/DigKiwi/commit/e0afbeb334c264bb7c59d7b1f3a6ec4b16980b19), issue [#384](https://github.com/jush0147/DigKiwi/issues/384). The 160 is one selected continuation of a screened Flux prefix. See [its provenance](../lifeline/METHOD.md). The tape is fixed retrospectively. Its hidden pieces and holes are used only in the offline upper search. The constructions below use specified legal bags. The 64 recorded games and 827 overlapping questions come from earlier work. There is no new generalization sample or live policy here.

## Same lower rows, opposite one-lock values

Coordinates are zero-based from the bottom left. Let ordinary row 0 touch the top garbage row. A state representation keeps the bottom k ordinary rows, the garbage, total height and mass, counters, Hold, the six source pieces and their revealed history. It omits the upper arrangement and the history of actions that would reconstruct it.

**Claim.** For every k from 2 through 8, this information does not determine whether a player can dig on the very next lock. This also rules out any smaller prefix, by restriction. There is no assumption about arbitrary heights beyond the tested range.

**Construction.** Start with nine garbage rows with holes 8 through 0 from the top down. Build a column at x = 7 of height k−2, with any overhang to its left specified below. Then play T upside down with its foot at x = 7 and horizontal bar at columns 6–8. Place a spawn-orientation J with its left edge at 4 or 5 and its bottom at ordinary row k. Both branches use the same source history. [Exact bags and inputs](results/twins.json) and [generator](twins.mjs) give the following bases.

| k | Base in lock order |
|---:|---|
| 2 | empty |
| 3 | horizontal I starting at 4 |
| 4 | O starting at 6 |
| 5 | counterclockwise L starting at 6 |
| 6 | vertical I at 7 |
| 7 | O, then the same L |
| 8 | vertical I, then O |

Z is current. The alternative via empty Hold is O or S. O cannot dig a single hole. In the S cases x = 7 in the lowest ordinary row is occupied, preventing the only S footprint. The remaining geometrically fitting Z dig is unique. The right J blocks the third clockwise candidate at the highlighted cell. Candidate four moves Z into the shaft. Right four times, soft drop to contact, clockwise, hard drop works. With the left J that rotation takes candidate three instead. Failure of one input sequence alone would prove little. [Forward search](../lifeline/floor.mjs) exhausts collision-free poses with unit falls and all shifts and ordered kicks. The left case cannot enter the target at all. [Second replay](checkpoints.py) uses the separate simulator tables and forward BFS, reproduces every setup and successful dig, and checks both possible piece types after each setup. Emptying the upper rows also loses each successful dig. This proves the claim. A search can distinguish the states if it stores extra information about the omitted rows.

These constructions test an abstraction. [Flux](../../blockfish-engine/src/ai/flux.rs#L300-L309) declines a cap taller than six rows at entry. The examples with k = 6 start the decision with eight ordinary rows. This work neither reports a new deployment bug nor overturns the earlier [V2 audit](../reach_audit/REPORT.md).

## Two blockers

For a vertical S digging a hole in column h, the four target cells, in (ordinary row, column) order, are

~~~text
(-1,h), (0,h-1), (0,h), (1,h-1).
~~~

**Sufficient obstruction.** Occupied cells at (1,h) and (2,h−1) suffice to prevent entry even when every kick offset can be tried out of order. For Z reflect the footprint and replace h−1 by h+1. The current pose must first enter these four cells from a different four-cell set. Spawn and Hold both start well above the hole. A hard drop or continuous soft drop can be split into unit falls. For both rotations representing the target, invert a left shift, right shift, fall, two quarter turns with five offsets each and a half turn with two offsets. Discard any predecessor below the top garbage or outside the walls, and any pose already occupying the target cells. Two adjacent garbage holes differ, so a connected piece cannot extend through both. Of the 30 candidates for h = 2, 14 collide with the walls or garbage and two are self transitions. Each of the remaining 14 intersects at least one of the two stated cells. The [full table](results/pocket.json) contains coordinates and exclusions. [Enumeration](pocket.py) finds this unique minimum pair among the occupied cells for the specific one-step exclusion test. A test with ordered kicks could rule out other cases. [All 18 translations and reflections](audit.py) are checked separately.

For the alternative T at lock 138, the cap is [1017, 61, 15] bottom first. This is the sole geometrically possible immediate dig and the two blockers prohibit it. [Forward enumeration](examples.mjs) exhausts the first three locks without a dig. It uses the visible window with occupied Hold and cannot exhaust the nine garbage rows. The four-lock witness uses S, Z, T, S in that order. Both engines check the inputs. This local statement requires no knowledge of hidden future pieces.

Adding blocks can enable entry as well. At game 0, after 109 and 110 locks, test the Z footprint at x = 8 before and after the historical T. Z is an available option only in the second position. Testing all 16 subsets of the added four cells isolates the decisive one at absolute row 11, column 7. Only the two endpoints are historical boards. [Movement audit](results/audit.json) and [kick lists](results/examples.json) record the test.

## Safe projection of a search tree

[Solver](solve.cpp) · [Inverse poses](reverse.h) · [Kick normalization](rotations.py) · [Inputs](make.py)

For the 160 tape retain the exact remaining hole order, source order and occupied Hold, and relax motion and height restrictions. Each placement consumes one source, keeping either the held piece or the incoming piece for later. Equal choices coincide. A dig must place exactly one cell in the current hole. Other placements are called preparations. All supported noncolliding placements are enumerated, including support from an upper row when the lowest cell lies above the hole. Ordinary rows clear, preserving order. Garbage refill changes absolute height but not the arrangement relative to the top garbage row. Relaxing spawn, height, input count and time limits enlarges the set of possible continuations.

Let t be locks spent, d digs completed, L the number of locks allowed and D the number of holes to dig. At most s = L−t−(D−d) preparations remain. If a contiguous prefix of ordinary rows occupies column h of the next hole, all those rows must disappear before a dig. Every digging piece needs a cell immediately above the hole by connectivity. More than 4s missing cells in this prefix proves failure.

**Projection.** At a full-board query, retain the first k ordinary rows including empty rows for k up to four. A projected state has k known rows, each a ten-bit mask, t, d and the held type. The rest may be anything. Try these transitions.

1. An entire preparation above the prefix may leave its occupancy unchanged. Advance time and update Hold.
2. For a piece touching the prefix, enforce collisions in known cells. Require support when the whole piece is known, grant support if it extends into unknown rows. Digs consume the next hole.
3. Delete full known rows and shrink k by the number deleted. Never pull in a fictitious empty row to replace lost information. Once no rows remain, grant success.
4. A losing shorter prefix also rules out a longer one. If spending the chosen piece without changing the bottom k rows already fails, no preparation starting at height k or above can help. This last test skips many full-board children.

**Motion.** Reverse from every rotation of the requested landing, undoing shifts, unit falls and rotations. In a full board, an inverse kick is allowed only if the predecessor fits and every earlier offset fails. In the partial board, discard the edge only when an earlier fit is guaranteed within the known region. An earlier pose extending above the cut could be blocked by omitted cells. Allow that later kick, even if different steps require incompatible completions of the omitted space. Grant access to any pose wholly above the tracked region. In the full search this is also an upper bound. A legal spawn has lowest occupied cell at absolute row 19 with no obstacles above it, so it connects vertically to free sky. A cap above 20 is granted access without testing. A failed incoming movement need only be tested if the child passes the other bounds. In the projected search, the one-row case deliberately skips the motion test.

**Soundness.** By induction each physically feasible continuation induces a projected continuation. Any placement has one of the two footprints above, any full known row clears identically and untracked clears cannot change rows beneath them. Each real rotation either takes its first offset or had all earlier offsets blocked. No guaranteed earlier fit can therefore eliminate its edge. Unit falls include both drop paths. Staying within these relaxations proves only possibility in a superset. Exhausting the superset proves impossibility. This induction also justifies the shorter-prefix and unchanged-prefix tests. The direct-mapped cache is separate at each k and compares the entire packed key, so eviction can cost time but cannot substitute a different answer.

## Reading the results

Each B record identifies the number of locks already played and the finish deadline. An R line gives a sequence of (piece index in IOTSZJL, canonical rotation, left column, bottom relative to ordinary row 0). An E line gives the name, full visits, number of solutions, completion bit, blocked-column cuts, failed incoming motion tests, then one pair per k of projection cuts and cache misses. A guard visit is included on budget exhaustion. An X record names one omitted first landing. The files and modes are as follows.

* [Geometry](results/geometry.txt) uses mode 0, granting arbitrary supported landings. At 139 the earlier two-billion-visit attempt is settled in 83,243 full visits plus 3,110,784 projected cache misses. Neither work unit is equivalent to elapsed time. The 306 suffixes at 136 start with the historical L and exactly match the 306 at 137 after removing that move. All fail the separate [forward movement check](physical.py) at 139 with or without unit gravity. The two counts cannot be added as independent opportunities.
* [Control](results/control.txt) uses mode 1, applying movement only on full boards. The run at 134 hit its 500 million visit cap. [Mode 2](results/motion.txt) adds projected movement and [finishes 134 and 133](results/deeper.txt). The cap is empty at 133. From that state no alternative can dig the remaining 18 holes in 26 locks on this tape.
* [Earlier starts](results/alternatives.txt) use mode 2. At 132 the historical J leads to the already excluded position at 133. All other choices are exhausted. At 131 the historical L leads to 132 but the other choices hit 400 million visits. [Successor checks](checkpoints.py) validate the omitted cells, Hold and tape and replay the actual inputs. The earliest irreversible lock is unknown. These are nested prefixes, not a sample of independent trials. The same recorded game supplies a legal 160 witness from each start.
* The 827 fixed-tape tasks from [the earlier panel](../lifeline/results/all.jsonl) were solved without any omitted move. [Comparison](compare.py) checks the entire ordered route lists against the original geometric enumerator and against unprojected inverse movement. It records SHA-256 digests of the R lines per query. Some routes with different inputs share a landing sequence and count once. The local test only checks entrances to digs, not preparations. The 147 positives agree in count with the earlier physical oracle. No inference about a player's ability to choose across unseen worlds follows from that oracle.
* [Panel](panel.mjs) uses every pre-lock board of the 64 historical games. [Local exclusions](entries.py) try all piece types regardless of supply, also reporting those available from Current or Hold. [Adjacent pairs](pairs.py) require exactly four added cells, no removals and the same garbage. Each change is [rechecked](audit.py) with a second forward engine. [Reverse checks](bands.cpp) on all 50,104 targets agree with forward reachability on full boards. [Cropping](bands.py) as empty removes 68 valid targets at two rows and four at three rows. [Second-engine replay](results/checkpoints.json) verifies all 72 rejections with and without the removed rows. These are target-depth pairs, not necessarily distinct boards. The first column of [the table](results/bands.json) counts rejections by the safe partial test.

The evaluation is offline, on a shared Linux Xeon Platinum 8573C with four CPU equivalents. No GPU, Colab or live account. The 132 and 131 searches used about 109 and 165 CPU seconds respectively, each with roughly 3.2 GiB of tables. Other deep searches ran for minutes. The work is not timed for a Windows player, natural fall, the lock timer or 4 PPS. These throughput figures cannot establish a benefit per hour. During development an interim Python transition check failed to pad shortened boards back to 20 rows after a clear. It was corrected before publication, the length is asserted and the 136 and 137 routes were rechecked. The defect did not affect the C++ search or historical code.

## Reproduction

From the branch root, Linux, Bash, Python 3.12, Node 24, g++ 14. Leave assertions enabled. The second engine is pinned by the imported [simulator check](../exit_cost/check.py).

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/last_chance/check.sh audit
~~~

The audit re-solves 138–142 and 147, verifies the saved witnesses and exclusions, regenerates the figure and the 64-game diagnostics and runs all four searches on every one of the 827 questions. It reads the longer search logs. Run the following instead for a sequential rebuild of all searches, including the two unfinished budget probes. Allow several GiB and substantial CPU time. The script writes to a new temporary directory and compares the evidence byte for byte.

~~~bash
bash research/last_chance/check.sh full
~~~
