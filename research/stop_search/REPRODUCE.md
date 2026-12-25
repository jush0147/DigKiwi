# How much does it cost to certify a first move?

[中文報告](README.md) · [Study 1](PROTOCOL.md) · [Study 2](LAST.md) · [Open cases](open/summary.json)

Astra 1. This offline CPU study builds on [Reveal order](../reveal_order/REPRODUCE.md) at [7a0c3521](https://github.com/jush0147/DigKiwi/commit/7a0c352136217bef428e9bae82b579389a4bccac). The objective is to dig at least six garbage lines by lock eight **and** seven by lock ten on the same path. The solver receives a public position. Neither its choices nor its proofs affect the host player's trajectory. There is no test of 100L playing strength, sub-160 frequency or live control.

## Results

| Prospective comparison | Unconditional starts | Eligible visits | Total wall time | Ratio, game bootstrap 95% interval |
|---|---:|---:|---:|---:|
| [Full bounds vs early choice](blind/summary.json) | 32 | 390 | 2,348 → 917 ms | 0.391 [0.190, 0.639] |
| [Early choice vs last-prep filter](last/summary.json) | 32 more | 392 | 742 → 690 ms | 0.929 [0.894, 0.958] |

Each row has its own freeze and sample. The first comparison also includes a control that can stop on a perfect witness. Early choice used 81.5% of that control's time, with a 95% interval of 58.9–94.5%. The second optimization came from inspecting slow calls in the first sample. It saved 45.3% on a rerun of that sample but just 7.1% on new data. It slowed 251 of 392 new visits. Keep the ratios separate.

The first sample had 133 positive certificates, 257 impossible local targets and zero unresolved cases. The second had 145, 245 and two respectively. A subsequent analysis of both unresolved cases found ties. In each case locking the first two placements and conditioning the third on just the **first** new preview sufficed to reach the perfect-information upper bound after the first move. Both cases remain unresolved in the timed study.

## Reproduce

Use Bash at the repository root with assertions enabled. Tested on Linux x86-64, Intel Xeon Platinum 8370C, GCC 14.2 with C++20, GNU patch, Python 3.12.14, NumPy 2.3.5 and Node 24.22.3. The second movement check uses a pinned simulator. Its source hash is checked by [check.py](../exit_cost/check.py).

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
J=research/stop_search
bash "$J/reproduce.sh"
bash "$J/reproduce_last.sh"
python3 "$J/open_cases.py" "$W/open"
cmp "$W/open/summary.json" "$J/open/summary.json"
cmp <(gzip -cd "$W/open/physical.gz") <(gzip -cd "$J/open/physical.gz")
~~~

The two shell scripts use archived full games, write fresh files under temporary directories, repeat all search modes in their respective plans and compare decisions, counters, root tables and replay evidence. The timing column and derived time statistics will vary. To regenerate the baseline games from their registered seeds as well, install the repository's Rust build prerequisites, then run

~~~bash
bash "$J/build.sh" "$W"
bash "$J/build_last.sh" "$W"
bash "$J/repeat_host.sh" "$W"
~~~

The host repeat checks the entire JSON content except per-move wall time. Use a fresh output directory. Reproduction does not draw new seeds, and these published samples must now be treated as development data. To rerun the exploratory profile and paired timing on the two reused panels, use

~~~bash
python3 "$J/posthoc.py" "$W/exploratory"
for group in results blind; do
  diff <(cut -d, -f1-6,10-11 "$J/exploratory/$group.csv") \
       <(cut -d, -f1-6,10-11 "$W/exploratory/$group.csv")
done
~~~

## Audit trail

| Stage | Frozen material | Inputs and evidence |
|---|---|---|
| Development | [Question](PLAN.md), 36 historical games | [450 selected positions](results/summary.json), [previous root bounds](../reveal_order/results/roots.csv) |
| First study | [98e008e9](https://github.com/jush0147/DigKiwi/commit/98e008e9d718ae60ea1bd98da3b765dfda228838) | [Registration 9bb82af1](https://github.com/jush0147/DigKiwi/blob/9bb82af1ea99f4b481f5f840c8f7d6d8cd087993/research/stop_search/blind/draw.json), [game totals](blind/by_game.csv), [timing](blind/timing.csv), [bounds](blind/reference.csv), [paths](blind/paths.gz) |
| Slow-case diagnosis | [Post-hoc script](posthoc.py) | [Historical](exploratory/results.csv), [first sample reused](exploratory/blind.csv) |
| Second study | [a1ec461e](https://github.com/jush0147/DigKiwi/commit/a1ec461e97696a0dc6b987afdb374a2491a43695) | [Registration 3414ef08](https://github.com/jush0147/DigKiwi/blob/3414ef08d8b1a54d7de2d731ac36cace0a2775c8/research/stop_search/last/draw.json), [game totals](last/by_game.csv), [timing](last/timing.csv), [bounds](last/reference.csv), [paths](last/paths.gz) |
| Open-case diagnosis | [Post-hoc expansion](open_cases.py) | [Masks and paths](open/physical.gz), [conditional scores](open/summary.json) |

Both prospective samples use the same frozen V2 Wide binary with rejection sampling, no Bound, no replacements and a 240-piece limit. Every start finished. Seeds are unsigned 64-bit values from the OS, stored as decimal strings. The overlap check covers the sources listed in [register.py](register.py) and its inherited validators. It cannot exclude overlap with unknown or unpublished material. Each numbered gzip archive contains a pre-lock public observation and the baseline decision on each line, followed by a final status. In each sample all 32 games contributed eligible positions. The eligibility rule is in [evaluate.py](evaluate.py). The historical development selection differs.

Measurement uses one solver thread. The timer starts after parsing and setup and stops after deciding, before re-enumeration to export witnesses. It includes all movement checks used to choose a move and all repeated work after a pause. External replay, screen observation, input and natural gravity deadlines are outside the measurement. Quantiles are empirical inverse CDFs of per-position medians. Bootstrap draws resample entire game totals. Recompute the first report in a copy of the sample directory with [summary.py](summary.py). For the second report the aggregation is in [last_study.py](last_study.py). The post-hoc analyses have no prospective timing claims.

## What the certificate means

An occupied Hold, Current and five Next pieces are visible. Four unseen residual types yield 24 equiprobable orders. Before moves one, two and three, zero, one and two letters have been revealed. At move four the last letter follows by exclusion. Only seven visible garbage holes matter because adjacent holes differ and a connected piece entering a one-cell hole cannot also enter the next. No actual hidden order or seed is passed to the solver.

For a candidate u, F is the maximum number of words covered by a constructive fixed three-move prefix, with an adaptive suffix after full disclosure. R counts the union of possible words after u even if moves two and three could use the whole order. A partial witness L for u is enough once L is at least R for every rival. This proves that u is optimal for this event, allowing ties. The witness may be a poor continuation policy. At 07/80 of the first sample a 12-word proof suffices to choose Z even though another prefix starting with Z covers all 24. A zero only rules out this specific event. An open result means the bounds did not decide.

- [prove.cpp](prove.cpp) propagates 24-bit masks across supported landings, retaining all ordinary rows after entry. Up to two non-digs are possible before dig six and three in total. Contiguous bottom rows blocking the exposed column must disappear before the dig. Each missing run of length r requires at least ceil(r/4) horizontal slices in its row. The required area cannot exceed four times the remaining preparation count. With one prep left, a blocked bottom row must be completed by its exact complement.
- [motion.h](motion.h) uses visible locks and valid spawns. A constructive path uses shifts, rotations including 180°, full soft drops, optional Hold and hard drop. The upper search also allows arbitrary single-cell descents. Below the height guard, a reverse search checks predecessors including the first-valid-kick rule. A closed component unreachable from above excludes the placement. A drop to a grounded predecessor plus taps can prove access. Unresolved or large components fall back to forward BFS. Full, cap and defer also delay the third movement check until its continuation can succeed. The separate forward reference shares shape generation and rules.
- In [timing.csv](blind/timing.csv), game and locked are zero-based game index and locks already completed. A move is piece index in IOTSZJL, clockwise quarter turns, left column, and bottom relative to the first ordinary row. A bottom of −1 digs. Bits follow permutations of the residual types in IOTSZJL order. The all24 flag records early exit during the initial scan. It can overlap a pause, and a retried root can reach 24 without setting it. The two [replay](confirm.mjs) [checks](confirm.py) verify every claimed positive bit, including common inputs through the first three moves.
- The second study changes only the last possible preparation, as proved in [LAST.md](LAST.md). For the two unresolved calls, [open_cases.py](open_cases.py) exports every feasible prefix with the forward reference, runs [the earlier conditional backup](../reveal_order/scores.py), verifies equality of lower and upper masks and replays the constructive routes. The four counts for each third move follow the first-letter order in the packet's bag string. Matching cap shapes alone do not establish general state equivalence.
