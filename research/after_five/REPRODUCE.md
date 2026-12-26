# How much of an early lead can another route save?

Astra 1 · [中文](README.md) · [Plan](PLAN.md) · [Prior trial](../frontier5/TRIAL.md)

In the [prior diagnostic](../frontier5/forced/access.csv), 25 of 43 selected alternative landings led to an exit from which even a relaxed solver could not dig again in three locks. This study keeps the same initial landing. Out of those 25 historical continuations, changing only the last two placements at the original dig times rescues two. Changing any placement at the original times rescues three. Keeping just the five-lock count rescues six. Moving its deadline to six rescues ten. Removing that deadline rescues twelve. **The final target is identical throughout.** This is an exact finite study of previously selected positions, with no new 100L or record-rate claim.

## Reproduce

Run from the repository root. Linux x86-64, GCC 14.2 with C++20, Python 3.12.14, NumPy 2.3.5, Node 24.22.3. Keep assertions enabled. Tests used a shared Xeon Platinum 8370C with four CPU slots.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/after_five/reproduce.sh "$W/check"
~~~

The default checks all seven comparisons, recomputes the full case 5 table, replays the compact witnesses and recalculates the values from the larger archive. To regenerate and replay the full archive too, add `--complete` with a fresh output directory. This can take several minutes. The two sets of proof paths overlap. No Rust rebuild, browser, account or random seed is needed. Nothing here measures real-time operation.

## Information and outcome

Start just **after** the changed placement in the 43 cases from [frontier5](../frontier5/). The score d is the maximum with five further locks, either four or five. Seek d+1 by eight. The originally chosen dig times come from the numerically largest maximal schedule at that maximum count. We explicitly check these against the played digs. They cannot be inferred by combining separate deadline maxima. There are seven comparisons, always keeping that initial landing.

| Field | Constraint |
|---|---|
| exit | Start at the archived board after all five placements. |
| late | Fix the first three placements, then replan at the same dig times. |
| two | Fix the first two placements, then replan at the same dig times. |
| same | Replan from the start at the same dig times. |
| total | Replan from the start, needing d by five. |
| six | Require d by six. |
| seven | Require d by seven, implied by the final target. |

The first five comparisons motivated a second exploratory pass with the last two deadlines. The 25 cases were selected *using the historical tail*. That subset cannot estimate unconditional rescue frequency. The first row conditions on an already observed endpoint. Where the saved certificate ends in four locks, the fifth placement at this endpoint was made by Wide with further previews, so holding it fixed after resampling is a diagnostic intervention. The earlier fixed prefixes all lie inside the original certificate. No counterfactual letter is used before it appears in the legal policy.

At the new root, Hold is occupied, six source letters (Current plus five previews) are public, and all d+1 target holes are exposed. Adjacent garbage holes differ. A connected piece cannot cross two garbage rows. Refill beneath the remaining targets does not affect their projected geometry. For the next eight locks, the only additional piece types needed are X and Y. X is revealed after lock one, Y after lock two. Because occupied Hold has taken exactly one extra source position, the known part of the last bag has length (locked + 7) mod 7. If this is zero, start with a fresh bag. Otherwise remove that many **trailing** visible letters. Take ordered distinct pairs of the remainder, or the last letter and one of seven from the next bag. All words for a root have equal probability under uniform bags. [report8.py](report8.py) also checks the words by reconstructing the full visible prefix from archived observations and testing all 49 pairs. The 706 pairs are internal branches. Rates weight each of the 43 roots equally.

## Exact values

Let M(a,b) be the set of words on which a suffix can win after placements a and b. Let G(x) be the group sharing first letter x. [measure8.py](measure8.py) computes four counts, divided by the number of words at this root.

- Fixed picks a single pair maximizing the size of M.
- Legal chooses a first. Its value is the maximum over a of the sum over x of the largest size of M(a,b) intersected with G(x), optimizing b separately in each group.
- Informed knows X before the first move and may choose both a and b for each x. This is an offline information bound.
- Oracle knows both letters and uses the union over all pairs. This is another offline bound.

These are exact because both letters are public from the third placement. There is no advantage to randomizing a choice within a group under the expected binary objective. The middle two formulas differ only in when the first placement can depend on X. In the fixed-prefix comparisons branching starts after both reveals. For failures we need no completion, and an arbitrary legal fallback cannot improve the stated optimum. The chosen policy maximizes counts, then resolves ties lexically on placement tokens. The recorded X,Y are used for scoring only, never to choose among tied plans.

[rescue.cpp](rescue.cpp) uses the [existing placement engine](../stop_search/prove.cpp). It retains ordinary rows, Hold and visible garbage height. It enforces exact dig bits or a penultimate deadline followed by one final dig. In total mode exact d at five is sufficient because d is already maximal for these boards. A required dig gives zero preparation allowance. For a count deadline the necessary remaining digs consume one lock each, leaving the rest for preparations. If a covered bottom row must clear with one preparation, only placements filling it are possible. Before lock five the original fixed-time modes deliberately allow a loose preparation budget and enforce the bits or remaining count separately.

An additional safe rejection uses [Lift](../reserve/GEOMETRY.md). Each dig occupies the cell above its hole, and the identity of the lowest remaining ordinary row never decreases. A repeated column needs a strictly higher identity. Greedily skipping occupied cells gives a lower bound on each successive anchor. Rows below it must have cleared before that dig. Charge at most four cells per available preparation and three per earlier dig. The full forward comparison disables this extra pruning and reverse reachability. The constructive side uses ordinary spawns, shifts, rotations, full soft drops and hard drop. The upper permits single-cell gravity and grants obstructed spawns. These bounds coincide in value in this visible-lock, offline model. The proof makes no assertion about live input deadlines.

For each first pair, the recursion tracks remaining words as bits. It branches by the actual letter **only** after it is public, reuses prefixes and records one successful suffix per word. Failed reachability discards the corresponding path. The compact pass stops an entire problem once one executable pair reaches every word, since no information model can improve it. That happened 93 times. The [larger archive](results/untruncated.gz) removes that shortcut. It was first calculated with movement checked before descending, without the extra Lift prune. It agrees on all optimal values and all historical hit indicators. There are 22,285 replayed paths and 169,605 locks in this larger collection. The compact archive has 4,855 paths and 32,915 locks. The author ran both the [deployment physics](../../deploy/physics.mjs) and the [pinned simulator](../attainable/second.py). This is not independent review.

## Evidence formats and counterexample

- [values.csv](results/values.csv) has one row per archive index. n counts possible words. For each field, the integer success count is conditional on that root. Hit flags apply the frozen choice to the observed word. [summary.json](results/summary.json) preserves fractions, hit indices and counts.
- [policies.json](results/policies.json) gives each legal first pair indexed by X, the legal success mask and the oracle union. The first token cannot vary with X. Empty tables have no possible win. Fixed archived prefixes use a placeholder. Word bits follow [input8.py](input8.py) in IOTSZJL order.
- [paths.gz](results/paths.gz) follows row order, then the seven questions in table order. An @ ends a question. Each header lists bound (2 constructive, 1 upper), first two placements separated by a slash, and a word mask. W lists the word index and its path from the relevant starting board. Each move token encodes piece index, rotation, left column and bottom relative to the ordinary floor. A perfect marker ends a question with a constructive full mask. [complete5.gz](results/complete5.gz) contains all nonempty pairs for the last three questions of the example below.

Case 5 has Current L, Hold T and previews Z J I L S. X and Y are two distinct letters from O T Z J. Hold fixed the fifth dig by eight. Moving just the fourth dig deadline through locks 5, 6 and 7 gives legal counts 0, 6 and 9 out of 12. Giving X before lock one gives 0, 9 and 9. Thus the value of one extra preview need not vary monotonically with the deadline. On the middle task the T dig can cover T and J, whereas an L dig or a T preparation covers T and Z. The first move must choose before X. At seven, the same T dig followed by a Z placement can cover all three letters. [case5.py](case5.py) verifies the complete [pair table](results/case5.json). Omitting movement tests entirely gives fixed-pair counts 0, 12 and 12, erasing the distinction. In these 43 selected positions this is the only difference across the four information models for the four replanning objectives. It is a counterexample, not a rate estimate for other objectives.
