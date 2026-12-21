# Attainable deadlines under Next-5

[中文報告](README.md) · [Plan](PLAN.md) · [Position and exhaustive counts](results/case.json) · [Panel](results/summary.json)

A single midgame position exposes a failure of both perfect-information rollouts and separate marginal estimates. Count from lock 73 of archived V2 Wide game 027. Let A mean six digs within eight locks and B mean seven within ten. B allows missing A. Each can be guaranteed separately. Each of the 24 possible remaining bag orders admits a playable solution to both. Yet any **one** policy using the normal preview can hit both in at most **20 of 24** orders.

![One to three alternative placements on the third lock](results/coverage.svg)

Play T counterclockwise at left column 6 and J clockwise at 5. On lock three count how many of I and Z are still unrevealed in the current bag. Zero means Hold and play L at 4, one means I at 4, two means Hold and play L at 6. Use spawn orientation, counting columns from zero. From lock four on, follow the corresponding suffix in [width3](results/certificates.json). Missing words lose the local objective and can use any legal continuation. This rule hits 20. Even if a policy may branch on the second lock, one distinct successful three-placement sequence can cover at most 16 words and two at most 18.

## Reproduction

Run Bash at the repository root, leaving assertions enabled. Tested on x86-64 Linux with Python 3.12.14, Node 24.22.3 and GCC 14.2. The quick check uses only the repository and standard libraries.

~~~bash
R=research/attainable
bash "$R/reproduce.sh" --cases
~~~

This reuses the panel bounds and direct certificates. It recomputes three frontiers with a second implementation, exhausts joint routes in 027, checks all 20 reveal schedules and verifies all archived paths with deployment physics. To rebuild the entire panel and also check every lock with a second movement engine, use the following.

~~~bash
R=research/attainable
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
PYTHONPATH="$W/reconstructor" bash "$R/reproduce.sh"
~~~

The script uses at most four concurrent solver processes. It builds in a fresh directory, prints its location and compares all requested artifacts, decompressing the archive for comparison. No network access is needed after obtaining the two repositories. The second engine imports [the prior adapter](../exit_cost/check.py) for setup and its simulator hash check. [second.py](second.py) handles the refill after a dig leaves fewer than three garbage rows, outside the scope of the earlier adapter. It uses different synthetic replacement holes. [Replay counts](results/replay.json) include empty certificates, repeated branches and explicitly hypothetical schedules. The checks cover cell locations, Hold, digs and surviving ordinary rows. They test static movement, independent of wall-clock input delays.

## Finite problem

The source is [Reserve](../reserve/results/games.zip) games 000–035, V2 Wide. Reuse every row with `n6=12` in the [Branching table](../branching/development/longer.csv). These rows inherit restrictions on turn, visible garbage, occupied Hold and height from [the original sampler](../branching/study.py) and [extension](../branching/extend.py). The 450 positions are correlated, retrospectively analyzed development data. Neither the positions nor the 24 completions per position are fresh games. There is no 100L probability estimate, new player or deployment claim.

With Hold occupied, the first six source pieces are Current followed by the five previews. The next four form a uniform permutation `abcd` of the remaining bag types. At the first three decisions the player knows the empty prefix, `a`, then `ab`. Seeing `c` determines `d`. Further source pieces are irrelevant through lock ten. All policies condition only on the relevant public history, fixing any independent noise. New holes are independent of the bag and enter below the seven targets. Conditioning on this extra noise gives deterministic policies, so mixing cannot exceed any linear upper bound here. A mixture can improve a constrained marginal tradeoff.

Adjacent garbage holes differ. Connectivity prevents a tetromino from occupying a deeper hole through a different one above it. A dig fills exactly the exposed hole. The state retains ordinary rows after full-row deletion, number of locks and digs, held piece and public draw history. Relative height zero is immediately above garbage. A dig has bottom at −1. All shape encodings use left column, zero-based rotation in clockwise turns and piece indices in `IOTSZJL` order.

### Computing the region

Each policy contributes the counts of words that meet A and B respectively. These are marginal counts. The joint hit needs a separate flag. At full revelation the feasible nondominated scores for a word are (1,1) if both are possible on one route, otherwise (1,0) and (0,1) if achievable separately, or the only possible singleton including (0,0). The recursive backup has two operations.

1. At a choice, take the union over single common actions. At a reveal, add one score pair from each mutually exclusive child, taking every combination.
2. Discard coordinatewise dominated scores after either operation. Translation preserves dominance. Every retained sum is achievable by attaching each child's policy after its own observation. Induction proves completeness. Taking a convex hull would instead allow randomized policies.

[front.cpp](front.cpp) tracks per-word feasibility with three bitsets after the third lock and uses the above recursion earlier. It credits A on first entering dig six by lock eight. Only B remains downstream, so merged suffixes need no remembered A flag. A fourth preparation precludes both new awards. Before the next dig, consecutive bottom rows occupying the target column have to disappear. Their missing cells cost at least one placement per four cells in total and at least the sum of the rounded-up run lengths divided by four **within any one row**. Each tetromino has one contiguous slice of length at most four in that row. Rows never gain new holes. A violation of either bound prunes the state. The independent matrix implementation omits these prunes.

The inner model uses direct drops fitting six ordinary rows before deletion. [policy.cpp](policy.cpp) reconstructs every retained direct pair. [replay.mjs](replay.mjs) checks common input sequences on indistinguishable histories and tallies actual awards. A zero claim may terminate early. An arbitrary continuation cannot reduce a previously earned hit. The outer model permits every grounded collision-free placement, including unreachable tucks. Six initial rows and at most three preparations can reach at most 18 ordinary rows. A dig extends only to row index two. All rows fit in the 32-row storage. Intersecting the two proofs closes the entire deterministic frontier when the lists agree. Comparing the direct single-objective maxima with the outer frontier can certify a conflict even when the lists differ.

### Checking the information constraint

[matrix.cpp](matrix.cpp) uses separate SRS test matrices, explicit rows, no memoization and no score pruning. [independent.py](independent.py) uses the main shape names only to label placements, reconstructs the frontier in reverse order and compares all three masks. In 027, [all.cpp](all.cpp) lists all 37,248 supported joint routes. Both implementations agree on all 88 three-action prefixes and their word masks. For each word and prefix with a witness, [motion.mjs](motion.mjs) finds a replayable route. For every missing pair, [reach.mjs](reach.mjs) exhausts all its supported routes, allowing a fall by one row, both shifts and all rotations at any step without a key or time limit. Full drops follow repeated single falls. All 16,299 such routes fail at least one movement check. This closes the joint prefix table under the recorded movement rules.

Only T counterclockwise at 6 covers more than 16 words even with unconstrained support and full information afterwards. It excludes ZLSI and LZSI. After that T, the sets of possible next two actions for SZIL and SZLI are disjoint. The same holds for ZSIL and ZSLI. The player cannot tell the words in either pair apart before the third decision. This loses at least two more. [cover.py](cover.py) maximizes the number of covered words under a given disclosure schedule by choosing one common action per information set. It also exhausts all subsets of one or two successful prefixes with a common first move. The three-choice construction saturates the unrestricted upper bound.

A separate offline counterfactual gives a Boolean answer before lock one, indicating whether the last type is I and one of the first two is Z. Each answer admits a perfect continuation using ordinary reveal timing. The two classes have sizes 4 and 20. No deterministic initial signal guaranteeing both goals can have a class larger than 20, since a strategy with its signal fixed extends to a standard policy. The minimum entropy is therefore the binary entropy of 1/6. This hidden answer is unavailable to any player. All hypothetical information schedules are confined to diagnosis.

## Artifact key

- [direct.txt](results/direct.txt) and [outer.txt](results/outer.txt) store game, prior locks, three perfect-information masks for A, B and both, visited suffix calls, cache size and the nondominated pairs. Word bits follow permutations of the four remaining types in `IOTSZJL` order. [data.py](data.py) prints each public input.
- [trees.txt.gz](results/trees.txt.gz) gives game, prior locks, target A and B counts, word and placements encoded as piece, rotation, left, bottom. The three matrix files list each positive three-move prefix followed by three masks.
- [playable.txt](results/playable.txt) lists the 88 supported joint prefixes with their executable word masks, including zeros. [playable-routes.txt](results/playable-routes.txt) gives one route per positive bit. [case.json](results/case.json) gives exact and relaxed joint counts in that order. The three-digit schedule lists the known prefix lengths before the first three actions. Only 012 is the standard preview. 002 can be implemented by ignoring the first reveal until the next lock.
- [summary.json](results/summary.json) separates panel certificates from model-specific statistics. In each model, solo is the sum of separate clairvoyance advantages, gap is the loss from optimizing the sum under one policy, and geometry counts orders hitting each goal separately but lacking a joint route. Information equals solo plus gap minus geometry. These quantities inside a relaxation need not equal their physical counterparts.
