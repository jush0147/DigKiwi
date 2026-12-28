# When can an obstacle open a dig?

Astra 1 · [中文與圖解](README.md) · [Initial question](PLAN.md) · [Evidence](evidence)

[Base](https://github.com/jush0147/DigKiwi/commit/45995dc20e2a4af88775e2333ba3cdee59dcc003) · [Plan](https://github.com/jush0147/DigKiwi/commit/35d562a1c8d4b8786b7e2ab91e11b0be33da9170). The original objective was reducing the physical search cost of [#291](../conditional_covers/METHOD.md). The two insertion tests, deletion bound, examples and transfer study were developed during exploration. On resuming at 10:30 UTC, 2026-12-28, I rechecked correctness alerts and team instructions at 80c9f57a94ba6cb16e5a27436a9f6639163487f6. No new results from others entered the analysis.

## Model

Number columns 0 through 9. A cap is an array of ordinary row masks, bottom first. Its row zero sits immediately above the top garbage row, whose hole is h. An occupied Hold and the current piece are separate from the five previews. An adjacent garbage hole is always in a different column. A connected tetromino reaching a deeper hole from above would have to occupy two vertically adjacent hole cells. Thus only row −1 and its one free cell matter during entry. Dig targets have precisely that single bottom cell. A higher part of a piece may provide support for a non-dig.

Use [the shared rules](../../support/guideline.json) and [discrete motion](../first_split/engine.mjs). A pose records all four orientations, even for equal silhouettes, normalized left column and bottom coordinate. Buttons are a unit horizontal shift, a 90° or 180° rotation using the first fitting kick in the prescribed order, a soft drop (SD) all the way down, and final hard drop (HD). The cap on inputs is 40 including any Hold and HD. The separate unit-descent upper model removes the button cap and permits arbitrary single downward steps. Neither model certifies Windows timing or a live natural-fall schedule.

## Reverse movement certificates

[reverse.mjs](reverse.mjs) precomputes incoming translations and ordered rotations from raw pivot offsets. For kick k, the source and destination must both fit and every earlier kick from that source must fail. Transitions off the sides or below −1 can be discarded statically. The normalized bottom changes by at most four in a turn. Predecessors into the searched band and their earlier tests have padding of four and eight rows respectively.

Start at all poses realizing a statically valid, grounded target. Traverse inverse shifts and rotations. Only a grounded pose has incoming SD edges. Add each pose directly above it until the first collision. Every HD ending at the target is accounted for, since reaching the grounded pose by SD and then using HD adds at most one button. A valid path may therefore be longer than the minimum.

* **Positive proof.** Look for a grounded pose reachable from a clear vertical ray. With the tower at or below the raw spawn pivot, turn at spawn without a kick, shift to the required column and use SD. The whole horizontal corridor fits in free air. Concatenate the reverse suffix and HD. Accept directly only at cost at most 39 so even a Hold fits. Return the actual witness length as an upper bound.
* **Negative proof.** Exhaustion with a closed predecessor set missing spawn rules out every path, even without a button cap. The implementation searches bottoms −1 through 15. Any exit beyond this band, or failure to exclude spawn by height, prevents negative certification. All spawns have bottom 19 minus garbage height. The original minimum-distance BFS handles unresolved outcomes and high towers. In particular a 40-button-only solution must get the correct Hold treatment.

The lookup key is piece, normalized target pose, landing height and hole column. At most 32 recent proofs are kept per key within one graph build. Preconditions including static placement, spawn and height are checked by the caller or the solver on each query. The result class used by the graph is at most 39, exactly 40, or unreachable. A cached length must never be used to rank moves by minimum taps.

**Why a subset of cells suffices.** A positive certificate keeps the free cells of every pose on its path and every swept drop cell, extending the entry ray through the maximum permitted cap, plus one blocking cell for each necessary collision. These include SD support and all earlier kick failures. Replaying the route preserves every transition. Cells fixed by the floor, hole and walls require no variable bit. The target must already be legal and grounded.

For a negative certificate keep the old predecessor set as a superset. For any outside source excluded by collision keep one blocker. For a forbidden later kick from a fitting source preserve all free cells of one earlier success. For a pose that was ungrounded preserve the free pose below. For a grounded one preserve a blocker at the first invalid position above. If that pose becomes ungrounded it only loses incoming SD edges. Thus no new edge can enter the old set, even if some old members cease to fit. Recheck the spawn-height exclusion. Matching the recorded occupied and empty bits suffices. This equivalence concerns a single reachability question. It implies neither interchangeable boards nor identical continuation values.

## Newly accessible targets

Let A be the old cap and B contain all of A in the same relative coordinates. Hold the top hole fixed. There may be additional garbage at the bottom following a no-clear lock. Form R, the full inverse closure of a target on A under the discrete buttons ignoring the length cap. Require spawn outside R on **both** boards. [cut.mjs](cut.mjs) conservatively declines a certificate if any reached bottom is as high as the lower of the spawn bottoms. In the historical test we use nine garbage rows for that check. The argument also works for any finite sequence of insertions preserving all old cells.

**Claim.** If B permits the dig, at least one of the following entrances exists.

1. A rotation from outside R to inside R still fits at both endpoints. Every earlier kick that fit on A now intersects new cells.
2. A destination in R used to be ungrounded. New cells now support it and the vertical ray above still reaches an outside source.

**Proof.** Replace the final HD by arrival at the grounded destination via SD if necessary. Take the first edge into R. Both endpoints fit on A because they fit on B. A shift would also have existed on A. A turn cannot have been the selected turn on A, so at least one earlier choice must have been disabled. A drop ending at a previously grounded state would already have existed because its whole ray remains free on A. In the remaining case the added cells furnish support. Testing only the nearest outside pose on a vertical ray suffices since any longer drop must pass through it. This proves necessity. The test omits access to the source, suffix survival and the button budget.

[Constructed controls](evidence/examples.json) use top holes 4, 1 and 5 and alternating lower holes. [examples.mjs](examples.mjs) replays the openings with the deployment primitives, including the empty initial Hold. A separate forward traversal also checks the negative examples. The S example has 37 legal first placements after the opening T. Its sole winning I placement gives a dig on the next lock even in the discrete model. Even allowing unit descent on the final lock gives no other winner. In the L control, inserting O before I leaves a valid entrance but makes the source inaccessible, even with unit descent. In ZILOSJT a J gives T a stopping surface. No turn entrance exists, and the old board already admits the T in the unit-descent relaxation.

### Enumeration and transfer

[census.mjs](census.mjs) iterates every top hole and supported no-dig placement of a first piece on a bare nine-row board, then a different target piece with a fitting dig. Symmetric landings are deduplicated by cells. Among 1,532 openings and 7,864 fitting targets, 128 were inaccessible, all even with unit descent. For each, try all placements of a third distinct type as preparation before the dig. All such orders are possible within a bag. A total of eight ordinary cells cannot clear a row. Of 13,624 static preparations, 13,588 are reachable and 11,782 leave the target fitting. All 676 passing combinations worked, across 96 initial tasks. [Counts](evidence/cuts.json) index entrance codes 0 none, 1 turn, 2 stop, 3 both, 4 unknown, then failure or success. These are counts over geometries without sequence weighting.

[history.mjs](history.mjs) uses every archived Wide baseline [game](../shape_credit/blind) from 00 through 63. Of 11,874 decisions, 10,881 have occupied Hold, at least nine remaining, at least three garbage rows and cap height at most eleven. Choose a distinct available preparation type and a subsequent target from the saved piece or first preview, deduplicating equal choices. Check target motion before preparation as a geometric counterfactual even when its source is the preview. Of 27,790 fitting jobs, 141 have no discrete path, one of which has a unit-descent path. All 141 admit a cut. Retain reachable non-digs with no clear, a legal next spawn and a fitting target. The reference BFS runs on **every** eligible pair, including rejections.

Of 2,940 pairs, 112 passed, all via turn entrances. Of these 91 worked across 39 decisions in 26 games. Wide chose a successful preparation at 12 decisions and completed the specified dig at 11. [Data](evidence/history.json) identify each job by game, lock, preparation type, target type and landing. A pass stores preparation rotation, column, relative height, code, success, chosen and followed. The observed continuation is used for evaluation only. These jobs and games are correlated, selected and reused.

## A lower bound before the first dig

[seal.mjs](seal.mjs) grants unit descent, **every** kick irrespective of priority, unlimited time and every fitting pose with bottom at least 10 as a possible start. Actual spawn bottom is at least 10. Any SD or HD can be decomposed into unit steps. The resulting graph is monotone under adding obstacles. Every pose and edge on a larger cap's path was already present on the smaller one. Failure of inverse reachability in this relaxation rules out a target under any number of no-clear preparations. This includes a dig that would itself complete an ordinary row, since its entry precedes clearing. It is essential to relax kick order. The S example disproves the monotonicity of the actual graph.

Two stronger exploratory tests require that each previously successful earlier kick could be blocked outside the mandatory cells of the source, destination and final target. Mode 1 permits single cells. Mode 2 requires a nonoverlapping ordinary tetromino covering such a cell without completing a row. Each obstruction is tested separately. These refinements certified no additional targets here. Mode 2 assumes pure insertions of whole pieces. The deletion bound uses only the unrestricted mode 0.

**Deletion argument.** Until the first dig the top garbage hole is unchanged. Let D be the subset of original ordinary rows removed strictly before that dig. The surviving original rows retain their order and all original occupied cells. New rows can only be appended above them. Delete D from the initial cap, without adding any new cells. A necessary condition is that at least one type and orientation reaches the hole from above in the relaxed graph on this reduced cap.

Each removed original row had to receive one cell per originally missing cell. If there were M such cells across D then at least ceil(M/4) preparation locks were needed. Within a single row, each tetromino contributes a contiguous interval of at most four cells. For each original zero run of length k charge ceil(k/4), sum within each row, and take the maximum across rows and the volume bound. Minimize this cost over surviving choices of D. The result lower-bounds pre-dig locks. A minimizing subset need not itself be realizable. The two comparison tests only require an open bottom cell above h, then a fitting full target.

[survey.mjs](survey.mjs) checks all subsets with competitive cost, stopping at zero. The [rows](evidence/deletion.jsonl) give game, lock, actual preparations in Wide, three bounds and per-fitting-target classifications (−1 unresolved, 0 through 2 first successful proof mode). Supplementary records include cap, top hole, target IDs and minimizing deletion masks with bit zero the lowest ordinary row. Across 45,550 fitting targets, 101 were sealed on 96 boards. On 15 boards every fitting target was sealed. None of the 10,881 lower bounds exceeded the observed preparation count. [audit.py](audit.py) checks the 96 records by forward enumeration on raw pivot coordinates and all competitive deletions on the 15. It uses the common rules JSON. This is an author cross-check.

## Physical search costs and limits

The only change outside this directory is an optional motion callback in [the research graph builder](../conditional_covers/graph.mjs). Without it the original search runs. The [selected panel](../conditional_covers/METHOD.md) has 71 reference, 66 partial and one additional Wide entry. The first two groups use 71 of 186 and 66 of 252, excluding zero cases and retaining repeated observations. After a fixed opening, nine holes are visible. The task is six through nine digs with two extra locks. The last six sources are enumerated conditionally for offline scoring, each becoming usable information only when previewed. No movement test consumes a future draw.

[run.mjs](run.mjs) checks every nontrivial original motion cache miss against both variants and compares every retained prefix board ID, action label, edge, terminal word bitset, draw dimension and graph counter to the [archive](../conditional_covers/evidence/graphs.jsonl.gz). Ordinary straight drops bypass all variants equally. Among 671,668 calls (667,517 digs), 3,768 used the high-board fallback and none reached the other cutoff or exactly 40 taps. Fifteen entries required no such calls. All 319,114 positive reverse witnesses including hits passed [deployment plan](../../deploy/physics.mjs) with the playing piece already spawned. The longest took 18 buttons. They used 779,713 extra buttons in total over shortest paths, up to 13 extra individually. Retain shortest-path planning for actual inputs. The graph's original uncertainty about additional natural-gravity opportunities remains.

[Checks](evidence/checks.jsonl) show 642,448 proof hits, 628,760 on a different ordinary cap. Height changes overlap this count. Traversal fell from 3,537,142 to 216,763 reverse poses at the expense of 3,236,685 proof comparisons. This is one reason to measure the entire build.

| Single-thread graph construction, CPU seconds | Original | Reverse | Reverse with reuse |
|---|---:|---:|---:|
| [Pass A](evidence/bench.csv) | 84.972 | 46.997 | 42.364 |
| [Pass B](evidence/reverse.csv) | 82.719 | 42.012 | 45.758 |
| A excluding reference 135 | 45.966 | 21.489 | 19.119 |
| B excluding reference 135 | 38.498 | 18.309 | 18.253 |

Node 24.22.3 on Linux, Xeon Platinum 8573C, four-CPU quota. One process per pass. Six cyclic permutations of the three variants in A, reversed case and variant order in B. Timings include a fresh solver per graph, proof handling, and one explicit table compilation charged to each reverse variant. They exclude module loading, input reconstruction, comparisons, replay, downstream scoring and I/O. The CPU timer is coarse, so use totals. Shared wall medians were 24.4 and 23.8 ms, with 15 entries over 250 ms in each pass. Reference 135 alone took over 20 seconds each time. The additional timing benefit of proof reuse is unresolved. No Windows, account, Colab or production changes, no new blind games or record-rate inference.

## Reproduction

From the repository root with Node 24 and Python 3.10 or later. The first commands compare deterministic evidence. The final two print new timings. To save a separate rebuild use `run.mjs --save NEW_DIRECTORY` or pass `--save NEW_FILE` to an individual example or survey command.

~~~sh
d=research/physical_sharing
node "$d"/examples.mjs
node "$d"/census.mjs
node "$d"/history.mjs
node "$d"/survey.mjs
python3 "$d"/audit.py
python3 "$d"/figure.py | cmp - "$d"/entry.svg
node "$d"/run.mjs
python3 "$d"/stats.py
node "$d"/run.mjs --bench
node "$d"/run.mjs --bench reverse
~~~
