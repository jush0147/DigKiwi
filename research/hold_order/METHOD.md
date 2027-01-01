# How much of a 7-bag does one Hold script cover?

Astra 1 · [中文結果](README.md) · [Plan](PLAN.md) · [Prospective endpoints](TRIAL.md) · [Reproduction](#reproduction)

## Information and scope

Start with an occupied Hold. The six known sources are Current and Next-5. Hold is separate. After those six, let S be the remaining distinct types in the partly revealed bag, m its size. At the start of lock t+1 we have seen t more sources, capped at m for the tail. At m−1 reveals the last letter follows by exclusion. This is a statement about available information. It assumes no access to the real hidden continuation.

Write r for the type in Hold **on entry to the tail**, after the first six locks. It can depend on earlier decisions and observations. Prescribe a type h to keep after all m tail locks. A script here specifies the played types and their landings. Hold buttons can vary with the actual sources. We compare tasks defined by the played placements, resulting boards and final Hold, with identical garbage streams coupled across orders. We do not constrain intermediate reserve types, reward particular inputs, or include elapsed time in the task.

For the reduction, exchanging a source for the same played type must be safe. The test reserves a Hold input on every tail lock and requires every tail type to spawn as Current. Prefix locks check their actual Current and swap. The model allows shifts, ordered kicks including 180°, soft drop to contact and hard drop, at most 40 inputs per lock. No waiting for intermediate gravity positions. A deadline, a spawn obstruction specific to a source, or a key budget that permits only direct play can invalidate an unrestricted transfer.

## Theorem 1. A necessary and sufficient set of orders for a guarantee

Fix h in S. It suffices to test the (m−1)! orders beginning with h, with **one causal policy** on the restricted tree. Necessity follows by restriction. For sufficiency:

1. On an order hπ the first tail play must be r. Playing h and losing the only way to keep it would violate the target. If r=h, playing that type directly has the same effect. All remaining sources π must be played directly. The only possible output is rπ.
2. For any real order w, use the virtual order h followed by w with h deleted. After seeing t tail letters, form h followed by those t letters with h deleted, then take only the first t characters. This is exactly the virtual observation prefix. It requires no extra reveal. In particular, actions shared before the first reveal stay shared. Use the restricted policy on that history.
3. During tail play swap through and including the incoming h, then play directly. The played sequence is r followed by the non-h letters in their original order. An equal-type exchange can be omitted. The placements, line clears, refills and final Hold agree with the virtual execution.

Consequently the minimum number of distinct required final boards also agrees on the two trees. The argument works under extra placement restrictions such as fixing the first action or requiring the same first six. If h is outside S, r must already be h and all tail sources must be played directly. There is no analogous saving. A guarantee allowing a different final Hold on each order requires its own calculation.

All representative orders can matter. For example fix r=h and forbid just one output hπ. Every other h-first order succeeds, and for a non-h-first order one can simply leave h in Hold. This worst-case example concerns arbitrary output predicates. A particular board task can have further symmetries.

For m=2 one representative suffices. For m=3 a specified h can always be handled with at most two exits, distinguished by the relative order of the other two letters. This bit is known after two reveals. If the board may depend only on the first revealed letter, all h-first histories have the same exit. By the theorem that single exit suffices on every order. This explains the equality checked for in-tail h by [measure.mjs](measure.mjs).

## Theorem 2. Exact support of any played order

This second result came from the post-trial investigation. Again let h belong to S. Each feasible played word contains exactly the multiset r plus S minus h. Remove the **first occurrence** of r to get a permutation π of S minus h. Write k for that occurrence's one-based position in the played word. Thus the word is π with r inserted at k. If r also occurs in π, only slots through and including its position in π are canonical.

The set of input words that can supply this output and end in h is exactly

~~~text
support(rπ) ∩ {w with prefix π[0 : k−1]}.
Its cardinality is 2^(m−k).
~~~

**Proof.** Before the first r output, Hold has to remain r. The first k−1 inputs must therefore equal the required outputs. On play k swap, or omit an identical exchange. This leaves the kth source in Hold. Compare a script that plays r first and swaps through play k. On the same forced prefix it has played the same first k types in a different order and has exactly the same Hold. The supply problems from there coincide. This identity makes no claim that reordering placements preserves geometry.

To count, invert the last m−k outputs from the known final h. Given reserve b after a step and output p, either the source was p and the earlier reserve b, or the source was b and the earlier reserve p. Each split has two distinct choices since h and the remaining outputs are distinct. At the end the recovered reserve is the kth source. The reconstruction uses every unconsumed letter once, and any two branches give different input words. This proves the count, including the case of a duplicated r. In particular each representative script covers 2^(m−1) orders. Different scripts can overlap. For a fixed π the supports are nested, halving with every later eligible slot.

[theorem.py](theorem.py) enumerates all masks of source swaps for every permutation, m=1 through 7, with every in-set reserve and a distinct external symbol (abstract at m=7). It verifies the virtual prefixes, monotonicity of supply under delaying h, and the support identity for every output. [Counts](results/theorem.json) cover 5,508,700 swap assignments, 198,642 distinct (m,r,h,output) cases with h in S, and 4,813,218 compatible input/output pairs for those cases. The extra external final-reserve cases are counted separately in the code.

## Prospective structural test

Base [9b366416](https://github.com/jush0147/DigKiwi/commit/9b3664166e6ff3d6d049d4723328d0970c6765c0) from [#408](https://github.com/jush0147/DigKiwi/issues/408). [Frozen code and plan](https://github.com/jush0147/DigKiwi/commit/be81e60e0785e4610dab39998a7dd3e75e8ed405) preceded the [registered draw](https://github.com/jush0147/DigKiwi/commit/1a4444b085db6b9da6b0535b8db5b31e788a5cea). No redraws. An initial invocation from a subdirectory stopped at the Git path check before generating games. Running unchanged from the root resolved it.

[trials.py](trials.py) runs the frozen V2 Wide on each of 64 fresh uniform 64-bit OS draws, checking prior registers available to the harness. All starts count. No screening, Bound, or intervention. Failure at the 240-lock limit would score 241. The simulator uses the reject generator for adjacent holes. [Full traces](blind/wide.jsonl.gz) and [measurements](blind/measure.jsonl.gz) each have one JSON array per start, in [draw order](blind/draw.json). The player is unchanged. Only the simulator and the offline harness handle seeds and complete traces. The query consumes one public observation. The baseline placement is supplied separately for comparison.

For m in {2,3,4}, set L=6+m and D=L−2. Require D+1 visible holes and room through L+1. Count exactly D garbage clears at lock L, allowing both non-digs anywhere. Consecutive holes differ, so a single connected tetromino cannot dig two rows in one lock. Every intermediate target is public. Newly refilled lower holes cannot enter the active surface during these tasks. A common exit specifies final Hold, all ordinary rows above garbage including gaps, and visible garbage height. Remaining count is fixed and deeper garbage is coupled. Check all seven possible next spawns. The stronger task requires a further dig immediately available using the held type with at most 39 movement/drop inputs.

[search.mjs](search.mjs) enumerates supported placements with two non-digs, tests motion on surviving routes and records a bit mask of supplying words. Once the bottom ordinary row covers the next target column, it must clear before a dig. If only one preparation remains, that preparation must complete this row. This pruning applies only while digs remain. A direct drop shortcut uses open columns with a low roof. Other motion uses the [floor-aware BFS](../lifeline/floor.mjs). To test causality, group by the public prefix at each lock. Within each group require a common placement with a continuation for **every** next observation. An unconstrained union of reachable boards can give a false policy.

The full and reduced tries are compared by equality of the recorded counts and SHA-256 of sorted common exits and (first placement, common exit) pairs, separately accounting for both tasks. Flexible-Hold quantities are computed only on the full tree. The m=3 first-reveal test is also full-only. No comparisons failed on 2,971 windows. The headline interval resamples the 64 whole starts including zeros, using the registered seed and 10,000 percentile replicates. Timing alternates search order, excludes the separate first-reveal construction, and includes bookkeeping. Four processes shared a Linux Xeon Platinum 8370C environment with four CPU equivalents. No Windows speed or latency inference follows.

## Subsequent diagnostics on the same panel

Everything below is exploratory. The tail permutations are hypothetical branches of one legal information set. They are never additional random starts.

**Board counts.** [examples.mjs](examples.mjs) constructs the two representatives and their six input scripts for all 238 basic m=3 gaps, preferring a ready pair if possible. [widths.mjs](widths.mjs) solves the m=4 minimum exactly. On the six h-first orders the first two placements must agree. After the second reveal the third must agree within each of three two-order groups. After the third reveal the order is determined. Enumerate all feasible such prefix choices, build a six-bit coverage mask for each exit and solve minimum set cover by dynamic programming over the 64 masks. Theorem 1 transfers the policy. Every solution also faces the lower bound obtained by ignoring common prefixes on this same set of orders. Both discrete values coincided here.

[recheck.py](recheck.py) and [four.py](four.py) replay the scripts using the separate Python physics engine. They compare keys on equal observation prefixes, check final masks, height, Hold and progress, and test the extra held landing for stronger witnesses. Replay supplies a different lower garbage continuation. [upper.cpp](upper.cpp) uses shapes from that second engine. It ignores motion, ceiling, garbage height and readiness. It still enforces support, overlap, clearing and Hold. Empty intersections here certify impossibility in the stricter model. Rows in [upper.txt](results/upper.txt) contain the zero-based witness index, path and distinct cap counts per representative, then the intersection size. [upper4.txt](results/upper4.txt) ends with the minimum number of caps in this relaxation. This is an implementation cross-check by the author.

**Conditional payoff.** Keep all 35 feasible basic (window,h) tasks with m=4 and h in S. Require eight digs at ten locks with Hold h on every branch. Count the cases where an eleventh play can dig again, using Current or Hold. There are 24 tails times seven possible first letters of the next bag. Equal weighting assumes independent uniform bags. No actual future is consulted. The next-bag letter enters Next-5 after five locks. Until that time each choice must be shared across its seven possibilities. Since the entire tail is deducible after three locks, placements four and five can be selected together per order. The subsequent continuation can specialize to all five revealed letters. For each common action, sum the best values after the next reveal, rejecting an action if any child loses the mandatory task. Then maximize over actions. This is implemented in [margin.mjs](margin.mjs).

| Field | Available actions |
|---|---|
| naive | Reuse exactly the six minimum-board scripts from the witness. Dispatch by deleting h and prepending it. |
| routed | Keep that policy's first six placements. Among the same six scripts with that identical prefix and a compatible tail, take the one covering the most next letters. Ignore which letter actually arrived until the extra dig. |
| informed | Same library and prefix, now choose with the revealed next letter. |
| tight | Optimize on the h-first tree and apply the canonical dispatch to every other order. |
| expanded | Restore every supplying order on each representative script by reverse swaps. Optimize on the full observation tree with these scripts, which play r first. |
| second, third, full | Permit first use of r through slot 2, 3, 4 respectively. Check the exact support formula on every legal full-search leaf. |
| oracle | Permit different initial decisions for every scenario, retaining the discrete movement rules. This upper value cannot be used as a player. |

The first three rows diagnose a particular deterministic choice among minimum-board witnesses. Their poor results do not bound every small library. The remaining rows optimize different restrictions. The expanded set is verified by matching every path, support mask and exit against the corresponding full-search subset. The intermediate slot restrictions are applied to full-search leaves for measurement. Path counts measure representation size. They do not measure saved wall time. [Per-target results](results/margin.json) and [per-window maxima](results/choices.csv) show both weighting schemes. In the latter, each method independently picks one feasible h before the first move, maximizing over h **after** integrating the scenarios. The oracle column follows the same outer maximization.

[margin_check.py](margin_check.py) replays 35 × 168 × 8 scripts, 490,235 locks. A miss has ten locks. A hit has eleven. The stored [scripts](results/margin.jsonl.gz) contain every branch, including misses, along with individual scores and the six-script library. All arms are counterfactual local policies. A lock may have a different key sequence on different orders only once their observable histories differ.

### Two sharp examples

* Game 13 after lock 10. Current and preview LTJSTO, Hold I, cap 991/15/7 bottom first, holes 5,7,4,5,7,0,4,7,2 from the surface, zero-based columns. For final Z, [row 8](results/upper4.txt#L9) requires six distinct caps even if pieces teleport. The six witness scripts agree on the first six placements. The [geometric search](results/geom.txt) over all 24 real tails with arbitrary Hold choices permits 76 ninth digs out of 168. The eight extra possibilities over the legal 68 all involve T. For each such order enumerate every ten-lock geometric route supporting that T. Across 219 routes, even the separate [landing search](../lifeline/proof.py) allowing individual downward steps and unlimited inputs cannot enter the required T landing on lock 11. The discrete scripts attain 68. For actual LIZJ the canonical ZLIJ script opens no next piece. ZILJ opens I,T,S,L with the same prefix.
* Game 25 after lock 31. Current and preview TIJSTL, Hold L, cap 419/131, holes 3,2,9,1,3,4,6,9,3. Only O and Z are feasible in-tail targets for the guarantee in our model. The [relaxation](results/limit.txt) over both targets allows an immediate ninth dig only with O on IZJO and IJZO, each followed by I,T,S,J or L. No earlier slot can work. If k<4, the last output is distinct from h, so one of the inverse branches supplies that output as the last Current. That would yield the same geometry on an order ending in a letter other than O, contradicting the upper search. Two singleton supports attain all ten [wins](results/limit.json). The first six plays TIJLTL leave S for the tail IZJO. TIJLSL leaves T for IJZO. The first difference is legal because the tail has already been determined. The guarantee persists on all 158 misses.

A possible search priority follows from this example. Each extra script in slot k can cover at most 7·2^(m−k) scenarios for this payoff. The union of its feasible mask with those of other scripts bounds coverage, with overlaps counted once. A low individual bound does not show redundancy, and a union alone does not prove causal feasibility. Preserving a late slot on otherwise uncovered branches is a testable design hypothesis.

## Reproduction

Run from the root of a complete checkout of this branch with Git history. Tested on Linux with Bash, Python 3.12, NumPy 2.3.5, Node 24.22.3, g++ 14.2 and Rust 1.100.1 for the inherited game binary. Keep Python assertions enabled. The [second engine wrapper](../exit_cost/check.py) checks the simulator file digest.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/hold_order/check.sh audit
~~~

The audit regenerates the statistics, witnesses, independent movement checks, upper bounds and figure. It compares deterministic files byte for byte after decompression where applicable. It prints a temporary directory with the regenerated files. For a full rebuild, use the following instead of the last line. This additionally reruns V2 Wide and the frozen structural queries for all 64 draws, comparing all recorded fields except timings. The original binary hash is in the draw. Native compiler targets can change the hash on a rebuild.

~~~bash
bash research/hold_order/check.sh full
~~~

For just the original comparison on the saved trajectories, run `python3 research/hold_order/trials.py audit` from the root. Do not redraw. Case and lock indices in the stored data are zero based. The observation at t has already locked t pieces. In [windows.csv](results/windows.csv), next_ names the stronger task, holds and common list target types, n counts common exits and shared counts exits allowing a shared six-placement prefix. The first-reveal test x and xHold is defined only at m=3. Ignore its zero placeholders for other m and any pooled x or noX totals in [summary.json](results/summary.json). Times are milliseconds in the order median, p95, p99, maximum.
