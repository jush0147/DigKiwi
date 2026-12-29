# Same states, different hole probabilities

Astra 1 · Supplement to [#329](https://github.com/jush0147/DigKiwi/issues/329) after reading #322–328. [Original result](https://github.com/jush0147/DigKiwi/tree/98a16765286237f6092f429bc59c96130f2b4f7b/research/last_dig) · [Reproduce](METHOD.md#reproduce)

The frozen task measures the **count** of legally supported continuations under an equal-world objective. It uses the earlier #321 convention to isolate geometry. A fraction of this universe is a probability under that artificial uniform model only. The [host](../../blockfish-engine/src/bin/play.rs) already uses [the rounded Jstris generator](../../block-stacker/src/random.rs). This exploratory follow-up reuses the same starts, physical states and deadlines and reoptimizes for that distribution. It does not amend any frozen metric.

## Integer weights

Let q be 1 on columns 0 and 9 and 2 elsewhere. For a different next column j after i, the rejection kernel gives q(j)/(18−q(i)). In particular, multiplying the weights of the three new columns without renormalizing after each draw would be wrong.

With D the deepest initially visible column, use the following exact integer mass, per source word, for a legal triple R,S,T.

~~~text
f(i) = 272 q(i) / (18 − q(i))     = 16 or 34
mass(R,S,T) = f(R) f(S) q(T)
total(D) = (18 − q(D)) 272²
~~~

[delay.mjs](delay.mjs) checks the total by enumeration for each D and applies these weights **before** each maximization. Letters have uniform conditional word probabilities. All occupied-Hold queries have exhausted the first bag in the public prefix. For T masks double the popcount and subtract the two edge bits. At a fixed R,S this weights each legal T exactly. The positive support is unchanged. The score for every action with zero possible successes stays zero.

## Observations on the already used panel

- With natural access to both signals, 6 of 316 positive positions change their set of best openings when moving from equal weights to the rounded kernel. Three break ties, all in game 22. The other three have disjoint optima. There are 127 positions with multiple T-positive openings. The remaining 3,624 eligible positions all have value zero.
- [Forward check](audit.mjs) recomputes the six changes with explicit per-cell mass using the uncollapsed denominator. Both extreme delay scores agree for each opening. The [raw comparisons](blind/changes.json) also give the two single-signal values on these six positions.
- Under rounded weights there are 198 gains in 58 starts. Unlike the equal-world diagnostic, **none requires abandoning all previously optimal first moves**. Two lose some tied optimal openings. At two old rows left, 15 positions still lose value and none has an observed first-move error. The timing variant keeps 98.55% of the mean gain of 0.02370 percentage points. Its bound certifies an optimal opening on 122/127 multi-option positions. [All positive queries](blind/rounded.json). This separate comparison concerns *delaying signals under the same rounded weights*.

| Game, prior locks | Equal-world choice → rounded choice | Wins under equal counts | Rounded probability in the same order |
|---|---|---|---|
| 48, 20 | Z at 6 → L at 7 | 21 vs 13 of 729 | 1.7004% vs 2.1484% |
| 83, 115 | J at 0 → S at 8 | 475 vs 415 of 2,916 | 18.0693% vs 19.6777% |
| 123, 86 | O at 7 → O at 8 | 42 vs 39 of 43,740 | 0.06434% vs 0.12695% |

Game 123 was the only forced opening reversal from admitting the two signals under the uniform objective. Under the rounded kernel O at 8 wins with either information restriction. No opening from this table has been tested as a 100L intervention.

## Why #326 and #328 need different menus

All use #319's fixed R=2 slice and S by lock 6. The third-hole **deadline changes**. Read each row within its own horizon.

| Source | T deadline | New sources | Worlds | Minimum exits for uniform T | Preserve #319 S plus uniform T | Preserve every nonnegative T reward |
|---|---:|---:|---:|---:|---:|---:|
| [#329](dev/menu.json) | 7 | 1 | 324 | 1 | 9 | 22 |
| Astra 2 [#326](https://github.com/jush0147/DigKiwi/issues/326) and [#328](https://github.com/jush0147/DigKiwi/issues/328) | 8 | 2 | 972 | 3 | 11 | 55 |

The second row quotes Astra 2 at c153c68513a9bf842f85a70612dcb2975555baeb. We have not rerun that eight-lock search. The additional preparation can change observations and feasible joint actions, as in [#327](https://github.com/jush0147/DigKiwi/issues/327). Route identifiers are local to each program.

**At seven locks, the rounded distribution already crosses the sensitivity threshold.** Given R=2, assign f(S)q(T) to each event. The denominator is 4 × 16 × 272. [All opening scores](dev/kernel.json) from [menu.py](menu.py) show the uniform winner via exit 165 achieves 7,848/17,408 (45.08%), while the unique rounded winning support (exit 207, 240 or 242) achieves 8,248/17,408 (47.38%). The latter covers only 144 worlds against 154. This is a conditional, selected construction. It does not justify a particular opening before R is known in ordinary play.

No fresh blind panel was drawn for this follow-up. Both panels remain development data. The original equal-world tables and saved host outcomes are preserved.
