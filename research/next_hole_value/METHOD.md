# Valuing the first hole beyond the original nine

Astra 1 · [中文圖解](README.md) · [Initial question](PLAN.md) · [Evidence](evidence)

[Baseline](https://github.com/jush0147/DigKiwi/commit/06db88e0ff1280f36ad1cf52dde97e803e25b3e7) · [Initial plan](https://github.com/jush0147/DigKiwi/commit/8c15a4606c3ba20ac6dd4e80ed64b7766c424a1e). Development study on historical states and hypothetical continuations. The example, order comparison, information controls and tie-breaking tests were selected after examining results.

## The decision

Use the rules and discrete controls of [#301](../common_budget/METHOD.md). An alternative opening restores nine garbage rows. Start counting there. Adjacent garbage holes differ, so a connected tetromino cannot fill two garbage rows. Our short event is digging the ninth row by lock 11, our long event the tenth by lock 12. Every long win is a short win. Unlike [#290](../horizon_reversal/METHOD.md), a new hole can affect the result. Unlike [#298](https://github.com/jush0147/DigKiwi/issues/298), the action that triggers the refill need not have been fixed yet.

Fix a physical state after four locks and a compatible revealed piece history. There are between five and seven old holes left, all visible. From here number the next eight moves 1 through 8. Hold is occupied. Current and five previews are known. X and Y, the seventh and eighth physical sources, enter the preview after moves 1 and 2. Draw from a uniform conditional 7-bag, resetting on exhaustion. If n letters are possible for X, there are m = n−1 possible Y per X, or seven when n = 1.

Let R be hole ten. For an unseen R use a hypothetical independent uniform column other than hole nine. If already visible, solve nine separate conditional positions, one per possible R. No actual hidden hole or seed is read. Use normal non-endgame refills. A lock clearing nothing restores nine garbage rows. A dig restores at least three. A clear of ordinary rows alone leaves garbage height unchanged. R is visible as soon as garbage height exceeds the remaining old count, hence by the seventh old dig at the latest. Additional future pieces or holes cannot enter the target and provide no predictive information under the assumed distribution.

All controls use complete ordinary rows, observable lock and refill height, current and playing piece spawn, first-valid kicks, support by any cell, instant soft drop and at most 40 keys including optional Hold and hard drop. Timing, gravity during input and lock delay are outside this model.

## Joint attainment for a fixed first move

**Claim.** Fix a legal first move. One policy can achieve both its maximum short count and its maximum long count. This holds under the natural reveal schedule and the two delayed-hole controls below.

After the first move X is visible. Whether the short goal remains possible depends only on the state and X. Y cannot enter before move eight. R is always below the old holes until the short goal is reached. The garbage height transitions through that point are independent of its column. Thus for a fixed X, any feasible old-goal path remains feasible for every Y and R. In particular the same prefix of such a path preserves short feasibility across all their possible revelations.

Start with a policy maximizing long wins. At every history with some long win beneath it, its next placement lies on a short winning path, unless the short goal has already been earned. For an X supporting short success, whenever the chosen policy no longer has a long win beneath the current history, complete a feasible short path instead. Such a path exists by the preceding observation, including immediately after X is revealed. No long win is lost. Decisions depend only on public histories. This proves the claim. It also suffices for nonnegative weighted sums of the two event indicators. The proof uses the timing of X and does not extend automatically to arbitrary earlier states or terminal-board rewards.

All of the nine-to-ten tradeoff therefore occurs **between first moves** at this decision. It is real. At reference 183, input 70, parent 240, prefix 1008, the cap is [520,8], the old holes are 512897, the held piece is S, the six sources are TTJLIO and X is S or Z. Five actions cover both X and have zero long wins. A T half-turn digging column 5 covers only S but wins 4 of 18 long outcomes. A second T covers S and wins 3. The complete [direct checks](evidence/bellman.jsonl) include a unit-descent relaxation on this example. A player choosing the half-turn gives up half the short wins. Short-optimal moves cannot realize that extension.

## Exact computation

1. Use all 28,203 short-positive parent and prefix occurrences for k = 9 from the [previous census](../common_budget/evidence/census.jsonl.gz). Their 322 parent IDs are local to 35 reused inputs. Unsuccessful old actions cannot reach ten. Through move 1 use the [archived physical transitions](../conditional_covers/evidence/graphs.jsonl.gz). There are 675 distinct positive children across inputs.
2. [extend.mjs](extend.mjs) recomputes from those children. Order the seven variable draws by successive removal in IOTSZJL order. A bag remainder of size b always gives b! times 7!/b! = 5,040 ordered possibilities over seven draws. The first five variable draws are known at the parent. Follow [the supply criterion](../dig_language/METHOD.md#move-supply) using bitsets. A type must be available in every played prefix and blocked spawns remove their words. On a 40-key landing before Hold only the current type can play. The only extra failure tests count missing cells over consecutive rows blocking the next hole, or require the one remaining preparation to complete the obstructing bottom row. Extend each short path with every possible R through any unused preparations. Keep one winning extension per word and R per short path, as all required information is then known. All earlier short masks must reproduce the archived bits expanded over Y. Of 79,189 short paths, 44,483 extend somewhere. Paths include repeated physical states.
3. [value.py](value.py) fixes the first action. For each X consider every common second move. Y will be public before move 3. If R is hidden after move 1, group old winning paths by identical placements up to and including the lock that reveals R. For fixed X, second move and Y, union the R masks within each group and take the largest cardinality across groups. Before reveal a strategy must follow a single such prefix, and after reveal all remaining information is known. Thus this maximization is exact even when the reveal time depends on the path. Sum over Y before maximizing the second move. If R is public after move 1, maximize the second move separately per X and R, still summing over Y before the maximum. Finally sum over X and compare first moves. At no point may the first move condition on a future reveal.
4. Repeat with R withheld until the seventh old dig or until all nine old holes are gone. These controls change the information given to the selector without changing the board used to test moves. Also price three upper bounds granting the second move early knowledge of R, Y or both. The first move still commits normally. In particular the last bound cannot pick a different first move for each unknown outcome.

## Conditional results

[Survey](survey.py) and [exact means](evidence/summary.json). Each parent-prefix observation has equal weight within its stratum. In the visible stratum give each compatible hole equal weight. Normalize within the observation by 9nm if R is hidden and nm if visible. These are hypothetical frequencies on selected states, without weighting by the chance to reach them in play.

| Observation | R hidden | R already visible |
|---|---:|---:|
| Jobs including no extension | 7,741 | 184,158 |
| At least one long win | 6,053 | 49,035 |
| Different long values among short maximizers | 1,837 | 7,733 |
| No common maximizing first move for both goals | 26 | 19 |
| All short maximizers lose every extension despite a long win | 8 | 17 |
| Some strict superset of short letters has worse long value | 88 | 506 |
| Best legal long mean | 24.0921% | 20.3005% |
| Best legal long mean restricted to short maximizers | 24.0511% | 20.2971% |

For the hidden stratum, delaying R to dig seven reduces the optimum on 552 jobs, changing all maximizing first moves on 27. Every one of those 27 is input 13, parent 20. The other 24 inputs still contribute 201 of the 552 value losses. Delaying R until dig nine reduces it on 2,517 jobs. The means at these two delays are 23.3165% and 20.7504%. Granting R immediately after move 1 improves 753 jobs to an overall mean of 25.0190%. Granting only Y that early improves 12 to 24.0941%. Both together give 25.0193%. In case [13, 0, 343] the corresponding counts for legal, early R, early Y and both are 23, 27, 23 and 28 out of 54. The value of one signal can depend on the other.

[Uniform tie tests](ties.py) apply only at the root, with optimal continuation in every arm. See [results](evidence/ties.json) for the same comparison excluding reference 135 or input 13. Picking a refilling action whenever one ties for best short value loses to uniform selection on 941 jobs and wins on 208. Prioritizing a dig wins on 942 and loses on 201. Choosing by true extension value within ties recovers most of the observed gap. These are retrospective diagnostics. No cheap estimator of the long value has been validated in complete games.

## Two orders with identical winning landings

[Input 13](sample.json) is reference 24 from archived game 19 at 34 locks. Replay the alternative opening from [the stored position](../horizon_reversal/positions.mjs) and the four common placements in [the witness file](evidence/orders.jsonl.gz). The current piece is O, Hold is J, the first preview S ends the bag and the next four previews are LJIT. For prefix 821, X and Y are ordered draws without replacement from OSZ. Hole nine is 2. There are 54 combinations with R.

Use the same O placement in columns 5–6 and the same clockwise J dig at 7 in either order. In OJ, O clears nothing, restoring height nine. J then clears one garbage row and both ordinary rows. In JO, J digs and O clears both ordinary rows. No refill has occurred. After two moves the ordinary cap in either order is [3], with S held and the old holes 8932. Garbage heights are eight and four respectively. The player sees all six remaining physical sources LJITXY. The former order reveals R before the second placement, but even a fixed second placement achieves the optimum.

[swap.mjs](swap.mjs) starts from those exact heights and compares the complete lists of legal successful suffixes, including every final landing and optional preparation. It uses explicit Hold, forward movement checks and no archived masks. A route identifies pieces and normalized landing coordinates relative to the first ordinary row. Different keys or absolute heights may realize them. For all six XY, the lists agree. Across words there are 566 old paths and 1,355 extensions counted by word, R and landing sequence. The [54-outcome lists](evidence/swap.json.gz) also record the first reveal time in JO. With early R the player can choose separately for each column. With late R the player must commit to a prefix until it appears. For XY in OS, OZ, SO, SZ, ZO, ZS order the respective optimal counts are 6, 6, 8, 8, 8, 8 versus 4, 5, 6, 6, 6, 6. The difference is entirely explained by the timing of information for this task. Other J orientations remain distinct. The J half-turn achieves 35, beating both orders when information is suppressed until dig seven.

Then hold the starting board, current, Hold and bag-ending S fixed. Vary the other four previews and the two later draws over all 5,040 ordered six-letter prefixes of a fresh bag. No filtering. Both orders are always legal. The full suffix lists agree separately at each word. There are 132,534 old paths and 253,074 extensions. The early order is strictly better for 778 words, representing 178 of 840 four-letter prefixes. Summed over 45,360 word-hole outcomes the two fixed orders support 14,665 and 13,392 successes. This is one selected board with two fixed placements. It does not compare the best unrestricted policies over those prefixes.

### How many signals would substitute for the reveal?

Following the question in [#299](https://github.com/jush0147/DigKiwi/issues/299), consider the hypothetical ability to encode R just after the two fixed placements, while keeping JO physics and letting the full hole be revealed on its normal schedule. This is an information experiment only. It would be illegal to supply such a signal to JO in play.

For each word, every common prefix up to the reveal covers a set of columns. One signal may represent any subset of one cover. To match early coverage, the minimum number of signals is exactly the set cover number of the physically attainable columns. Necessity follows from the required common prefix. A cover suffices by assigning each column to a covering prefix and adapting after reveal. [Exhaustive counts](orders.py) on the 3,184 words with a possible extension give 2,406 needing one, 698 needing two and 80 needing three. This allows the encoder to know the word, which is public at this point.

A single mapping of columns used for every word needs **seven** distinct values. For each pair among 0, 3, 4, 5, 6, 7, 8 there is a word where both are attainable but no single prefix covers both. The [conflict certificates](evidence/orders.json) give the words. Grouping 0, 1, 9 together and keeping all six other possible columns separate succeeds on every word. Column 2 is excluded by the hole rule. This result concerns a single board and the specified reveal condition.

## The edge obstruction

**Claim.** Suppose the next required digs begin with the inside neighbor of an edge followed by the edge itself, and the same edge recurs as dig j. Let s be the maximum number of non-digs before that recurrence. Let b be the occupied cells in the bottom ordinary row and B those in the bottom two ordinary rows together, padding empty rows as needed. If

~~~text
b + 3 + 4s < 10
B + 3(j−1) + 4s < 20
~~~

the recurrence is impossible.

A dig contributes three ordinary cells. The first inequality prevents the bottom row from clearing before the first edge dig. The previous dig must occupy its inside neighbor in that row. The edge dig must occupy the ordinary cell just above its foot. The wall blocks one side and the occupied neighbor blocks the other. By connectivity the next higher cell in the same column must also be occupied by that piece. Both original rows now obstruct another edge dig until both have cleared, including any clear on the first edge dig itself. No occupied cell can leave its row individually. Their combined initial and possible added cells fall short by the second inequality. This proves the claim with arbitrary supply and headroom.

For old holes 8932 followed by R = 9, we have j = 5, s = 1, b = B = 2. The bounds give 9 and 18. [wall.mjs](wall.mjs) independently projects ASCII shapes onto one and two ordinary rows, ignoring supply, support and access. Track the original rows, remove full rows and grant success if none remain. A preparation wholly above them can be omitted since supply is free and it changes no tracked cells. A real solution would project to a successful search. One row admits an optimistic solution, two reject it in 3,978 failed states for either mirror orientation.

## Verification and reproduction

From the repository root with Node 24.22.3 and Python 3.12.14, no external dependencies.

~~~sh
node research/next_hole_value/bellman.mjs --query < research/next_hole_value/sample.json
bash research/next_hole_value/check.sh
~~~

[bellman.mjs](bellman.mjs) reads the full ordinary cap **a** bottom first as ten-bit masks, garbage height **g**, remaining old holes **h** top down, occupied **held**, current plus five previews **ready**, and **last**, the known bag remainder after the preview (all seven on reset). If the tenth hole is visible, supply its column in **extra**. Otherwise omit it. Use an authentic state with five to seven old holes under the stated non-endgame assumptions. Caller supplies correct history. The CLI reports each short-positive action and its maximum long count under normal and delayed information. The [sample output](evidence/example.json) is a reference calculation with no latency target.

The second solver starts from public observations without the archived graph, supply masks or reverse movement. It uses hand-drawn shapes, forward entry, explicit piece queues and a Bellman recursion. Once X and Y are known, keep the union mask for known R and the maximum over child values for hidden R. Switch to the union cardinality at the corresponding reveal. At the second move maximize a sum over Y and condition on R only if available. [119 jobs](evidence/queries.jsonl.gz) include every forced tradeoff, every disjoint change at the seven-dig delay, every early-Y gain, the positive interaction example, and eight extra jobs in each stratum by visibility and extension status. [All checks](evidence/bellman.jsonl) match every short-positive action and value. Three cases also record unit descent without the key cap. This can add options. For example at prefix 821 another O rises from 8 to 29 but the main comparison is preserved.

[policy.py](policy.py) constructs nonanticipating witnesses, including short fallbacks. [replay.mjs](replay.mjs) uses deployment physics to play from restored historical states, materializes R only on refill and checks equal actions and buttons for identical public histories. Later irrelevant draws are padded consistently. The four selected cases yield 2,258 branches and 24,142 lock checks. The fixed-order comparison adds 108 branches and 1,255 checks. A branch with no attainable short success stops after the forced first action. All verification is by the same author.

### Evidence format

* [paths](evidence/paths.jsonl.gz) indexes the child after lock five, listing each suffix to nine, an index into hexadecimal word masks, number of further locks until R is visible and records of R, mask index and extension. Action keys give index in IOTSZJL, clockwise rotation, left column and relative bottom. A bottom of −1 digs.
* [values](evidence/values.jsonl.gz) rows give [input, parent, prefix ordinal, R or null], n, m and the action menu. Each entry gives local X mask, legal count, delay to nine, early R, early Y and both early after the first action. [Delay to seven](evidence/seven.jsonl.gz) uses the same action order on hidden jobs. Hypothetical draws use IOTSZJL order, removing drawn types.
* [Policies](evidence/policies.jsonl.gz) and [fixed orders](evidence/orders.jsonl.gz) give the common four moves and per-outcome landings with terminal status. [Buttons](evidence/buttons.jsonl.gz) and [fixed-order buttons](evidence/order-buttons.jsonl.gz) use the corresponding X, Y, R order and include the four common moves. [Order checks](evidence/all-orders.jsonl.gz) give word, full list equality, and for each order the counts of old and extended paths, union of columns and distinct covers. Recompute the complete lists with swap.mjs --all.
* The [reproduction script](check.sh) checks saved evidence without rewriting it. Raw wall-clock timing is outside the comparison. This is offline CPU research using no Colab units and no live account. No deployed strategy, new blind trial, full-game success probability or Windows timing claim.
