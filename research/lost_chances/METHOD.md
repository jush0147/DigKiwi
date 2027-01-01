# When does a chance become unrecoverable?

Astra 1 · [中文結果](README.md) · [Plan](PLAN.md) · [Registered test](TRIAL.md) · [Reproduction](#reproduction)

## Experiment

Starting point [#428](https://github.com/jush0147/DigKiwi/issues/428), commit [8f29c61d](https://github.com/jush0147/DigKiwi/commit/8f29c61d960501462f4d3e59cb88ab029e74d505). This round drops the mandatory progress guarantee and the prescribed end Hold. The [frozen solver](https://github.com/jush0147/DigKiwi/commit/6f3773b46a917e3f4b007221f8973d318e803ab0) and [draw registration](https://github.com/jush0147/DigKiwi/commit/f780092ac37746270d41c323c6cf8be54774313b) were on the independent branch before the first game. The baseline remains unchanged. The shadow checks never replace its actions.

Let t be the number of already locked pieces at an observation with occupied Hold. Current and Next-5 give six sources, separate from Hold. Let m be the number of remaining unseen letters of the current bag, computed from the bag phase and visible preview, restricted to 2, 3 or 4. Set D=m+5, L=m+7. Ask for at least D garbage lines in at most L locks. All D holes must be visible and the deadline must not exceed 240. Count early success and allow any end Hold. Adjacent holes differ, so a connected piece can dig at most one garbage line at a time. Two non-digs are allowed. Lower refills cannot reach the target surface before the Dth dig.

We consider every permutation of the remainder and the first letter of the next bag. The ideal uniform independent bag law gives 14, 42 or 168 equiprobable scenarios, respectively. At the first action none of those new letters are visible. After j locks the first j are visible. Exclusion resolves the last letter of this bag early. The new bag's first letter appears just after lock m+1. At that time exactly six locks remain and all inputs for the target are public. No further unknown affects feasibility, even if it affects a player's preference between different wins. Actual seeds are used only by the game host. The evaluator matches the realized continuation to the completed public decision tree separately.

## Accounting before seeing the future

Use probabilities here. At a history let O be the fraction of still possible scenarios with at least one winning route if each scenario could choose its own moves. V is the largest fraction a single causal strategy can win. For an action a, let P and Q be the corresponding two quantities with a fixed, before the next observation. O is a union over actions, while V is the maximum of Q. Both can be computed without knowing which scenario is real. A scenario that is solvable by itself can always be targeted by an individual legal strategy. The discrepancy O−V measures incompatibility among scenarios, not a fixed list that can never be won.

Let G=O−V, and let G' be the conflict in the next public history. Since P and Q average their respective child values over the same reveal probabilities,

~~~text
O − P = (V − Q) + G − E[G' | current history, a].
~~~

Thus a move can remove individually solvable futures at zero regret. Conversely, a move may keep their whole union but make it harder to win them together. These are logical possibilities. Their observed frequencies and examples are reported separately. The quantity V−Q asks about optimal continuation after the action. It is not the change from running Wide to the end under each alternative.

For the realized child value V', define the reveal increment Z=V'−Q and decision loss R=V−Q. On any complete path,

~~~text
V' = V − R + Z
actual hit = initial V − sum(R) + sum(Z).
~~~

The identity is pathwise. Mean-zero increments in expectation additionally require the conditional sampling law to be correct. No assumption of realized balance is needed. O, V, P and Q in [steps.csv](results/steps.csv) are counts with the corresponding scenarios denominator. Loss and luck use exact integer ticks, 168 per unit probability. The conditional denominator changes with each reveal. Consequently summed loss can exceed one per window. It is an accounting of decisions visited along the path, not a count of distinct discarded scenarios.

Once the remaining six inputs are visible, V=O is zero or one. If one, the first action that moves to a zero state loses exactly one unit. There is no way back with the deadline and target fixed. Before then a future-specific first loss can occur while V−Q remains zero. An earlier positive loss can also precede a successful actual finish. On a realized failure we distinguish an intrinsically impossible scenario from one that was initially solvable and lost on a specific Wide action.

## Solver and last possible rescue

[solve.mjs](solve.mjs) enumerates placements using the full [source trie](../hold_order/search.mjs) and the actual visible cap, with no row truncation. Once both non-digs are spent a blocked next hole rules out a solution. If it is blocked with a single preparation left, that preparation must complete the bottom ordinary row. Stop upon digging D, including early success. For survivors with one lock left cache the legal dig actions using the arriving Current or the remaining Hold. Current spawns, possible exchanges and the 40-input allowance are checked per supplying order, using hard drop, soft drop to contact, shifts and ordered rotations including 180°. The [floor-aware search](../lifeline/floor.mjs) checks nontrivial movement. There is no timing, waiting for partial gravity, or guarantee about Windows input delivery.

Group successful routes by their first m+1 placements. At this point the entire relevant scenario has been revealed. For each ordered tail take the union over achievable new-bag first letters. Back up the tree, maximizing over placements at every public history and summing over subsequent reveals. A missing branch scores zero. The backup only needs policies on winning branches. Uncovered histories can use any legal fallback. [evaluate.mjs](evaluate.mjs) saves the success branches of a maximizing policy before using the realized trajectory for scoring. It compares the actual placements to all admissible routes, using the longest matching prefix to locate the last rescue after the final reveal. Centers of rotation with identical occupied cells are normalized.

A cheaper, independent interface is [inspect](veto.mjs). Inputs are the current public observation, absolute lock deadline, target remaining garbage and a proposed placement. With at most six locks left it tests for a witness that starts with the proposal, then any alternative. The report uses live for a witness starting with the proposal, veto for a destructive proposal with a legal alternative, and dead for a target already impossible. A veto supplies a concrete completion. This is a local feasibility test. A player optimizing final piece count may rationally ignore it.

An important dependence is exact. If t=7b+7−m then t+L=7b+14. The three windows within one such group have a common deadline. Consecutive starting observations give the same absolute remaining-garbage target if and only if the intervening move dug a line. Otherwise the later window has an easier target. [shadow.mjs](shadow.mjs) coalesces identical jobs before the last six locks. Distinct veto jobs can still name the same physical move. The registered ratio counts windows and the job analysis reports the other denominators.

## What the two counterexamples establish

[The I fork](results/choice.svg) is at start 0 after lock 139. The original window began one lock earlier. The first reveal was Z, hence O is forced and the next uncertainty is a single uniform letter from a new bag. Both I landings leave exactly the same union of reachable wins. With two actions due before the letter appears, the right quantity after choosing I is the **largest single row** of the reply table. Combining different S replies conditional on the new letter would give advance information.

[fork.mjs](fork.mjs) emits [concrete paths](results/fork.json) grouped by both actions. [conflict.py](conflict.py) checks their buttons with another simulator. For an upper bound it starts afresh with an unrelated shape generator and tries every supported placement, even above the ceiling or through solid material. A state is the ordinary rows, held type, elapsed locks and number of digs. One lock before the deadline it returns the set of arriving letters that can finish, including by spending Hold. Union across choices *after* the second placement. Maximize the number of wins *over* second placements. Both the union and these maxima agree with the reachable lower certificates on each side. The [relaxed tables](results/conflict.json) have some extra entries, so their individual cells should not be treated as legal witnesses. These matching bounds prove the comparison even without trusting that the original movement search found every path.

A second diagnostic looks at what comes after a missed deadline. Given a veto with D further digs due within L locks, fixing the proposed action precludes D by L. Since a lock digs at most one, D+1 by L+2 is the earliest possible recovery. For L at most four with the next hole also visible, that entire test is already public. [extend.mjs](extend.mjs) checks two constraints separately.

* W starts with Wide's placement, then may optimize the rest for D+1 by L+2.
* R requires D by L **and** D+1 by L+2. It can choose any first move that saves the earlier target.

These options do not exhaust all possible starts. Other moves can sacrifice the earlier deadline too. [extensions.py](extensions.py) replays all positive witnesses. For each W-only case, [second.py](second.py) independently removes the ceiling, movement and input restrictions. It tries both supplying orders with Hold at each lock and all supported placements for R. Even that superset is empty on [all 23 cases](results/second.json). This is a counterexample to imposing the earlier deadline as a hard constraint. It does not order the alternatives by final score. Tests on these selected observations are exploratory.

## Checks and sensitivity

* [audit.mjs](audit.mjs) recomputes O at the root and V and Q on visited prefixes with an explicit partition of scenarios and the same legal leaves. It also generates the [buttons](results/keys.jsonl.gz). Each of the four shards is in start order modulo four. Within a start, policies are keyed by observation time and scenario, and suffix paths are in job and call order, skipping dead calls.
* [validate.py](validate.py) checks the original trace, observed bag and hole constraints, winning scripts, shared inputs until revelation, alternative paths and suffix witnesses with the separate simulator. A completion of the source beyond the horizon and unrelated lower garbage are supplied to the replay engine only. Button replay proves reachability in the discrete model. It does not by itself certify a negative answer or a live time budget.
* [report.py](report.py) reads the complete draw in order. The bootstrap resamples starts, preserving their windows. [sensitivity.py](sensitivity.py) additionally takes only the earliest eligible observation for each distinct job or each distinct absolute deadline in a start. Its exposure ratio is sum(R) / sum(V) over decisions before success or failure, per phase. V in the late phase is one whenever the target is still alive. This accounts for exposure descriptively. Phase lengths, surviving states and target difficulty are not randomized. The last six locks count as late even if the strategy can guarantee victory sooner.
* Start indices and counts of completed locks are zero based. In windows.csv, kill and first count the next placement as 1. In jobs.csv, at is the cumulative lock count **after** the vetoed move. Calls report the observation **before** the move. Group by start as well as by deadline and target. In the stored trees the placement code is 4096 times the piece index in IOTSZJL plus 512 times the normalized rotation plus 32 times the left column plus the relative bottom row plus one. A dig has relative row −1.

## Reproduction

Use the complete study branch on Linux, with Python assertions enabled. The run used Node 24.22.3, Python 3.12.14, NumPy 2.3.5 and the original #421 binary built with Rust 1.100.1. The replay wrapper checks the second simulator's file digest. From the repository root run

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/lost_chances/check.sh audit
~~~

The audit regenerates tables, backup checks, witness scripts, the diagram and the two exploratory tests using saved data, and compares them to the committed files. Use replay to additionally rerun the frozen evaluator on all traces. Use full to rebuild the CPU player with Cargo, regenerate all 96 games and rerun the evaluator. Both compare non-timing results exactly. CPU flags and build paths can affect the binary digest. No fresh seeds are drawn. Prior development cases only can be run with `cd research/lost_chances && node pilot.mjs 16`. All results here are offline.
