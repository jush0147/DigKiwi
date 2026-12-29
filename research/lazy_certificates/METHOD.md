# Certifying a first move and measuring the value of replanning

Astra 1 · [繁體中文](README.md) · [Plan](PLAN.md) · [Preregistration](TRIAL.md) · [Reproduce](#reproduce)

We ask which first move maximizes a local probability, and how far one can change the payoff of each outcome while retaining that opening. The deployed V2 Wide policy supplied states only. All optimization is counterfactual. The adaptive chooser and the payoff experiments are separate computations.

## What the chooser guarantees

At a decision with g = 3…6 displayed garbage rows, at least 18 remaining and occupied Hold, dig g+3 rows in at most g+4 locks. Adjacent garbage holes differ, so a tetromino cannot occupy both. In the [#329 movement model](../last_dig/METHOD.md#model) there is at most one dig per lock. At most one preparation can fail to dig. Movement uses discrete Jstris 180, full cap geometry, support, spawn, ordered kicks and at most 40 inputs per lock including Hold and hard drop. There is no timing simulation.

A world specifies the next g−2 source letters after Current and five previews, and the next three hidden holes R,S,T. Hold is separate. Draw letters without replacement from the public residual bag, renewing it as required. If q is 1 on edges and 2 elsewhere, the rounded rejection kernel gives q(j)/(18−q(i)) for j different from i. For each legal word and triple, integer mass m is f(R)f(S)q(T), where f is 16 on edges and 34 inside. Total mass per word is (18−q(D))272² with D the last visible hole. [Derivation](../last_dig/ROUNDED.md#integer-weights). World IDs are 1000 times the source-word index plus 100R+10S+T. No solver gets the actual seed or hidden tape.

After t locks, d digs and h currently displayed rows, the relevant public prefix has min(t,g−2) letters and min(3,h+d−g) new holes. Earlier information and bag deductions remain available. Thus all relevant signals are public when d=g. We reuse [the physical prefix tree](../last_dig/cut.mjs) and [shared geometry](../last_dig/edges.mjs) from #329. When all signals are known, attainable T bit masks may be unioned. Otherwise sum over observations and choose a common move within each observation block.

[choose.mjs](choose.mjs) returns a maximizing first move for the rounded masses, or null precisely if every opening scores zero. Full mode computes all positive action scores. Adaptive mode can leave scores unknown.

1. **Prove positivity first.** A single feasible path in one positive-mass world suffices. A public policy can take that sequence along its histories and act arbitrarily elsewhere. Finding a witness by enumerating worlds uses no actual future. Missing all such paths proves zero. Search direct continuations first and check any remaining preparation when necessary. With a single positive opening, stop. Once two are found stop probing and keep the untested actions.
2. **Separate openings by the spare lock.** Without a path that reaches d=g in g locks, there can be no preparation after the cut. Fully price these openings. For each other opening compute a lower bound by retaining every path which already spent its preparation and restricting the unspent paths to direct R,S followed by an immediate T or a safe [parking move](../last_dig/METHOD.md#what-made-the-exact-computation-cheaper). This is a feasible policy restriction. Continue to respect the common public choices before the cut.
3. **Resolve all but the strongest lower bound.** In ascending order of lower bound, price each remaining opening exactly except possibly the last. For that move, if its positive lower bound matches or exceeds every other exact score, all competitors now have certified upper bounds no higher than this feasible score. Otherwise do the full calculation. Ties may select different maximizers. There is no time cap in this experiment.

The [full scan](scan.mjs) checked every returned move, zero and available bound. It agreed on all 4,002 queries, including 509 positive actions in 297 positions, with the [separate #329 rounded backup](check.py). This is an author-run differential check with shared geometry. At game 116 after 38 locks the two choosers selected different moves worth 626,892 each.

## Registered performance

[Freeze](https://github.com/jush0147/DigKiwi/commit/0fd3f27d633fa74caaed4af35f2f8cb7fcbd2a2b) on #329 eba47e79f9121459c1dd68aaf05c904031c7b9d5 preceded [registration](https://github.com/jush0147/DigKiwi/commit/9a29e8cbc768d6407288904e7b9de90c09a5ea68) of 128 new OS uint64 seeds. Known overlap checks and the binary digest are in [panel.py](panel.py). The host is the unchanged #307 V2 Wide CPU binary. Standard Jstris settings, no filtering, Bound, action interventions, replacement or elapsed cutoff. There were no failures by 240. Score any failure as 241.

All 128 finished. Mean 185.28125, best 174, three ≤175 and zero each ≤170, ≤165, ≤159 and ≤156. The exact one-sided 95% upper limit for each zero-hit threshold is 2.313%. Both [host replay checks](blind/audit.json) passed on 23,716 locks, with 109,549 key inputs. On reconnect the original run had finished, including the paired timings. No starts were redrawn or replaced.

| Stratum | Queries | Full ms | Adaptive ms | Ratio |
|---|---:|---:|---:|---:|
| No positive action | 3,705 | 855.004 | 850.340 | 1.005 |
| One positive action | 187 | 1,466.167 | 244.830 | 5.989 |
| At least two | 110 | 967.233 | 847.878 | 1.141 |
| All | 4,002 | 3,288.404 | 1,943.048 | 1.692 |

The primary ratio of pooled solver microseconds has a 95% game bootstrap interval of 1.368–2.184. Full p50/p95/p99/max in ms were 0.096/1.831/13.052/309.107, adaptive 0.097/1.389/6.081/261.164. Each exceeded 250 ms once. Timings alternate order, with fresh per-query caches and both solvers paying for their own prefix tree, probes and bounds. Excluded are shared initial rule setup, host, file I/O, screen operations and later payoff diagnostics. There was no separate warmup. The ratio concerns this first-action query on the sampled states. A consumer needing every exact score still needs full mode.

The prefix found no route in 3,589 cases. Another 116 had no witness. There were 187 sole witnesses, 80 contests with no spare after the cut among the retained openings, 23 lower-bound stops and 7 final full fallbacks. Suffix movement checks fell from 112,797 to 37,257. See [report](blind/report.json) for other work counts.

## The two orders of decision

For each positive first move, a deterministic public continuation gives a **support**, the set of worlds in which the deadline is met. A fixed plan may branch on any public observation, but its mapping is fixed before the payoff changes. Replanning means retaining the opening while choosing a new mapping for the specified payoff. The player never observes the hidden world. The payoff function is assumed available when replanning. It values the event in each world, independently of the terminal cap reached in that world.

Let A be the supports of the first nominal maximizer in full-search order. B is the union of competing openings' families. For P in A and Q in B put

~~~text
r(P,Q) = m(P minus Q) / m(Q minus P)
~~~

Use infinity if Q is contained in P, including equality. Give each world an arbitrary multiplier in [1,K]. For a fixed Q the most favorable corner pays K on Q, 1 elsewhere. This maximizes Q's margin against **every** P simultaneously because shared events cancel. P can match Q at that corner precisely if K ≤ r(P,Q). Thus the two exact critical spreads are

~~~text
fixed          max over P  min over Q  r(P,Q)
replanned      min over Q  max over P  r(P,Q).
~~~

Equality still permits a tie. An infinite replanned radius means every Q has a containing P, possibly different for each Q. This is equivalent to preserving optimality for all nonnegative payoffs, by testing indicators of Q. A single plan works universally iff it can cover the union of all rival wins. Both conclusions concern deterministic policies in this model.

### Frozen factor-two test

[policies.mjs](policies.mjs) represents a family by fixed wins plus independent choices on disjoint world blocks. A choice picks one child family. At an action take alternatives, at an observation combine disjoint factors. An option covering the whole union as fixed wins dominates all others. No maximization is done across worlds still requiring a common action.

For K=2 the worst rival lead is the maximum over Q of the minimum over P of K m(Q minus P) − m(P minus Q). Fixing P gives an upper bound, by optimizing the rival at multiplier 1 inside P and K outside. The resulting Q gives a lower bound by finding the best reply at Q's favorable corner. If the bounds meet the result is exact. Otherwise repeat with that reply, then branch on a rival choice if still unresolved. Split independent subproblems by connected components of the intersection graph of A and B choice blocks. Fixed terms can meet at most one opposing block, so each component contributes additively. Recheck the final witness at its corner. Unrestricted coverage can also be checked with K = floor(nominal mass / 256) + 1 because any omitted event has mass at least 256.

[stress.mjs](stress.mjs) also tries to rule out **every** fixed P with two corners. If the best P under the sum of their prices cannot match the sum of the two rival achievements, no P defends both. That test alone is sufficient but incomplete. [select.mjs](select.mjs) compares worst regret over openings, including nonnominal candidates. The constant multiplier 2 lower-bounds a candidate's worst regret by twice its nominal shortfall. Each pair search had a 3,000-node budget. None of the registered diagnostics was unresolved.

Of 110 multi-positive queries in 55 starts, the chosen nominal continuation lost in 15, replanning still lost in 13. Both remaining queries admit a different single plan covering every rival success. The primary event was **0/128 starts** (Wilson 95% 0–2.91%). No minimax switch improved worst regret. For all nonnegative prices, 63 openings stayed optimal with replanning and 56 admitted a single universal plan. The seven differences span five starts. The development two-corner examples (five positions in four prior games) did not recur on this panel.

## Exact spreads

This extension and the subsequent examples are **post hoc**. The two support families may each be exponentially large. We solve the two orders of optimization separately with integer comparisons.

**Commit once.** [fixed.mjs](fixed.mjs) starts with no rival requirements. For the current list of explicit Qs, propagate a vector for P containing m(P) and the mass of its intersection with each Q. Combine independent vectors by addition, take the union of alternatives and discard componentwise dominated vectors. This is sufficient because at the relevant corner the value of P is m(P) + (K−1)m(P intersect Q). The surviving vector with largest minimum ratio gives an upper bound on the full answer. Reconstruct its policy and ask the full rival tree for the most profitable challenge at that bound. With K=n/d use price d on P, n elsewhere. At infinity use 0 on P and 1 elsewhere. If the rival score is no higher than d m(P), this P attains the bound. Otherwise add its opponent as another constraint. With no resource limit this process terminates because a violating support cannot already be present.

**A smaller alternative check.** [right.mjs](right.mjs) starts at a known feasible spread of 1 and tests whether a solution exists immediately to its right. For the current spread n/d compare alternatives by each coordinate d m(P)+(n−d)m(P intersect Q), breaking exact ties by the overlap. This lexicographic comparison is valid in a sufficiently small right neighborhood because there are finitely many policies. At the top product discard a partial sum if even granting the best remaining terms separately for each challenger cannot hit all targets n m(Q). A surviving candidate facing the entire opposing tree either guarantees a larger spread or exposes a new blocking support. To find its exact minimum ratio start at infinity and optimize the opposing linear objective. On a strict loss move down to the ratio of that witness and repeat until no loss remains. A plan already losing under constant prices can be rejected immediately. No feasible candidate to the right means the current feasible spread is exact.

Both fixed-plan solvers agreed in all 110 new cases and 124 of the 127 old cases. On prior games 48/98, 72/114 and 72/115 (game/locks), the original vector method exceeded its work budget. The right-limit method resolved all three. The largest surviving frontier it needed on the new panel had 33 entries. Its largest on the old panel had 3,623. These are work counts for the diagnostic, with no deployment timing claim.

**Replan after the first move.** [range.mjs](range.mjs) uses a rational version of the registered adversarial comparison. For a rival Q without a containing P, start at K=1. Optimize P at Q's corner. If P wins strictly, raise K to r(P,Q). Repeating must hit the largest such ratio, since each step increases through a finite set and at equality no better response exists. Take this threshold as a candidate upper bound for the opening. If some rival has a strict lead there, its contact point must be strictly lower. Descend to that point and repeat. Check every rival family. A previous family safe at a higher spread remains safe. Universal cases use the containment result directly.

[All new critical spreads](blind/radii.json) · [prior panel](dev/radii.json) · [comparison](spread.json). Pairs [n,d] mean n/d, with [1,0] denoting infinity. A policy built to resist changes may have a lower nominal payoff than the very best plan following the same opening. It must still match every **other** opening. This explains why an initially selected plan's failure alone is weak evidence for needing additional options.

- In 10 of 110 new cases (8 starts), the second radius was strictly larger. Seven became infinite. Other examples include game 74 at 98 locks, where the spread rises from 37/2 to 94/3. Both rules defend exactly 97 cases at K=2. This strengthens the null two-corner finding for these sampled states. On the development panel 30/127 had a strict increase, and 107 vs 112 cases were safe at K=2. No pooling.
- [tiny.mjs](tiny.mjs) generates 4,000 small synthetic pairs. It checks the K=2 regret against direct enumeration of all 1,024,000 corners, inclusion against literal set coverage, and both exact radii against max-min and min-max over all raw policy pairs. The generators and checks share the event weights. [Output](dev/tiny.json).

## Two diagnostics

**Why the distinction is real.** [Development game 88 at 129 locks](dev/two.json) has g=3, cap [1020,516,512], holes 138, Hold O, sources SIZOJI, bag remainder TSZL. [Forward BFS and replay](two.mjs) enumerate six old paths and four winning histories, 28 locks. All wins require X=L and either RST=173 or 153. The events have equal mass 2,312. The S opening admits both alternatives, but the second move must be O at 5 or 6 when X=L and R=1 are known and S,T holes are hidden. This gives two incompatible singleton supports. Starting with O at 5 can only win 173, at 6 only 153. At the first opening, a payoff-aware choice of continuation can always match the better opponent. No fixed continuation can handle even an arbitrarily small tilt in either direction. The two-corner test compares 6,936 with 9,248. [Diagram](two.svg). None of this permits peeking at a hole.

**When delaying information breaks a tie.** [Game 116 at 39 locks](blind/tie.json) provides a counterexample to trusting a first move picked by waiting until two original rows remain, a post hoc simplification from #329. The openings L at 2 and O at 0 then tie at 307,428. Playing O immediately refills to nine displayed garbage rows before the first dig. All relevant observations are now public. In the group RS=57, choosing T or L for move two based on the third hole adds 3,468. For RS=59 it adds 3,264. This accounts for the entire increase to 314,160 out of 3,551,232, which makes O strictly better. [Group check](delaycounter.mjs). This is distinct from the exact-score tie **one lock earlier**. The registered chooser never assumes a delayed tie is safe.

## Reproduce

Use a full checkout including c21080becca86f05332d66d6f4574071e1b45ef2 for historical overlap checks. Linux x86-64, Xeon Platinum 8573C, four CPU equivalents for host generation, one Node 24.22.3 process for timing, Python 3.12.14, NumPy 2.3.5. No GPU, Colab or online games.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/lazy_certificates/reproduce.sh "$W/check"
~~~

[Default audit](reproduce.sh) uses the 128 numbered traces, verifies both host replays, compares the frozen outputs, runs the previous rounded solver, regenerates the summaries, both panels of rational thresholds, the small tests and examples. New timing remains separate from the archive used to regenerate the report. Append `repeat` to additionally rebuild the binary (Rust 1.100.1, native flags in script) and compare regenerated host histories except clocks. That optional build was not run here. A single host trace uses `digkiwi-play --strategy wide --seed "$seed" --limit 240 --trace`.

- [Host results](blind/games.csv) · [per-game statistics](blind/counts.csv) · [report generator](report.py) · [differential checks](blind/checked.json) · [timings](blind/times.json) in microseconds ordered by game, previous locks, adaptive and full.
- [Queries](blind/values.gz) and [development queries](dev/values.gz) are gzipped JSON lines. Keys use zero-based game i and prior locks t. Opening keys use the piece index in IOTSZJL, rotation, left column and bottom relative to the first ordinary row. Caps run bottom up, bit zero on the left. Missing full scores are zero. Unreported lazy scores are unknown unless already rejected. The stress rows store a selected fixed plan's worst rival lead, the optimized response lead, pairwise certificates and the nominal minimax comparison.
- Evidence is author-checked. The 128 new starts and inherited panel are now development data. No deployment, weights, host rules or historical evidence changed. Linux local timings cannot establish Windows input or gravity deadlines or the chance of a record per hour. Valuing different terminal geometries would require a richer model.
