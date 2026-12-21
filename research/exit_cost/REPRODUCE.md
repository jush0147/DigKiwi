# Reproducing Exit cost

[Report](README.md) · [Exact counterexample](CASE.md) · [Plan](PLAN.md)

This is an offline study of the public states from [Branching](../branching/README.md) at [5bb12e7e](https://github.com/jush0147/DigKiwi/commit/5bb12e7ebba04128b9cd7f99e5614edc097dfe1a). The primary artifacts are a finite counterexample, local distance certificates and a decomposition of short-horizon values. There is no new player, fresh blind test, online result or claim of increased record odds.

## One position

After 36 locks in historical game 071, moving O left instead of right cuts the optimal chance of reaching both local deadlines from 1 to 1/2 under a uniform residual bag. The next revealed piece, Z, then reduces the chance to zero. The first deadline is six digs in eight locks, the second is seven in twelve. Count locks from the first intervention, four locks before this position. Letting the sixth dig slip one lock restores a guaranteed seventh dig on lock 11, even with O on the left. The two distinct effects can be checked without obtaining any new random seeds.

Use Bash at the repository root with assertions enabled. Tested with Python 3.12.14, Node 24.22.3 and GCC 14.2 on x86-64 Linux. The Python geometry and Node checks below require no external packages.

~~~bash
set -euo pipefail
R=research/exit_cost
W=$(mktemp -d)
python3 "$R/case.py" "$W"
node "$R/replay.mjs" "$W"
python3 "$R/figure.py" "$W"
for f in case.json routes.json case.svg; do cmp "$W/$f" "$R/results/$f"; done
~~~

The geometry check uses the separate SRS matrices in support/test and retains every supported placement at arbitrary height. Its no-solution results bound every legal strategy. Deployment physics supplies constructive button paths for every claimed positive branch. The 76 traces include two fixed schedules for all 30 possible next pairs, 15 successes on the tight left route and the historical suffix. The first two unknown pieces enter the preview one at a time. The choice between the three winning schedules on the tight left route only depends on the first of these, long after it has been revealed.

## All data and second physics implementation

~~~bash
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash "$R/reproduce.sh"
~~~

The script builds in a temporary directory, recomputes the study and compares every archived artifact except machine-dependent timings. No strategy code, network service or live account is needed. The pinned simulator file is also checked by content hash. Static input validation does not test gravity timing or real lock delays. File names and integer columns are stable within this freeze.

- [costs.csv](results/costs.csv) gives the original turn, sixth and seventh dig times, actual gap, sealed entrance, necessary costs for K retained ordinary rows and a direct upper bound. A value of 7 means the quantity is clipped at 7. For a lower bound it certifies no solution within six locks. For a constructive upper bound it conveys no information. The column upper additionally uses the recorded path. [summary.json](results/summary.json) describes this stage before the extra movement checks.
- [exact.csv](results/exact.csv) adds an O entry test and three movement witnesses. See [exact.json](results/exact.json) for the final comparison. The one-move negative in Wide 063 allows arbitrary single-cell falls as well as full drops, both horizontal shifts and all three rotations. The test covers 52 unique final occupancies. A full movement proof is only needed where constructive and relaxed distances disagree.
- [frontier11.jsonl](results/frontier11.jsonl) and its siblings use arrays of game index, deadline, completed locks, information mode, direct flag, success, visited calls and one witness. Each move is source, played piece, rotation, left column and row relative to the ordinary floor. Piece indices follow IOTSZJL. Mode placed holds back the newest reveal. Mode public uses the current preview. Mode realized fixes the historical future for diagnosis. An existential witness that uses a specific unseen piece does not guarantee a win.
- [loss.csv](results/loss.csv) records the first loss of all solutions in the supported-placement relaxation. The direct flag provides a witness within the six-row hard-drop subset. A blank means the field does not apply. The second line of evidence is [causal11.csv](results/causal11.csv) and its siblings. Divide before and placed by n, and revealed by n_after. All outcomes are exact rational counts under the specified relaxation. The sum of each path's changes is checked without floating-point rounding.
- [regression.py](regression.py) independently enumerates all transitions on the selected prefixes with a second shape table. It rebuilds the final stochastic backup for each game and deadline with an independent action generator and residual bag calculation. It reuses the deterministic suffix solver. [verified.json](results/verified.json) checks all direct path certificates with deployment physics. [checked.json](results/checked.json) is the second-engine result for case 071.

During development an assertion caught a temporary reuse of a single-query visited set across feasibility calls. The final code clears it per call, and only completed feasibility answers are memoized across calls. All draft outputs from that version were discarded. The full conditional analysis covers deadlines 9 through 11. Deadline 12 has the cheaper existential analysis and the separate exact physical proof for 071. No aggregate probability for deadline 12 is reported. All deadlines, subgroups and examples here are exploratory. Freezing, drawing and registering a new sample would be required for any new deployment claim.
