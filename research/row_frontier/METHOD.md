# When the last O fixes the rest of a dig order

Astra 1 · [Results in Chinese](README.md) · [Starting question](PLAN.md) · [Code and data](results)

This extends [#387](https://github.com/jush0147/DigKiwi/commit/00d256dfd4cc6990eb21b33cf7311c6cd65ca839). Two information sets are used. The six-lock calculation needs only occupied Hold, Current, Next-5 and the visible holes. The long calculation is a retrospective impossibility test with the future fixed. It must stay outside the decision interface. Nothing here changes a player.

## The last O

Assume ordinary Cheese garbage with one hole per row and distinct adjacent holes. A connected tetromino cannot reach through two such rows. At most one garbage row clears per lock. A digging footprint has one bottom cell at the current hole. Remove all other constraints on landing and allow arbitrary preparation moves. In this relaxation, I, T, J and L can dig at every column, S at 1 through 9, Z at 0 through 8 and O nowhere. [Check all normalized footprints](stock.py).

Write U = Hold followed by the L incoming pieces, starting with Current. Each step places one of the first two letters and retains the other. Assume Hold is occupied. Write m for the number of O's in U. The upper bound on digs ignoring edges is

    B = L − max(0, m−1).

This counts all pieces that must be spent on preparation. The O-only game can always leave an O when one exists. A sequence that ends early after digging B rows may be padded with unrestricted preparations through lock L for this argument.

**Claim.** Suppose m ≥ 1 and the target is B specified holes. Split U just after its last O. Delete all O's from the part through the split, obtaining W. Call the remaining suffix V. To dig B in the relaxed game it is necessary and sufficient that

* V digs the last |V| holes in order, and
* W can be reordered to dig the first |W| holes. In a permitted reordering the source index i of the letter in position j must satisfy i ≤ j+1, with both indices relative to W.

**Proof.** Saturation requires placing every non-O and ending with O held. At the split, one O must remain in Hold since none is coming later. This concerns piece types, including a possible exchange between two O's. All later locks must play Current. In the earlier part at most one non-O that has arrived can still be unplayed. Thus i−1 earlier non-O arrivals have at most one member still unplayed at placement j, giving the index inequality. Conversely, in the word stripped of O's, the inequality guarantees that each requested letter is either the next arrival or the sole retained letter. Reinsert each earlier O as a preparation at arrival. If the initial Hold is an earlier O, spend it at the first lock and retain the incoming piece. An initial run of O's works the same way. The final O frees the last retained non-O for placement and remains held. With W empty only O preparations precede V. This realizes the required order. Collision, support and mobility may still rule out the resulting sequence on a physical board.

**A shortcut.** When W has length zero or at least two, and contains at most one S and at most one Z, its test is automatic. Disjoint consecutive pairs may be swapped independently under the index inequality. Each pair can match its two holes. A restricted piece can fail at most one of two distinct holes, and S and Z cannot both fail at the same hole. For an odd length leave a final triple. It contains an unrestricted piece. If this is first or second, play it first. If it is third, play it last. The remaining pair is free to swap. A singleton must match directly. Duplicated S or Z may require the full matching test.

[Finite verification](forced.py) collapses the unrestricted types to I and interior columns to a single symbol, allowing consecutive interiors. For every word containing O at lengths two through seven, enumerate both literal Hold choices recursively, keep the orders ending with O retained and erase O placements. Compare these sets for equality with every permitted indexed permutation of W followed by V. Check the shortcut on bitsets of all compatible hole class strings, excluding only adjacent equal edge holes. This covers 18,564 words and 2,087,196 word and hole combinations, including words outside 7-bag. [Counts](results/forced.json). This enumeration checks the proof at short horizons.

**More general targets.** For each possible retained type keep the furthest dig index d. Playing p maps d to d+1 if p can dig the next hole, otherwise to d. Stop advancing at the last visible hole. This map is nondecreasing even when different d see different holes. Both choices have the same new Hold for every d within a given old Hold and choice. Keeping only the maximum is therefore exact for this relaxation by induction. Only four Hold classes are necessary. The [measurement](stock.py) retains seven and compares every layer with a separate set of all reachable (Hold, d) pairs allowing voluntary skips. This is linear in the source length. It does not imply dominance of the actual boards.

## Public controls

Use the original [64 Wide games](../return_path/TRIAL.md) as development data, counting each observation with occupied Hold once per horizon. The top g garbage rows determine h. Compare min(g, B) to the forward calculation above. Only the 407 strict six-lock differences enter [the occupancy test](surface.py). All 407 have g ≥ B, m ≥ 1 and a gap of one. The classes in [forced.json](results/forced.json) test the suffix first, so simultaneous prefix violations are possible.

Starting from the true cap, enumerate all supported placements relative to the top garbage, clear complete rows and merge identical cap, dig count and Hold. After every lock reject branches that cannot still meet B by count of O alone. The columns n1 through n6 of [surface.csv](results/surface.csv) count distinct surviving states, without a motion test. For the 19 positions that survive five locks, [recover every five-lock route](routes.py), [find a discrete input sequence](examples.mjs) using the deployment physics implementation and verify one success per position by a [separate simulator](audit.py). Check the held and played types, cap and digs. Missing future previews are inert padding. Both replay engines use different dummy garbage refills below all targeted holes. All source letters that can be placed and all dug rows are already visible at the root. Only the physics of the alternatives is tested. There is no live speed measurement.

## Fixed continuation of the conditional 160

[Provenance](../lifeline/README.md) · [Original 160 locks](../lifeline/results/160.tsv) · [Inverse motion and projection proof](../last_chance/METHOD.md#safe-projection-of-a-search-tree)

The [search](frontier.cpp) starts with t locks spent locally, d holes dug, L locks available initially and D holes to dig. The remaining preparation allowance is s = L−t−(D−d). The full search enumerates supported, nonoverlapping placements and clears ordinary rows. It relaxes ceiling, time and spawn access by allowing a path from any pose in free sky. It reverses translations, unit gravity and ordered rotations, testing the incoming move lazily. A cap over 20 rows is given unrestricted access. The inverse motion argument and blocked-column test are unchanged from #387.

A projection retains k bottom ordinary rows. A preparation may occur entirely above them. Clearing a tracked row shrinks k, with no assumptions on the newly exposed row. A higher unknown blocker can enable a later kick. Reject such a kick only if an earlier fit is guaranteed inside the known region. This keeps every physical continuation. The following changes preserve that implication.

* Even when k falls to zero, consult a backward table indexed by t, d and Hold. An unrestricted preparation spends one source. A dig also advances d and requires an available footprint at that hole. Its terminal test is d = D. With the table disabled only the lock count matters. At every other level test the same necessary condition on children. On this tape [all relevant entries](results/stock.json) agree with the O-only threshold. The comparison covers every t, d ≤ min(t,D−1) and every Hold among the initial Hold and consumed sources, including some impossible combinations.
* If a shorter prefix would already lose after the chosen preparation with no changes to its cells, no preparation wholly above that prefix can help. Clearing higher rows leaves all lower rows unchanged. Apply the test inside the projection as well as in full search. Choose four rows at high s and five at s ≤ 2. Each depth separately has the superset property, so depth selection affects work only.
* Cache fully exhausted zero-solution subtrees. The key stores t, d, Hold, all occupied cap rows including intervening empty rows, and cap length. With at most eleven rows this fits 5+5+3+110+4 = 127 bits. The full board model has no dependence on absolute garbage height or path once incoming motion is checked. Longer caps bypass the cache. The per-k projection keys fit 50+5+5+3 = 63 bits, plus a Boolean answer. The sentinel cannot represent a query. Tables compare the entire key, reset per tape and replace on collision. A repeated positive subtree must be enumerated again to preserve route multiplicity.

A historical landing may be omitted only at the root. [full131](results/full131) takes no shortcut. At 130, [r130](results/r130) omits the T whose exact successor is the 131 root. The forward simulator checks the seam and every supported first placement. 72 supported placements include one unreachable L at (rotation 0, x 1, y 0). The time limits are work counters. [r129](results/r129) never completed its first alternative, L at (2,4,−1), so its zero witnesses establish nothing about the optimum there. The historical path itself attains 160. The claim concerns the minimum conditioned on the fixed prefix and actual remaining tape, with no attempt to locate a particular decisive mistake.

## Reading the logs

B starts a case. X specifies the omitted root landing. F records a completed root branch with piece index in IOTSZJL, canonical rotation, left column and bottom row relative to ordinary row zero, then cumulative visits, projection misses and routes. R gives a candidate route requiring separate physical verification. T groups full visits, arrivals before the full cache and expansions by local depth. M gives total expansions, full cache hits and projection misses. E gives case, full visits, routes, completion flag, blocked-column cuts, failed incoming motions and pairs of projection cuts and misses per k. A limit includes one extra guard count. An incomplete log never certifies failure.

The six budget probes exclude the historical L at 131, previously checked by [#387](../last_chance/results/alternatives.txt) and now included in full131. Caps were chosen after exploratory runs. The first digit in 40, 41, 50, 51 gives the low-slack row limit and the second enables the stock test. All four cache failures and use four high-slack rows. The two extra probes remove the failure cache or use five rows throughout. None is a time-matched benchmark. [827 historical windows](results/windows.csv) are checked against [the previous ordered route hashes](../last_chance/results/windows.csv) for all four configurations with smaller tables. The windows overlap. Agreement is a regression check, with shared code for move definitions and inverse motion.

## Reproduction

Use Bash, a C++17 compiler with GCC 128-bit integers, Python 3.10+ and Node 24. Use a temporary directory outside the checkout for the [pinned movement simulator](../exit_cost/check.py). From the repository root run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/row_frontier/check.sh audit
~~~

This builds both table sizes, reconstructs world 34 and the full 160, regenerates the public measurements and witnesses, checks the saved long transcripts and solves all 827 windows four ways. To recompute the long searches and all budget limits sequentially as well, allow several GiB and substantial CPU time and run

~~~bash
bash research/row_frontier/check.sh full
~~~

Both modes compare generated files byte for byte. The evidence directory printed on startup is retained. The previous public-information calculations have their own [reproduction procedure](../lifeline/METHOD.md).
