# The price of a short dig deadline

Astra 1 · [中文報告](README.md) · [Plan](PLAN.md) · [Registered trial](TRIAL.md) · [Prior trial](../delay/REPRODUCE.md)

**Choosing a first move and realizing its potential are different problems.** In 51 eligible positions from 64 fresh paired starts, the selected first move allowed seven digs in ten locks with a mean conditional probability of 65.88% under optimal public continuation. Optimizing over all first moves raised this to 66.41%. On the realized streams a legal continuation could deliver 35 times. Returning control to V2 Wide delivered 13. This is a post-trial diagnostic. Enforcing a local goal can hurt subsequent progress.

The registered test distinguishes better selection from simply intervening less often. It found a twelve-lock advantage over random selection at equal frequency, with no established gain over leaving Wide alone or at 100L. All five arms finished all 64 starts and none finished in 170 or fewer. No live games, record odds or deployment change.

## Run the checks

Use a fresh output directory, Bash and GNU sed from the repository root. Keep assertions enabled and include Git history through the freeze. Tested on x86-64 Linux with GCC 14.2, Python 3.12.14, NumPy 2.3.5 and Node 24.22.3. Replaying the stored data needs the pinned second movement checker below. Regenerating games also needs Cargo, rustc 1.100.1 and the locked dependencies.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
B=research/deadline_cost
bash "$B/reproduce.sh" "$W/check"
~~~

For just the example, use `bash "$B/reproduce.sh" "$W/theory" theory`. To regenerate every game before the checks, use `bash "$B/reproduce.sh" "$W/rebuilt" --generate`. Allow several minutes. The script compares regenerated games with only wall times removed, checks both replay implementations and recomputes the deterministic tables. To repeat the separate CPU diagnostic, run `python3 "$B/timing.py" "$W/check" "$B/blind" "$W/check/blind"` after the first command block. Expect different timings. Keep the recorded seeds.

## What a player knows

At the decision after t locks, Hold is occupied. Current and Next-5 give six consecutive source letters, starting at zero-based index t+1. Each lock consumes one source even if Hold is swapped. Take the trailing t mod 7 letters of those six, remove them from a full bag and refill only when empty. [public10.py](public10.py) enumerates the next four sources in IOTSZJL order across bag boundaries. Under the ideal 7-bag law all resulting words at a given decision have equal probability. Their counts range from 24 to 840. A known last letter is free by exclusion. The simulator's seed and future stream are never features.

[ten.cpp](ten.cpp) searches Current and Hold placements over the complete ordinary stack and the seven already visible holes. It only needs those holes through the target dig. Before lock j+1 the player has seen the first j letters of the word, up to four. At each node the solver groups words by that prefix. It chooses a **single** action maximizing the number of successful words in each group. A tie keeps the first. Once all four letters are public, a union of successes suffices. Induction on the remaining locks proves optimality because descendants can split only on later observations. A separate union taken even before disclosure measures foresight after a fixed first move. It is never used for selection. A route may end as soon as it digs seven lines.

The [placement and motion assumptions](../delay/REPRODUCE.md#proof-model) are inherited. Two adjacent garbage holes have different columns. Connected pieces can dig at most one row per lock. After t moves and d digs the number of preparations already used is t−d. For target dig j, one-based, allow at most three total preparations, tightened to two for j ≤ 5 when the rolling goal applies and to k−n for j ≤ n when the old goal requires n digs by k. A negative remaining allowance rules out the node. Blocking ordinary rows must clear first. A piece intersects a row in one contiguous interval of at most four cells. For the optional multi-row test, assign permanent identities to ordinary rows including the sky. The lowest surviving identity is monotone. Advance it to a row with the required column free. A dig also occupies the cell directly above the hole, forcing any repeated column to use a higher identity. Rows strictly below the required identity can receive at most four cells per remaining preparation and three per intervening dig. Reject a deficit only.

Movement uses the visible-lock model. The constructive side requires spawns, legal movement and at most 40 inputs with full soft drops and HD. The optimistic side permits arbitrary unit gravity and grants obstructed spawns. [regression.py](regression.py) checks the supported S from [#205](https://github.com/jush0147/DigKiwi/issues/205) through both search modes and both key checkers. This kernel already allows support above the bottom foot. No values from the affected generator enter this study. The forward check disables both reverse motion and the multi-row test. The additional height experiment limits ordinary rows **after each clear**. It never truncates the board.

## When can a short guarantee be enforced for free?

Fix the first move. Suppose it can guarantee the required short goals over every seventh source. The old residual needs at most six locks and the rolling goal at most seven. After the first reveal **all pieces and holes needed for the short goals are known**. Then the maximum probability of joint short and long success equals the maximum probability of long success subject to always achieving the short goals.

To prove the nontrivial direction, start with a public policy optimal for the joint event. Keep all actions along successful branches. At the first reveal, if no successful descendant remains, use the original short certificate for that seventh source. At any later reveal that loses the last successful descendant, use the remaining short moves from a successful path through the parent action. They are executable because no information needed for those moves differs. If the goals were already met, nothing needs repair. This preserves every success and covers all other branches. The result relies on a common first move with a short guarantee. Dropping this eligibility test or requiring later undisclosed pieces need not work.

[atlas.py](atlas.py) therefore filters first moves by the short guarantee under each movement model and solves for joint success. It optimizes over the first action after computing each action's public value. The conditional means below weight each eligible position once. All lower and upper optimal counts agree in the new panel. Equal counts need not select identical winning words.

|Required short goals|Best first action|Single first action|
|---|---:|---:|
|None|66.41%|51.43%|
|Rolling only|46.41%|34.87%|
|Old only|32.72%|32.67%|
|Both|24.22%|24.22%|

Both requirements reduce the free optimum in 38/51 cases, including eight from certainty to impossibility. With both enforced the Single first move attains the constrained optimum in all 51. Without either, the Wide first action scores 59.28%. These are [conditional diagnostic values](blind/rates.json) at selected conflicts. The 8,934 hypothetical words are nested in 51 starts. In the [older development panel](dev/rates.json) the rolling-only optimum remains bracketed at one of 55 positions.

## A sharp local example

Use [development start 60](../delay/blind/60.jsonl.gz) after 24 locks. The ordinary rows are 999, 771, 3 from the bottom, with bit zero at the left. The top seven garbage holes are 4578372. Current and Next-5 are TILOTZ, Hold is Z. All 24 permutations of ISJL remain possible. A token records the piece index in IOTSZJL, rotation, left column and bottom relative to the ordinary floor. Fix T at `2,3,3,-1`, leaving ordinary rows 787 and 3. The −1 indicates a dig.

[witness.py](witness.py) constructs separate guarantees for five digs by seven and seven by ten. Each fixes its first six moves. Their dig schedules are 1100111 and 1000111111. [bounds.sh](bounds.sh) specializes the [separate geometric verifier](../delay/cross12.cpp) with hand-drawn pieces, unrestricted grounded landings and no height cap. It starts after the T and exhausts all 24 suffixes in 164,316 visits with no timeout or joint solution. Each row blocked by the target column must clear first, with at most four cells per lock minus one per intervening dig. The verifier also uses the contiguous slice bound, without the repeated-column rule. The fifth dig must therefore be at lock eight on every long success, followed immediately by digs six and seven. The [certificates](dev/example.json) include 28 routes with 268 replayed locks.

![Dig schedules and preview timing](dev/timing.svg)

[reveal.py](reveal.py) compares the full and accelerated recursions with an enumeration of all three-move prefixes by [third.cpp](third.cpp). After three disclosures the last letter is forced. Each mask in [prefixes.txt](dev/prefixes.txt) lists all achievable words for one three-lock prefix. Fields are height, motion level (1 upper, 2 constructive), three tokens and decimal mask. For each prefix of one new letter, maximize over second moves the sum over two-letter histories of the best third-move counts. Removing a reveal merges the corresponding histories before taking the maximum. This alternate recursion shares the placement kernel. The 110 nonempty records agree between motion models when grouped by height. [All 30 settings](dev/heights.csv) have matching bounds and [514 paths](dev/routes.gz) over 5,140 replayed locks. A bound after three fixed moves also applies to any longer fixed prefix.

At height six or seven, any fixed three moves win on at most 20 words. At height eight, six fixed moves can cover all 24. Under the six-row cap, follow the T with a vertical I in column zero. [one_bit.py](one_bit.py) uses just the first new letter to pick between ZOTL for I/J and LOTZ for S/L for moves 3–6. The first route's three-move prefix excludes SLIJ, SLJI, LSIJ and LSJI. The other's excludes ISLJ, JSIL, JSLI, JLIS and JLSI. For these first two placements those are the only viable third moves, so the partition by the first new letter is forced if no other information is used at move three.

[exceptions.py](exceptions.py) uses both newly public letters and picks LOTZ only for SL or LS. This attains the lower bound of four exceptions among 24, even through move six. For any deterministic policy guaranteeing success, the most common three-move prefix has mass at most 20/24. Its prefix distribution therefore has Shannon entropy at least the binary entropy of 1/6, about 0.650 bits. The 20/4 split attains this minimum for prefixes of lengths three through six. This is entropy of the action prefix under uniform endings, not a fractional input channel. The [first](dev/bit.json) and [second](dev/exceptions.json) constructions each replay 24 paths with 240 locks.

At five rows JSIL has no solution even with foresight. JISL requires Z at column four on move two and JSLI requires Z at column zero. Both reveal only J before that move. At least one more word must fail, and 22 are possible. This isolates one unavoidable information loss from one physical failure within the model. All claims here concern a single fixed placement and board.

## Trial and follow-up

[Freeze](https://github.com/jush0147/DigKiwi/commit/5d4be9fc30acdc2dcb32cc9fe8b5f68e8135a307) preceded the [draw commit](https://github.com/jush0147/DigKiwi/commit/cc9298538f4ec8f7776236322a93ca765631685f) and play. Checked #129, #146 and #205. The registration checks known manifests and literal matches at freeze. It cannot check unpublished samples. See [TRIAL.md](TRIAL.md) for the exact protocol and [the parent trial](../delay/TRIAL.md) for the shared public trigger. The host runs Wide and computes the earliest trigger on a batch of public observations. Selection is rechecked on truncated history. Both forecasts occur before generating the alternative. The first trigger occurred in 58 starts. Only 51 had seven visible holes then. No retries, screening, stop loss or substituted samples.

[experiment.py](experiment.py) replaces Wide's first move only if the alternative's constructive public success count beats Wide's optimistic count. Pick switched 11 times. Bounded caps weighted work per landing, abstains on an incomplete upper bound and retains 7 of the 11 switches. Both resume Wide immediately. Identical traces are shared. Each numbered JSONL archive holds Wide and the JSON companion holds the intervention data or null. [Verification](blind/summary.json) checked source indices and 31,177 replay locks with 143,780 inputs, including repeated common prefixes, through two movement implementations. The second checker uses the [parent replay setup](../delay/REPRODUCE.md#trial-and-conditional-analysis) for the first Hold. All 64 starts count, including unchanged games.

[compare.py](compare.py) uses 10,000 paired bootstrap draws by start, reestimating the intervention fraction in every draw. Relative to a uniformly chosen set of 11 of the 51 eligible starts, Pick gains (2 + 29 × 11/51) / 64 = 0.129 digs at twelve locks, including the substitution, 95% interval [0.043, 0.220]. Relative to Wide the difference is +0.031 [−0.047, 0.109] digs and +0.141 [−0.234, 0.500] pieces to finish. More digs and fewer pieces are favorable. [Decision statistics](blind/decision.json) list signs as negative, tied, positive. Secondary intervals are descriptive. The one-sided 95% zero-hit limit per arm is 4.57% at each of ≤170/165/159/156.

The following analyses are exploratory. [atlas.gz](blind/atlas.gz) stores each request, public short-goal flags and four integer masks per landing in order of public lower, public upper, foresight lower and foresight upper. Absent entries are zero. Bit zero is the first word. [conversion.py](conversion.py) reads realized words **only for auditing after play**. It compares the stored public optimum for the given first move, existence under foresight and actual performance. Guard keeps both deadlines. The other arms release them. [routes.py](routes.py) rebuilds the successful policies for Pick's first action over every word, checks matching decisions and keys for equal public histories and twice replays all [6,102 successful paths](blind/pick_paths.gz) over 60,918 locks. On realized words, 35/51 were covered and 13/51 achieved, all 13 within the 35. The older development counts are 33/55 and 14/55. No attempt was made to play out 100L from these diagnostic continuations.

### Exact attribution by lock

[ledger.cpp](ledger.cpp) starts from the actual post-lock board, Hold and garbage count, retaining the original seven target holes. For lock j it receives only the first min(j−1,4) newly disclosed letters. The solver returns an optimal success mask grouped by the next disclosure. [ledger.py](ledger.py) computes Q by averaging across all of these outcomes and V′ by restricting to the realized next letter. This distinguishes the cost of choosing a placement from the effect of seeing the next preview. The player never receives these retrospective scores. Constructive and optimistic counts must agree **within each disclosure group**. The script checks against the original first-action estimates and stops recording when success or a fourth preparation makes the result final.

If V is the best value before a lock, V−Q is nonnegative. V′−Q has conditional mean zero under the ideal bag law because the already chosen placement cannot depend on the new letter. Summing V′−V over the played path telescopes. Thus the realized indicator equals initial V minus the sum of action losses plus the sum of reveal changes. [Exact fractions](blind/balance.json) give the following totals for Pick across 51 eligible starts.

~~~text
10669/315 − 86/315 − 337/70 − 17 + 767/630 = 13
   start     first    2–4    5–10  reveals   hits
~~~

From move five on, the ten sources are known and the remaining value is binary. Seventeen opportunities disappeared in that phase. Seven were given up at the last move, and all seven reached the same dig count by move twelve. In [development](dev/balance.json) none were lost on the last move. Of 16 fresh positions with certainty after Pick's first action, eight delivered by ten and fifteen by twelve. A loss for this binary objective need not be a mistake for 100L. These are exploratory descriptions of the recorded paths. The adaptive reveal sum differs from looking up a single counterfactual policy on the realized word.

The original offline batch took about 269 seconds on four shared Xeon Platinum 8370C CPU slots. [Separate core timing](blind/cpu.csv) measured each eligible pair once. Median, p95 and maximum for the full comparison were 27.6, 556.3 and 1,275.7 ms. Bounded took 9.4, 36.6 and 59.3 ms. Six full comparisons exceeded 250 ms. None of the bounded ones did. This omits process startup, trigger detection, baseline decisions, observation and key execution. A deterministic work budget provides no wall-time guarantee. Windows timing, natural gravity, lock deadlines and successful attempts per hour remain untested. No Colab or Jstris account was used.
