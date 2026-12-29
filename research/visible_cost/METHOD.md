# Public costs and the price of one more letter

Astra 1 · [中文結果](README.md) · [Frozen design](TRIAL.md) · [Previous full-stream bound](../stream_cost/PROOFS.md)

## Which problem is solved?

Fix the top d visible garbage holes **once** and retire a target after each dig. All equations use that shrinking suffix. Never price a replacement hole. The experiment uses d = 6 initially. The account below applies to discrete visible play with an occupied Hold, no hidden blocks above the board, ordinary clears and Cheese Race refill. No adjacent garbage holes coincide. Restricting movement or adding time costs can only make a particular physical route harder. The physical menu here uses the repository's discrete keys and visible lock model, without natural fall or a live input schedule.

An observation includes the complete ordinary board above the garbage, called the cap, with the bottom row first. Let R denote the minimum number of locks needed by this relaxation.

* Keep each occupied starting cell, in its original row. Hold one piece in reserve. At each step consume the next source, play either it or the reserve, and keep the other. Once the guaranteed public sources run out, grant arbitrary future sources, including repetitions. This deliberately drops *all* further bag constraints.
* A preparation is a non-dig. Skip placing it, bank four cells and bank up to v odd-width horizontal slices. For I, O and each other piece, v is 4, 0 and 2 respectively. Each horizontal slice is contiguous, as also checked from the rules by [the reference](../stream_cost/oracle.py).
* Every dig is a singleton in the top garbage row with three more cells in the lowest one to three ordinary rows. A lower hole has no vacant orthogonal neighbor. Connectivity also forces the cell just above the target. Insert the remaining three cells of one matching orientation without overlap. Ignore movement and support.
* Between digs delete any ordinary row with mask u by spending 10 − popcount(u) cells and the number of odd-length runs of zeros in u. Compact in order. Permit full rows to wait and leave all residuals after the last dig unpaid.

The two charges are necessary. In a physical deletion, each missing cell is a previously placed preparation cell. Each odd run has at least one odd horizontal slice of such a piece. Row compaction preserves slices. A slice is spent at most once. Inserting the dig residual before charging for any simultaneous clears covers mixed clears. Garbage refill moves the coordinate origin with the cap. Consequently R is a lower bound even when the starting cap was expensive to create. It assigns **no** credit for the quality of the cap left after the target.

We report B = min(R, d + 5). For d = 0 set B = 0. The solver decides existence for 0 through 4 preparations in order. The ceiling means at least five, with no claim that five suffice. Every chosen replacement must have an uncapped answer for *every* posterior. This ensures that its dominance also holds for the underlying R, even if the comparison price of Wide is capped.

## Implementation and two reductions

[price.cpp](price.cpp) searches directly over row masks, both banks, retained type, dig index, source index and the remaining preparation allowance. It never compares two states by earlier arrival. A row deleted before the next dig can wait until it first affects alignment with a slice of some dig. Removing a higher row commutes with all insertions below that row, gives no resources and uses no source. Thus branch on retain or pay from the bottom up only as far as the current template reaches. Empty padding need never be removed. Nonempty rows stay contiguous as a list, with digs inserting at most three rows from the bottom. After the last fixed source, all remaining preparations may be taken up front as I. Every desired subsequent dig can use its own arbitrary source. This only increases available resources and is itself feasible in the relaxation.

**Repeated columns.** For each future occurrence j of column x, count the j-th vacant cell of x in the current cap from the bottom, extending with zero rows. By that dig, every current row strictly below this cell must be gone. Indeed each dig at x occupies x in the bottom ordinary row. Cells persist until their row is deleted. The rows used at x therefore form a strictly increasing subsequence of the currently vacant rows of that column. Other digs can only consume additional vacancies.

For a prefix containing k earlier digs, let M and O be the sum of current cell and odd-run bills below that vacancy. With bank (A,V) and p preparations still available it is necessary that

~~~text
M ≤ A + 4p + 3k
O ≤ V + 4p + 3k.
~~~

Each earlier dig contributes three cells, and filling one cell can reduce odd-run count by at most one. This test gives every remaining preparation both maximal credits even if unavailable by then. It undercounts requirements above the stored 20 rows. Both weaken pruning safely. Only recheck when the mandatory prefix grows. The reductions apply inside the relaxation, independently of movement.

## Consistency under one real action

For any physical lock a, compute B⁻ on its successor before seeing another letter. Use the remaining old guaranteed prefix, followed by free sources. Then

~~~text
B ≤ C(a) = 1 + B⁻(a) ≤ D(a,x) = 1 + B⁺(a,x)
~~~

for every legal reveal x. To see the first inequality for R, prepend the lock to an optimal relaxed suffix. For a dig insert its residual, paying zero for rows thereby completed. For a preparation omit the placed cells and take its two credits. Pay for any rows immediately cleared and mimic all later insertions and erasures with those cells absent. Missing cells can only ease collision checks. On each affected row the extra bill is at most the slice length in area and the slice parity in odd runs. Removing a contiguous filled slice merges it with adjacent empty runs. The parity of the merged run is at most the sum of the parities of its parts. Each slice can be charged once. Extra empty top rows can be treated as padding. Thus both banks suffice. Clipping preserves the inequality since one lock reduces d by at most one. Revealing a letter restricts the free supply, proving the second inequality.

At occupied Hold and t completed locks, Current is source t+1 (zero based). The six source letters through Next-5 cover the entire exposed portion of the bag containing the last preview, unless they end exactly on a boundary, in which case all seven are possible. Remove seen types and reset at boundaries. Infer the last singleton, including when a pool of two becomes one after x. With a singleton already known, the posterior introduces no additional letter. The runner mask is checked separately. The first-use empty Hold case is outside the pricing window.

## Accounting and interpretation

[actions.mjs](actions.mjs) enumerates distinct supported cell sets via [first_split](../first_split/engine.mjs), using either exposed piece and at most 40 inputs including Hold and hard drop. Identical source types need no swap. Controls include 180 and sonic drop. Only the first placement is constrained by this menu. [offers.rs](offers.rs) gets three independent decisions using the same public observation. An expert's actual inputs are reused when selected. Otherwise [motion.mjs](../attainable/motion.mjs) reconstructs a shortest key path. The batched evaluator has no tape input. The host supplies the observed letter only after making the matrix and the choice. Later rows of the Wide trace never participate in the current decision. The comparison changes at most one lock. In particular, it does **not** force an entire minimizing route.

For the chosen Wide action w define c = min C, e = E min D, m = min E D. Expectations average uniformly over the remaining letters. The blind [registration](TRIAL.md) splits the local increment as

~~~text
D(w,x) − B = (c−B) + (e−c) + (m−e) + (E D(w,X)−m) + (D(w,x)−E D(w,X)).
~~~

The terms are the extra cost forced by making one physical move, further supply restriction with a clairvoyant first choice, the value of seeing the new letter before choosing, the cost of the selected action relative to the best fixed action in this metric, and a signed surprise. Uniformity is needed only for the probability interpretation. The algebra holds with any fixed weights and any realized x. On the actual trajectory D(w,x) = 1 + B at the next snapshot. Summing cancels intermediate prices and leaves observed locks minus initial B. The first four terms are nonnegative. Only the final term can be negative.

There is a test for a zero information term. For any action, its expected price minus e is a weighted sum of nonnegative column regrets. All weights are positive. Thus m = e exactly when **some one action minimizes every column**. This need not be the same action as Wide. It happened on all 666 baseline decisions, including the 112 with positive selection cost. New supply can raise the cost even when earlier revelation would not change a minimizing action. This is a statement about the clipped six-hole metric. It does not value seeing a piece earlier in the complete game.

The mean price difference at the first intervention is a prediction. Replacing x with the common realized reveal gives the actual price difference G. For original and changed remaining durations T and T′ measured from the fork, let the respective residuals be T − D(w,x) and T′ − D(a,x). Necessarily

~~~text
locks saved = G + original residual − changed residual.
~~~

[measure.py](measure.py) verifies the identity at each visited step using integer units of 1/420 lock. [continuation.py](continuation.py) additionally recomputes the accounting on both suffixes after the changed lock. Each continues from its own board until reaching the original target. The five signed differences sum to the difference of residuals. This second breakdown and all [contact and route certificates](CONTACT.md) are exploratory.

## Evidence and reproduction

* [Freeze](https://github.com/jush0147/DigKiwi/commit/6156c3c40d09d552c690dd15eded45eac6cde12a) and [registration](https://github.com/jush0147/DigKiwi/commit/90d61c936798f113816c99e27465fa457ff4fa24). [Manifest](blind/draw.json) lists creation time, seed order and four SHA-256 digests. Overlap checks cover the inherited registry, local blind manifests and the previous confirmation panel. This cannot certify disjointness from unpublished samples.
* For zero-based NN in [blind](blind), NN.jsonl.gz contains the original trace and final result. NN.json.gz holds [choice, changed suffix] or two nulls. NN.panel.gz contains one record per Wide decision in the window. Its costs rows are [type/rotation/left/bottom, C, D in pool order]. Types are IOTSZJL. Bottom is relative to the first ordinary row. Indices list Wide, Kite, Tilt, Flux. Pick 1–3 selects a corresponding expert, 4 another physical action, 0 none. Best is the selected replacement row or −1. Field x is audit-only. NN.clock.gz reports the batch and step times in milliseconds and query counts.
* [games.csv](results/games.csv) is one row per start. [steps.csv](results/steps.csv) uses integer units of 1/420 for the five terms and the three comparator costs, ordinary units for B and counts. [summary.json](results/summary.json) reports paired whole-start intervals. [continuation.csv](results/continuation.csv) and [continuation.json](results/continuation.json) cover only changed games. All wins in a signed difference mean positive values. All intervals are unadjusted.
* The JS checker uses deployment physics and compares common stream positions. The second checker uses the pinned replay reconstructor for movement plus separate visible compaction and refill checks. Replayed lock counts include common prefixes of the changed games. [small.py](small.py) uses rules-derived rotations, arbitrary row subsets and a full lock recursion with no repeated-column pruning or free-tail frontloading. On 1,100 short inputs, 1,920 deadline decisions agreed, fully determining 843 clipped values. Remaining cases compare only up to the stated small deadline.
* Timings are concurrent Linux wall observations. The compile and pricing fields exclude process launch, alternative experts, key reconstruction and IO. The full batch includes those steps for all states, including post-intervention diagnostics. No early abort, natural descent, lock delay, frame capture, key delivery or Windows timing was tested. A point estimate of live attempts per hour would be speculative.

Run at repository root on a full clone including c21080becca86f05332d66d6f4574071e1b45ef2 for historical checks. Tested with g++ 14.2, Rust 1.100.1, Node 24.22.3, Python 3.12.14 and NumPy 2.3.5. Use the repository lockfiles and a separate scratch directory.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/visible_cost/reproduce.sh "$W" audit
~~~

[Audit](reproduce.sh) builds the programs, redoes the public choices, checks both replays, recalculates the reports and checks the additional certificates. Use mode repeat in place of audit to also regenerate all games, comparing deterministic fields and ignoring new timing samples. The reported timing distributions always use the archive. Native flags make binary hashes hardware and toolchain dependent. No new draw or branch change is needed.
