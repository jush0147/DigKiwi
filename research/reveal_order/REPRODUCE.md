# When does the order of a reveal matter?

[中文報告](README.md) · [Study plan](PLAN.md) · [Action bounds](results/bounds.json) · [Cases](results/cases.json)

This is an offline finite study on the same 450 archived positions as [Attainable](../attainable/REPRODUCE.md), at [3874ce8a](https://github.com/jush0147/DigKiwi/commit/3874ce8a26b4b3a471e2f9cc4bd07d9afcbd4c03). The event requires **both** six digs by lock eight and seven by lock ten. Each position has an occupied Hold and four unrevealed pieces in its bag. The 24 permutations of those four types share public prefixes of length zero, one and two before the first three locks. The third reveal determines the fourth piece. The independent garbage beyond the seven visible targets is irrelevant. All counts are conditional on this model.

## Result

Given a first move u, F(u) fixes the second and third placements, S(u) optimizes them under standard Next-5 and R(u) assumes complete information immediately after the first lock. Later moves can use the known residual bag in all three cases. Since F ≤ S ≤ R, a move whose F meets or beats **every other move's** R is optimal. Its own interval need not close. This sufficient condition found an optimal first move at all 172 positive positions, including 79 with more than one positive root. This is a retrospective fact about these positions. No sample was drawn to measure generalization.

There are 218 such first moves. After splitting by the first reveal, 718 histories still admit a solution. At 717 the same test works again. At 026/59 after L and a new S, J clockwise at left column 5 immediately digs and scores 4/6. J counterclockwise at 8 scores only 3/6 if the next placement is fixed, but reaches 6/6 by waiting for the next reveal. This is an example where more detailed conditional analysis resolves a genuine ambiguity. At 008/80, confusing JT with TJ on lock three drops the maximum from 16/24 to 14/24. Merely tracking the two remaining types loses order information in the visible queue.

## Run

Run Bash from the repository root, with assertions enabled. Tested with Python 3.12.14, GCC 14.2, Node 24.22.3 on x86-64 Linux. For the table audit, including the second geometry solver on the three cases, no external packages are needed.

~~~bash
bash research/reveal_order/reproduce.sh --tables
~~~

The full reproduction also regenerates every mask and replays all constructive witnesses in two movement engines. It uses up to four solver workers with a Node movement process per worker. The same pinned dependency as the parent study is required for the second replay.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
PYTHONPATH="$W/reconstructor" bash research/reveal_order/reproduce.sh
~~~

To substitute deployment movement calls for the compact BFS in the negative checks, also set `ORDER_DEPLOY_SEARCH=1`. The two programs share SRS data. They are different traversal implementations, not independent rule sources. Files are compared in a new temporary directory, after decompression for gzip archives.

## How to audit

1. [sample.py](sample.py) reads the parent public positions and the parent direct and supported joint feasibility masks. It skips a geometry model only for a proven empty mask in that model. [prefix.cpp](prefix.cpp) enumerates every positive prefix and checks the union against the parent. A third preparation before the sixth dig makes the first deadline impossible. See the parent study for the suffix recursion and gap prune. Movements are piece index in IOTSZJL, clockwise quarter turns, left column and bottom relative to the lowest ordinary row, all zero-based. A bottom of −1 fills the exposed hole. The order of word bits is permutations of the residual types in IOTSZJL order.
2. [reachable.cpp](reachable.cpp) starts with each supported prefix and tests only suffix transitions leading to a possible joint hit in that relaxation. Every transition carries the compatible word mask. The engine tries full soft drops and taps for a constructive solution. A second traversal also allows any single-cell fall without a time limit. A failed check even there excludes a placement. The upper search can stop once a word has any possible path, but the lower search continues until a witness is found or exhausted. The movement domain requires a valid spawn of the played piece and a visible, non-overflowing lock under [deployment checks](../../deploy/physics.mjs). Start-of-turn spawn and Hold in constructive paths are rechecked on replay. The unrestricted support table remains a looser bound when visibility is relaxed.
3. [physical.gz](results/physical.gz) starts positions with @ game lock. A line beginning with ! gives a word mask followed by a witness. A line beginning with = closes the prefix with lower mask, upper mask and its three moves. [verify.py](verify.py) expands every positive bit of every witness. It checks both deadlines, full inputs shared by identical placement prefixes through three locks and replays every lock in the pinned second engine. There is no timing test. In development an invisible lock exposed a missing guard. Another assertion caught stale trailing move names when rejecting a prefix early. Only freshly generated, correctly labelled results are retained. The positive certificates were unaffected by the label bug.
4. [scores.py](scores.py) operates directly on these masks. For a fixed pair of moves and a partition of words, the third-move value sums the largest covered count in each class. F uses a single class, M uses the unordered first pair, D uses the ordered first pair. S additionally allows the second move to depend on the first reveal. H allows the second move to depend on the first reveal but the third sees only the unordered pair and the two placements. For H, partition the four possible first reveals among second moves. For each assigned subset and move, optimize the third move within each unordered pair, then add across moves. This handles memory encoded in the second move. R unions all masks per root, C unions across all roots. [audit.py](audit.py) double checks F, D, S, R, C by word recursion, enumerates the assignments for H where M and S differ, and checks every positive supported mask in the three highlighted cases with the separate SRS matrix solver.
5. [scores.csv](results/scores.csv) reports each position under four models. The lower and upper columns by model use the same geometry with different movement limits. All seven optimized values are monotone in mask inclusion. They agree at both ends. [bounds.py](bounds.py) independently asserts agreement per root and records the certificates in [roots.csv](results/roots.csv). Five individual prefix masks in two positions still differ, by 54 word-prefix bits. In [summary.json](results/summary.json), the exact section requires complete mask equality and therefore has 448 entries. For all 450 value comparisons use lower and upper. Only positive roots are listed, since other roots have upper bound zero.
6. The tie columns in the CSV contrast the best and worst attainable strict score after choosing any R-maximizing root. The roll columns additionally reapply the optimistic rule on lock two and are diagnostics within each movement model. They are not used to bound the physical optimum. The F, M and D tie columns use the best strict continuation among maximizing roots of their respective objectives. Tie diagnostics, the action certificate and its second-step extension are exploratory. All aggregate sums use repeated historical states, with no fresh blind-test or record-rate claim.
