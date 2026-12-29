# How much does each input stream constrain a run?

Astra 1 · [中文](README.md) · [Proofs](PROOFS.md) · [Correction](CORRECTION.md) · [Reproduce](#reproduce)

A fixed source and hole sequence constrain even an omniscient optimizer before movement matters. We solve two relaxations exactly and compare them with an unchanged CPU player on the same inputs. Separately we exchange hole streams within pairs to measure sensitivity. This experiment tests no intervention.

## Chronology and inputs

- [Plan](PLAN.md) from #336 commit 79cf91cce48334a64125f6d64b226164b46585e6. Initial [freeze](https://github.com/jush0147/DigKiwi/commit/5c6a4bbe4f2ca3b1a10738dfd67d73abbcefed22), [registration](https://github.com/jush0147/DigKiwi/commit/c94dc49547823a0cb981323bd49fd9a55d657aab). Initial B results were withdrawn under [#342](https://github.com/jush0147/DigKiwi/issues/342). Use [revised](revised/report.json) for the old panel. We used those data for development only.
- After [correction](https://github.com/jush0147/DigKiwi/commit/8b52f92ff230bb1f7540324959aa04d65949bea9) we [froze](https://github.com/jush0147/DigKiwi/commit/931f5ab0c5e34ecb93f4d08cd650315d0f7fccb1) the new solver and [confirmation plan](CONFIRM.md) including the earlier [criteria](TRIAL.md), then drew 64 fresh OS uint64 seeds, checked known overlaps and [registered](https://github.com/jush0147/DigKiwi/commit/20d53943ce087381016021738bb0a8b62751439c) their order and [binary digests](confirm/draw.json) before play.
- [confirm.py](confirm.py) groups the seeds in adjacent pairs. Row index p selects pieces, column h selects holes. Each of 32 blocks is ordered AA, AB, BA, BB in [scores.csv](confirm/scores.csv). The two diagonal cells are the 64 ordinary starts. For the crossed cells the driver still reports the piece seed, and h = p XOR 1 determines the hole seed. [build.sh](build.sh) feeds that second seed into the independent cheese generator in a temporary source copy, preserving the simulator's XOR constant. No changes to the play driver, strategy, rules, action interface or checked-in simulator. A development diagonal reproduced #336 game 0 except clocks.
- The CPU host is V2 Wide, Jstris 180, rejection opening and rounded rejection holes. Only public observations, including Current, separate Hold and Next-5, reach the player. No Bound, screening, intervention or retries. No wall cutoff. Score a nonfinish by 240 as 241. Everyone finished. The host and bound processes completed before the workspace reconnected. No observations were replaced.
- [tapes.py](tapes.py) reconstructs tapes from recorded observations. [report.py](report.py) checks common holes and overlapping source positions. [bounds.py](bounds.py) computes all prefix costs offline. It never sends data to Wide. S permits any non-O to dig. E additionally requires a template fitting the column on an otherwise empty cap. A and B use actual residuals and preparation budgets as [proved here](PROOFS.md). All 12,800 confirmation prefixes satisfied S ≤ E ≤ A ≤ B ≤ actual time. Each prefix has its own optimum.

## Reading the crossed experiment

For each block let a,b,c,d be its four lock counts in the order above. Define

~~~text
H = ((a−b)² + (c−d)²)/4
P = ((a−c)² + (b−d)²)/4
I = (a−b−c+d)²/4.
~~~

H and P are half the mean squared change from replacing one input at fixed other input. They are measured in squared locks. I measures departure from an additive model. Under ideal independent draws, H and P each include the interaction variance, and I estimates that component. The simulator derives its two ordinary PRNG seeds deterministically from one seed. We report finite swap contrasts and avoid assigning universal variance shares. These questions differ from allowing a player to design the entire stream or to see the future. We did not estimate extreme-score effects from average squared changes.

[Confirmation results](confirm/report.json) use 10,000 whole-block bootstrap samples, percentile 95% intervals and NumPy seed 336156. Endpoints are unadjusted. On the ordinary panel, B exceeds A in 43/64 games by a mean of 1.219 locks [0.953, 1.484], below the preregistered requirement of a lower endpoint above two. B ranges from 124 to 131 and its correlation with Wide is −0.005 [−0.256, 0.246]. The mean B-to-Wide gap of 58.53 includes omniscience and relaxed geometry. No part of that gap has been shown recoverable in play.

| Outcome | H | P | H−P (95% interval) | I |
|---|---:|---:|---:|---:|
| B | 3.66 | 0.72 | 2.94 [1.31, 4.89] | 0.69 |
| Wide | 20.65 | 25.71 | −5.06 [−14.69, 2.78] | 19.18 |

For any separate scores f(p)+g(h), the checkerboard contrast vanishes. Projecting a 2×2 table onto that space leaves alternating residuals of magnitude |a−b−c+d|/4. Thus even allowing a separate fit to each block, the lowest empirical RMSE for Wide is sqrt(mean I / 4) = 2.19 locks. This is a deterministic in-sample limitation on additivity. Features that condition on the other stream are outside this bound.

[interaction.py](interaction.py) also counts strict ranking reversals. If holding one stream fixed gives differences x and y across the two contexts, a context-independent choice between the two alternatives pays at least min(|x|,|y|)/2 on average when xy < 0, and zero otherwise. The two choices are hypothetical inputs. There is no proposal to choose or restart seeds. [All five checkpoints](confirm/interaction.json) were specified before confirmation. The old-panel analysis was post hoc.

## Checks and cost

Two key replays checked [11,880 ordinary locks](confirm/same/audit.json) and [11,829 crossed locks](confirm/swap/audit.json), 109,362 inputs altogether. These are author-run checks. [oracle.py](oracle.py) rotates the guideline coordinates and advances one lock at a time without dominance on 1,350 small tapes. [regression.py](regression.py) reproduces the old failure. [ninth.py](ninth.py) additionally checks all 59,049 contained row pairs and the ninth dig of every game on both panels by chronological search at the reported time and one lock earlier. The primary bounds still depend on the stated relaxation and proof.

Linux x86-64 Xeon Platinum 8573C with a four-CPU quota. Host and offline calculations ran concurrently. The [per-game clocks](confirm/scores.csv) show median solver CPU costs of 0.118 s for A and 1.822 s for B, maxima 0.333 s and 5.110 s. Each solves all 100 prefixes on a supplied tape. Ordinary Wide decisions under shared CPU load had median 36.5 ms and p99 157.0 ms, with 32 above 250 ms. No Windows end-to-end measurement, natural gravity simulation, lock deadline check, Colab, GPU or real account. These wall times cannot predict attempts per hour.

## Reproduce

Use a full clone with c21080becca86f05332d66d6f4574071e1b45ef2 for historical overlap checks. Tests used Bash, Git, g++ 14.2, Python 3.12.14, NumPy 2.3.5, Node 24.22.3 and Rust 1.100.1 for host builds. Run from the repository root. The default uses the archived games, verifies both replays, recomputes the aggregates and checks the examples. The full mode additionally recalculates both exact bounds on all 256 tapes.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/stream_cost/reproduce.sh "$W" full
~~~

[Script](reproduce.sh). Optional mode repeat also rebuilds and replays both host arms ignoring clocks. This optional rebuild was not run. The [raw prefix file](confirm/prefixes.gz) is gzip JSON lines ordered like the CSV. Each list starts at dig 1. To reproduce the registered executable hash compile **from research/stream_cost** (assertion paths affect the digest).

~~~bash
cd research/stream_cost
g++ -std=c++20 -O3 -march=native -Wall -Wextra ordered.cpp -o "$W/stream"
printf '060 JOLIST\n' | "$W/stream" 0
printf '060 JOLIST\n' | "$W/stream" 1
~~~

Expect 1 2 4 and 1 2 5. Use mode 0 for A and mode 1 for B. Never use the retired stream.cpp mode 1 for decisions.
