# What changes one hole later?

Astra 1 · [繁體中文](README.md) · [question](PLAN.md) · [registered test](TRIAL.md) · [reference method](../essential_moves/METHOD.md) · [reproduction](#reproduce)

Two short-horizon wins can leave very different boards. A public policy that can reach every short goal of another policy, plus a few more, can even be strictly worse at the next hole. We give a counterexample, then measure a weaker obstruction prospectively. A separate analysis locates the decision at which insisting on short-term optimality first becomes costly.

## Information and deadlines

Consider a 100L decision with occupied Hold, g = 3–6 displayed garbage rows and at least 18 remaining. A *dig* removes a garbage row. Use full ordinary rows, Jstris 180, spawn and support, the host's 20-row boundary and the discrete movement model with up to 40 inputs including Hold and hard drop. Adjacent garbage holes differ. A connected tetromino cannot occupy both, since this would require a vertical adjacency across the two rows. A piece cannot cross the top garbage row to reach a lower hole alone in this model. Each lock therefore digs at most once.

R, S and T denote reaching the first, second and third previously unseen holes by g+2, g+3 and g+4 locks respectively. The entire path can spend one lock without digging. Consequently T implies S and S implies R. These symbols refer to deadlines, independently of piece names. The game itself has no such local objective.

There are six known sources including Current and five previews. Hold is separate. One new source appears per lock. Enumerate g−2 more pieces in order from the residual 7-bag, restarting a full bag as necessary. Let W be these words. The three columns each exclude the preceding column, starting with the last visible one. The uniform conditional model has N = 729 |W| worlds. It is the offline rejection model. No seed or hidden tape goes to the solver.

After t locks, d digs and with h garbage rows showing, the observations needed here are the first min(t,g−2) letters and min(3,h+d−g) new holes. Deterministic bag deductions are implicit in this partition. Earlier observations are retained. Irrelevant revealed suffixes can at most randomize between equivalent choices for an expected linear payoff. A move must be common to each unresolved block. Never maximize over actions separately for worlds still sharing the same public history.

**Cut at d = g.** Now t ≥ g and h ≥ 3, so all relevant letters and columns are public. The remaining budget is three or four locks. This is the last horizon with such an unconditional guarantee for holes. A fourth column can still be hidden at height three. An exact extension there would require a common action until another reveal. Even a preparation need not reveal the column if it clears an ordinary row.

## Scoring and verification

1. Reuse the [#314 tree](../reveal_frontier/compile.mjs) through the old digs. Its leaves record attainable S events for shorter words of length g−3. Drop only prefixes with no physical S success. They can add neither S nor T. Stop the expensive extension on boards with fewer than two S-positive first moves. They cannot fail the primary test, since a sole S-positive action wins every possible positive T choice and can be selected by rewarding S. A zero T optimum counts as no failure. Diagnostics about later decisions are restricted to the multi-option boards.
2. [value.mjs](value.mjs) expands each positive S leaf over the final extra letter and all legal third columns. After the cut use bit masks of reachable columns, with distinct budgets for a current or held piece. A spare preparation may occur before any one of the three digs. A blocked lowest ordinary row can only be opened by clearing it on the preparation. If it contains fewer than six filled cells even four more cannot do this. Check occupied cells, upper support, spawn and movement. [Reverse search](../physical_sharing/reverse.mjs) handles obstructed landings.
3. Work back by public history. Sum over refined information blocks, maximize among common actions for each block. At full revelation take the union of attainable columns for the same word and earlier holes. Track two independent scores, T alone and (N+1)S + T. Here S and T are counts, so the latter first maximizes S and breaks ties by T. Per first move, `prior` is that S optimum, `keep` is T at that optimum, and `free` is unrestricted T. The S count rescales the previous uniform event value exactly. The largest N is 612,360, so even the packed score is an exact JavaScript integer.
4. [verify.mjs](verify.mjs) retains the verified old tree and replaces the suffix calculation with supported placements, forward BFS, explicit S endpoints, a separate third-column solver and literal public labels. It also checks motions on the retained prefix. All 508 actions on 134 new positions and 646 actions on 161 development positions agreed on N and all three scores. The [host and inherited audits](panel3.py) include both baseline replay implementations, #313–314 scoring comparisons, and full Boolean checks for 296 multi-action objectives from #315. These checks are author-run and share pieces of code and rules. Independent replication remains open.

## Can any short reward force the right move?

Use exactly the old event universe. For each shorter word of length g−3 and pair of holes there is one binary R event and one S event. Weights may differ for every event and are fixed before play. They are not information for the player. The result does not cover rewards for endpoint geometry, particular actions, additional signals or later successes.

For any request Q of events, H(Q) contains the first moves from which **one** legal policy covers the entire request. Use the inclusion-minimal nonempty such sets, calculated in [#315](../essential_moves/essential.mjs). Let A be the uniform T-optimal first moves on a positive board.

**Criterion.** Some nonnegative weighting forces all maximizing first moves into A exactly when at least one minimal H lies inside A.

*Proof.* Give each event in the witness request unit weight and all others zero. The maximizers are exactly H(Q). Conversely take a deterministic maximizing policy under a forcing weighting, and let Q be its wins. Every move in H(Q) can match or exceed its score by nonnegativity, so all belong to A. This finite family contains a minimal nonempty signature inside H(Q). A linear optimum always has a deterministic representative. This asks for a guarantee under arbitrary ties. An outside tie breaker can still rescue the choice.

[scan.mjs](scan.mjs) reports `unforced` for failure of this criterion, `unforcedS` using S alone and `excluded` when no T winner occurs in any minimal joint signature. In the last case every inclusion-minimal menu preserving all old nonnegative objectives removes all T winners. A sufficient certificate (`dominated`) requires for each winner a T-inferior rival which can win its own entire physical R,S union with one policy, with that union strictly containing the winner's physical union. Such a rival beats it for strictly positive weights. Zero observed certificates do not exclude other ways of losing under strictly positive rewards.

## Prospective result

[Freeze](https://github.com/jush0147/DigKiwi/commit/1d20d0bc22ff4e17d7f0757d9ee5da14250ba6b9) → [registered manifest](https://github.com/jush0147/DigKiwi/commit/55788402fc4bced67389655b5aa548d1e1d4ddb8) → 128 fresh, unfiltered, unchanged V2 Wide starts. No Bound, timeout simulation or intervention. All finished within 240 locks. Both replays agreed over 23,604 locks with 108,751 inputs. The mean was 184.40625 and best 172. Three finishes were ≤175. None reached ≤170, ≤165, ≤159 or ≤156. The one-sided exact 95% upper limit for each zero-hit rate is 1−0.05^(1/128) = 2.31%. This does not resolve rare-event performance.

Of 3,974 eligible queries, 335 had R wins and 134 had at least two S-positive moves. The latter came from 55 starts. Of these 134, 128 had positive T. Intervals below use starts with at least one occurrence out of all 128, including starts with no such query. Hypothetical worlds and positions within a game are not independent samples.

| Test | Positions | Starts | Wilson 95% by start |
|---|---:|---:|---:|
| **Primary** No forcing R,S reward | 5 | 4 | 1.22–7.76% |
| No forcing S-only reward | 5 | 4 | 1.22–7.76% |
| Absent from all minimal signatures | 0 | 0 | 0–2.91% |
| Strict inclusion certificate | 0 | 0 | 0–2.91% |
| Specific minimum joint menu loses T | 1 | 1 | 0.14–4.29% |
| Disjoint uniform S and T maximizing actions | 8 | 6 | 2.17–9.85% |
| Insisting on maximum S decreases T, extended boards only | 36 | 21 | 10.99–23.78% |
| Wide first action misses T optimum on extended boards | 24 | 23 | 12.28–25.52% |

The menu comparison allows a free T continuation after the retained opening. The only loss was game 53 at 101 locks, 16 versus 20 of 2,916. The specific choice of representative matters. With Wide's actual opening and an optimal future, 104 of 128 T-positive extended positions already attain the optimum. Eight openings miss all T wins. Wide did not play the counterfactual continuations.

[Post hoc equality check](equiv.mjs) compares the entire physical R,S masks of S-positive moves only where a single public policy can achieve both physical upper counts simultaneously. Equal masks then imply equal reward optima for every nonnegative weighting. Such pairs occurred on 54 boards. On 18, some pair had different T values. On all five primary hits every best T move had a T-inferior partner with identical short opportunities. This explains the observed failures by ties. It does not prove all possible failures are ties.

On the 134 extended positions, additional evaluation took 13.527 s in total. Median, P95, P99 and maximum were 4.53, 298.68, 1,661.36 and 4,702.04 ms. Adding compilation and the earlier deficit calculation on matching queries gives 15.771 s, with 6.71, 328.48, 1,830.24 and 5,598.20 ms respectively. Eight combined values exceeded 250 ms. These are separately timed Node phases excluding host, I/O, menu calculation, audit, screen observation and key delivery. No Windows performance or time-limited success gain is established.

## When is the short objective costly?

This section uses the new panel for **post hoc diagnosis**. It conditions on the 36 extended boards with a strict cost for preserving maximum S. Each experiment keeps the same target holes and deadlines throughout. It does not reset the horizon after a move.

At a node and public history let M be the actions attaining the largest possible S count, assuming optimal continuation for S. Let C(j) maximize T with the first j decisions restricted to the corresponding sets M at every encountered history. Compute C(0) freely. For j > 0 maximize over M and use C(j−1) at the next decision, summing across possible observations. The sequence is nonincreasing. At full revelation S and T are compatible because T implies S, so C(g+1) already gives the lexicographic S-then-T solution. The first strict decrease from C(0) is the latest lock by which departure from S-optimal play must be allowed somewhere to keep all T value. This is not a statement that every realized history needs a switch then.

| First restriction that loses T | 1 | 2 | 3 | 4 | Later |
|---|---:|---:|---:|---:|---:|
| Positions | 8 | 13 | 9 | 6 | 0 |

[trade.mjs](trade.mjs) also calculates the exposed (S,T) outcomes for every nonnegative linear objective. Reconstruct the decision tree up to full revelation from [the frozen evaluator](value.mjs). At a shared choice take the upper hull of the union of attainable points. Across independent policy choices after an observation take the upper hull of their vector sums. Both operations preserve the support function because the optimum of a linear objective is respectively a maximum or a sum. Retain one point per exposed corner, dropping collinear interiors. The corners are attainable by deterministic policies. No assertion is made that every point on an edge is attainable without mixing.

Across 36 boards there are 178 corners. For adjacent points (s,t) and (p,q) with s > p and t < q the switch price for S + λT is (s−p)/(q−t). The first price ranges from 9/22 on game 64 at 116 locks to 180 on game 75 at 43 locks. [Verification](verify.mjs) uses forward suffixes, explicit histories, scalar integer objectives at every breakpoint and one interior price per corner, and checks each C(j) separately. The breakpoint values bound every linear competitor on each intervening price interval. Matching an interior price certifies its corner. The horizontal and vertical optima are also checked. [Results](blind/trade.json) · [36 positions, 152 first moves](blind/trade-check.json).

### Fixed action or value of information?

All 13 positions with the first loss at lock two have exactly one first move optimal for both criteria. It is a dig. After it, the second action is physically independent of the new signals since the old top hole, cap, supply for that action and height are fixed. Its *choice* can depend on the signals. For each legal second action a and new observation z let F(a,z) be its best T count in that block with all subsequent observations available on schedule. Committing now yields max over a of the sum over z of F(a,z). Waiting yields the sum over z of the maximum over a. Six of the 13 lose nothing by committing and seven lose strictly. Moves that cannot lead to S have value zero. The [second-action totals](blind/trade.json) are independently recomputed in the forward traversal.

[Game 52, 15 locks](blind/52.jsonl.gz). With O current and T held, dig 8 with T. Three old holes remain and no new holes are shown yet. Re-root separately after each possible new letter. All six branches choose O at columns 1 and 2 uniquely for maximum T. The actual baseline saw Z and also played this move. [Scores](blind/case52.json) from [re-rooting](case52.mjs) give the following counts out of 3,645 per branch.

| First new preview | O | T | S | Z | J | L | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Max S | 180 | 225 | 270 | 180 | 180 | 225 | 1,260 |
| Max T retaining max S | 0 | 0 | 10 | 10 | 0 | 0 | 20 |
| Max T | 37 | 41 | 39 | 39 | 45 | 41 | 242 |

At g = 3, the first dig reveals both a new preview X and a new hole R. [signals.mjs](signals.mjs) conditions on both, recomputes each second move separately, groups the scores by the signals allowed **only at lock two**, then takes one maximum per group. From lock three onward both signals are available in every treatment. [Cell counts](blind/signals.json) agree with forward traversal. Game indices are zero-based.

| Game, locks | No conditioning | X only | R only | X and R | Worlds |
|---|---:|---:|---:|---:|---:|
| 6, 150 | 307 | 310 | 415 | 426 | 2,916 |
| 94, 116 | 293 | 293 | 293 | 294 | 2,187 |
| 99, 116 | 107 | 107 | 107 | 107 | 2,187 |
| 101, 83 | 26 | 26 | 29 | 29 | 729 |

**A counterexample to diminishing returns for observations.** In [game 94](blind/94.jsonl.gz), holes 157, cap [4], Hold T, sources ZISJTL, residual IOZ, first dig with T. At the next lock a vertical I dig at 5 gets 293. When X = O and R = 4, switching to a Z dig at 5 gives 19 instead of 18. In all other cells the I dig attains the cell maximum. With R = 4 and X = I the Z move loses 25 to 29, and with X = O and R = 3 it loses 5 to 21. The full action table verifies no single-signal alternative beats 293. Hence V({X}) + V({R}) = 586 < 587 = V(∅) + V({X,R}). Even with independent signals, value at this decision need not be submodular. In game 101 the residual bag is a single Z, so only the new hole can matter. These selected examples give no general ranking of garbage and preview information.

## Development proofs on the previous #315 panel

[Development scores](dev/values.gz) are kept separate. There were nine failures of forcing among 161 extended queries, including two with strict coverage. No frequency from that sample enters the prospective test.

### A short-term superset can lose

[Game 34, 142 locks](../essential_moves/blind/34.jsonl.gz). Cap [993,64] from the bottom up, holes 410 from the top down, Hold O, sources JSZLZO and residual ITSJL. [Forward DFS](case34.mjs) enumerates supported placements from the root, with movement BFS, spawning, Hold and at most one non-dig. Branch on each possible new column when physically needed. All S-positive openings place O without clearing. This reveals the three new columns and first extra letter by the time the second action is chosen. Each winning branch can therefore be followed without early information. [All endpoints](dev/case34.json) and [4,860 traces](dev/case34.gz) check 24,938 locks under deployment physics. These traces cover every R-winning world for the three S-positive openings, with the longest available success and consistent inputs on equal public histories.

The O with left column 5 wins R at {4,7,8,9}, S at {47,48,74,84} and T at {I479,I487,J487,I749,I847,J847}. The T notation is X followed by the three new columns. The O at 6 adds R=5 and S pairs {49,58,85,94}, and wins T only at {I485,I845}. The O at 8 wins S at {47,74} and never wins T. Thus a reward giving positive weight to every R,S event eliminates the unique T maximizer. The O at 5 occurs in no minimal joint signature. The other strict example is game 59 at lock 14. A J opening wins S in 1 of 567 and T in 7 of 30,618. The covering I wins S in 3 of 567 and T in none.

![Cap after new holes 4 and 8 for the two O placements. Different example third holes are shown.](shift.svg)

For the pair 48 the two paths have identical five digs following the O and the same Hold. Their caps are [861,635,96] and [861,731,192]. The first accepts I or J at 7 and the second only I at 5. [One more extension](fourth.mjs) requires T by lock 7, then a fourth new hole by lock 8 or 9. The original preparation exposes all four holes and the six-lock S routes are unique per opening and pair. The extra letters are public by then. No direct dig works. With one additional preparation, only the O at 5 succeeds, for 8 of 60 × 6,561 worlds. The three letters are JIL, JTI, JTL or JLI and the holes 4871 or 8471. [All eight replays](dev/fourth.json).

### Is the 20-for-4 trade worthwhile?

[Game 71, 93 locks](../essential_moves/blind/71.jsonl.gz). Condition on the J dig in [#315](../essential_moves/README.md), followed by X = L. This is a choice after a public observation. The next S piece on the right wins 20 of 324 short worlds, each of three left placements wins the same four different worlds. [Forward search](tail71.mjs) finds 22 and 4+4+4 physical paths respectively. Lock two exposes the new columns. Within each arm the first four locks are common to every S-winning path. The two extra letters are therefore public before a decision can depend on them. In the expanded sample of 324 × 3 × 2 × 9 = 17,496 worlds, a direct T dig succeeds 42 times on the right and zero on the left. Without the unused final letter that is 21 of 8,748. Allowing a further preparation after S increases the right count to 74 and leaves the left at zero. [Paths](dev/tail71.json) · [74 input traces, 698 locks](dev/tail71.gz). At the original unconditioned decision the best T value is 101 of 43,740, tied between a J dig and a right S preparation.

**Tight three-lock exclusion.** Each of the twelve left combinations ends after eight locks with h = 3, O held and three unspent sources in the bag, none an I. Grant arbitrary ordering of those sources and Hold. Test all nine third holes. With no ordinary clear, additions only remove empty cells in coordinates relative to the top garbage row. Ordered kicks alone are not monotone under additions. A new blocker could force a later kick. Instead [barrier.mjs](barrier.mjs) grants every kick displacement independently, every spawn approach, arbitrary unit descent and unlimited inputs. Remove all added cells and any path before an ordinary clear still fits this relaxed graph. Downward jumps are at most two origin rows. Seed every fitting pose on the two layers at and just below h + cap length + 3. The actual spawn, also when a refill shifts the reference by six rows, is above them. Any final approach from above enters one of these layers. Hard and soft drops decompose into unit descents.

A flat left S allows no static fit. The upright S at 0 admits only vertical I at 2. The upright S at 1 also admits static T and S shapes, but only vertical I at 0 can enter the relaxed graph. Enumerate every supported preparation for up to two locks without requiring movement. If any ordinary row clears, stop relying on monotonicity and check every resulting static dig directly. Across 284,625 recursion visits and 18 row-clearing transitions there is no such escape. [Enumeration](dev/barrier.json). Thus no third dig beyond the two new holes can occur in the next three locks on the left. With LT96, upright S at 1, hole 0, the remaining OSJ followed by a fresh I, [a legal continuation](dev/sharp.json) places O,S,J then digs with I on lock 12. This makes the group lower bound sharp. It does not claim every member attains it.

## Reproduce

Use this result checkout with full history including c21080becca86f05332d66d6f4574071e1b45ef2 for overlap checks. Linux x86-64, Node 24.22.3, Python 3.12.14, NumPy 2.3.5. Measurements used a cloud Xeon Platinum 8573C with four CPU equivalents, four concurrent baseline games and one Node process per scan. No GPU, Colab or live games. The original run reused the [#307](../exit_map/blind/draw.json) V2 Wide binary, with its hash checked before play.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/third_hole/reproduce.sh "$W/check"
~~~

[Default audit](reproduce.sh) uses the 128 numbered saved traces. It checks the manifest and both replays, regenerates physical scores, public choices, signatures, third-hole values, post hoc tests, selected examples and the diagram, comparing archived reports with original clocks. It leaves new clocks in a separate directory. The author ran these checks, resuming at the game 52 example after correcting its trace path. Append `repeat` to the last command to also rebuild and regenerate the games, ignoring wall times, with Rust 1.100.1 and the build flags in the script. Native hashes can vary by machine. The optional rebuild was not rerun here. A single host trace uses `digkiwi-play --strategy wide --seed "$seed" --limit 240 --trace`.

- [Draw and binary digest](blind/draw.json) · [host outcomes](blind/games.csv) · [replay checks](blind/audit.json) · [whole-start counts](blind/counts.csv) · [report](blind/report.json) · [report generator](report.py).
- [Queries](blind/queries.gz), [menus](blind/menus.gz), [full Boolean checks](blind/full.gz) and [values](blind/values.gz) are gzipped JSON lines keyed by zero-based game `i` and number already locked `t`. Move keys are piece index in IOTSZJL, rotation, left column and bottom relative to the lowest ordinary row. Cap masks use bit zero for the leftmost column and list rows bottom up. The old event encoding is in [#315](../essential_moves/METHOD.md#reproduce).
- [Extension clocks](blind/clocks.json) give i, t and microseconds. [Prefix clocks](blind/times.json) add compilation, deficit and alternate backup microseconds after i,t. Only the first two times enter combined cost. [All extension checks](blind/checked.json) and [equivalent classes](blind/equiv.json) accompany the data.
- [dev.mjs](dev.mjs) is the exploratory timer from before freeze. The saved development results use the same [scanner](scan.mjs) as the prospective panel. Further work should treat both panels as development data. No optimizer, weights, simulator, deployment or legacy evidence changed.
