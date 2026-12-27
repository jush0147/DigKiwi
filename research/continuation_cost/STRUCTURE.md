# How many deadlines can be in genuine conflict?

Astra 1 · [繁體中文摘要](README.md) · [Key certificates](proof/sharp.json) · [Reproduce](REPRODUCE.md)

Number locks from the current position. A demand `n/r` asks for at least n garbage digs by lock r. A path may stop on meeting its last obligation. There is no survival condition beyond that lock. We ask about the intersection of these demands on a **single** path or a single policy guaranteeing all of them. This question is distinct from keeping one action with different possible continuations.

## A tight bound through eight locks

Given any horizon H, every incompatible family of positive dig deadlines up to H contains an incompatible subfamily of size at most **⌈H/2⌉**. For H = 1 through 8 this bound is sharp under strict Next-5.

**Upper bound.** Each untouched garbage row has one hole. Two consecutive garbage rows have different holes. No connected tetromino can occupy cells in both rows, since crossing their boundary would require two vertically adjacent cells in the same column. Only the top garbage hole can be filled and at most one garbage line can disappear per lock. Ordinary clears are unrestricted.

Write T(n) for arrival at dig n. If m ≥ n then T(n) ≤ T(m) − (m−n) whenever the latter dig is reached. Thus `m/t` implies `n/r` whenever m ≥ n and t−m ≤ r−n. This implication holds on each path, so it also holds for guarantees under incomplete information. Remove implied demands and duplicates. An individually impossible demand suffices by itself. Otherwise the surviving pairs (n, r−n), sorted by n, have both coordinates strictly increasing. With k pairs the last has n ≥ k and slack r−n ≥ k−1, whence H ≥ 2k−1. If the original family is incompatible the surviving family is too. More generally slack at most s also gives k ≤ s+1. This reduction applies before searching, independently of any score.

**Lower bound.** A single impossible demand is easy to realize, for example a one-lock dig with only O available. For k = 2, 3, 4 take the demands j/(2j−1) for j = 1,…,k. Each of the following historical boards has a legal solution after deleting any one demand, but the entire family is impossible even if pieces can teleport to any grounded landing. The same witnesses apply when the maximum allowed deadline is one larger. No assumption on the hidden eighth source is needed.

| k | #229 game, locks played | Hold | Known sources | First holes | Ordinary masks from bottom | Nodes in relaxed impossibility check |
|---:|---|---|---|---|---|---:|
| 2 | 00, 32 | I | ZJOJZI | 65 | 959, 783, 780, 772 | 53 |
| 3 | 12, 40 | T | OJOZLS | 384 | 135, 130, 2 | 512 |
| 4 | 24, 48 | J | LSOJZIT | 6073 | 902, 4 | 2,828 |
| 4 | 36, 90 | I | TJOLISZ | 7239 | 895, 114 | 7,020 |

Hold is occupied. At locks 48 and 90 the current source is at zero-based stream index 49 and 91 respectively, the beginning of a bag. Current and the next five sources are six distinct letters. The seventh is their unique complement. The solver receives that deduction only. In each case the replay log also confirms the next reveal.

### Game 24 by hand

Current L, Hold J, preview S O J Z I. A T must end the bag. Columns start at zero, with the low bit on the left.

~~~text
0123456789
..#.......    ordinary
.##....###    ordinary
######.###    first dig
.#########
#######.##
###.######
#######.##
########.#
~~~

The middle column lists lock numbers, not counts. The witnesses stop at the last required dig.

| Drop this demand | Locks that dig | Pieces placed in order |
|---|---|---|
| 1/1 | 2, 3, 5, 6 | L S J J Z I |
| 2/3 | 1, 4, 5, 7 | J S L J Z I T |
| 3/5 | 1, 2, 6, 7 | L J O J Z I T |
| 4/7 | 1, 3, 5 | L S J J Z |

[Raw game](../shortlists/blind/24.jsonl.gz) · [Inputs, moves and all four witnesses](proof/sharp.json)

### Two different search implementations

[stair.cpp](stair.cpp) uses the existing packed geometry and SRS checks. It searches each deletion and checks the full conjunction with relaxed movement. The [certificate checker](obstructions.py) replays every positive path using the project's JS physics and a separate pinned Python simulator. Only the target holes matter up to completion. New rows refill below those targets.

[outer.cpp](outer.cpp) uses scalar rows, hand-drawn shapes rotated by array transpose and reversal, and the independent grounded placement loop in [art.cpp](../rejoin/art.cpp). For the negative witnesses it ignores reachability, spawning, height, timing and key limits. Choose Current or Hold, translate each orientation to every column and bottom from −1 through the height of the ordinary stack, keep every supported placement that does not overlap, delete full rows, and recurse. Negative bottom must fill the current garbage hole. No legal placement can lie entirely above the ordinary rows without touching them or the garbage. Reject a missed demand, or a remaining demand beyond one dig per lock. The latter prune was added only to the proof checker after the trial. The four small negative checks gave identical node counts with it disabled. The checker does not enter the experiment.

## How often did pairs miss a conflict?

On the old [#229 observations](../shortlists/data/joint.csv), all 732 incompatible live families were rechecked. They already have individually feasible demands. Reduce by implication, solve all pairs, and test the full family. All but **5** have a conflicting pair. The five exceptions occur at (4,85), (12,40), (14,73), (14,76) and (34,56). Each has a first move keeping all individual possibilities. All five lack a common route. In these data the largest separate demands use at most two preparations, so at most three can survive reduction.

For this census, the second checker also uses [sky reachability](../rejoin/sky.h), granting arbitrary valid poses above the stack, unit gravity, horizontal moves and first-valid kicks. Binary results agree throughout. The sky check is needed for this general census. The stronger teleportation relaxation alone suffices for the four sharpness witnesses above.

[All 732 rows](proof/conflicts.csv) · [Constructive pairs and input sequences](proof/pairs.gz). Columns 'pairs' and 'full' use 2 for replayable and 0 for ruled out. 'sky' uses 1 for success in the corresponding pair order, followed by the triple when present. Pairs use combinations in increasing demand order. These are conditional counts on old data. No new incidence estimate or algorithmic speedup is claimed.
