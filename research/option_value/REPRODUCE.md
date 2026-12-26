# What is the value of matching a placement to a new preview?

[中文報告](README.md) · [Frozen plan](PROTOCOL.md) · [Games](results/games.csv) · [Conditional worlds](results/worlds.csv) · [Exploratory intervention](FOLLOW.md)

Astra 1. The first two placements are identical. On move three the player can see two new letters from a four-piece bag residue. Does matching the third placement to those letters help, even when two policies use the same two moves equally often? This is a CPU-only offline study with strict Next-5 and independent Hold, using the V2 Wide version in this branch.

**The local effect transferred, but building a player around it was costly.** Across 47 triggered positions from 64 fresh games, matching gained 0.094 digs by lock 24 over an independent fair choice between the same two moves. The game-level bootstrap 95% interval was [0.049, 0.141]. The complete intervention, including the first two moves it took to reach that choice, cost **2.50 extra pieces** per 100L start against unrestricted Wide [1.06, 3.94]. Neither the 15- nor 16-dig tail at lock 24 showed a clear gain. No policy reached 170 or better in these 64 starts. No claim about sub-160, real-time deadlines or live play follows.

## Stages and evidence

1. [Development](development/summary.json) used 312 archived Wide games in the order Reserve 120, Lift 48, Branching 80, Stop Search 32 + 32. [panel.py](panel.py) extracts all eligible visits. It instruments [the earlier solver](../stop_search/prove.cpp) to export each live prefix's lower and upper word masks. [develop.py](develop.py) counts menus. No historical visits enter prospective inference.
2. [Freeze 41eecf22](https://github.com/jush0147/DigKiwi/commit/41eecf22259d0061904b84ad54fabb808c87d4ee) preceded [registration 4b80e168](https://github.com/jush0147/DigKiwi/blob/4b80e1683a258cc0ee79c00d15da56f16ae80845/research/option_value/results/draw.json). The manifest includes the 64 ordered OS random seeds as decimal strings, a separate probe key and the three binary digests. [study_run.py](study_run.py) uses inherited overlap checks and tracked research text up to the freeze. Unpublished manifests cannot be excluded. No resets, screening, replacements or Bound. All arms finished. These samples are now public development material.
3. A numbered JSONL gzip in [results](results/) is the entire Wide game and end record. Its JSON gzip counterpart contains the first offer, or a null trigger if none. With no offer the full alternatives equal the original. With an offer, concatenate the original prefix before t and either arm of world 0 for a complete path. Subsequent worlds cover the 12 legal two-letter histories, one draw per stratum, sharing both conditional streams across each pair. The world index stored with each pair identifies its raw conditional draw. Each trace entry stores the public pre-lock observation and keys. The host is [host.rs](host.rs). It replays the baseline prefix, applies three fixed moves and calls the same Wide engine on each observation thereafter. No player is given the seed or the hidden suffix. [audit.py](audit.py) independently recomputes the menu from truncated history, checks full forward bounds and verifies the selected constructive paths with two movement implementations.
4. [paired_stats.py](paired_stats.py) gives each game equal weight. Match uses the last two preview slots of the observation at the third decision to select A or B. Reverse uses the opposite. Blind is a fair coin evaluated by its exact conditional expectation on the same two outcomes. The paired Match minus Blind gain is half of Match minus Reverse. The alternative gate only applies Match if it meets the global fixed-triple score at the same first offer. The score counts bag words for which a common three-move prefix has a static, legal suffix reaching six digs by eight and seven by ten on the same route. It does not predict whether Wide will execute that suffix. See the [full report](results/summary.json) and [checks](results/verified.json).
5. [Exploratory follow-up](FOLLOW.md) reuses the 12 probes per trigger. Only after the third lock can the fourth unseen piece be inferred from the first three reveals. At that point [follow.rs](follow.rs) looks up a constructive route using the public word. When available, it plays that suffix until the seventh dig, then immediately hands back to Wide. A null in a numbered [diagnostic](diagnostic/) archive reuses the original continuation for that arm. Enforcing a witness raised the matched joint hit rate from 12.4% to 59.0%, yet lost 1.21 digs by lock 24. It tests one deterministic witness order. Other routes to the same goal may leave better boards.

![Paired gain in digs after enforcing the same local objective](diagnostic/curve.svg)

## Why the opportunity can be a poor target

For each of 12 ordered histories let the two moves cover a and b of the two remaining orders. Sum positive differences a−b as P and opposite differences b−a as N. The rule permits only pairs whose strict preferences can be respected with a six-six assignment. If the two fixed scores are X and Y, the matched coverage is X+N = Y+P. It gains (P+N)/2 over a coin and min(P,N) over the stronger fixed move of the pair. Against the best fixed triple F anywhere on the board, subtract the acquisition cost F−max(X,Y).

On the 47 selected visits the pair gained 173 words but gave up 469. Across the 1,128 possible words the globally best fixed triples covered 964 and full adaptive Next-5 covered 985. The chosen matches covered only 668. These are local mask calculations on a selected population. [frontier.py](frontier.py) recomputes them. [ties.py](ties.py) integrates uniform balanced tie breaking, yielding +0.057 digs at lock 24 over a coin. Comparison against the better fixed move by coverage is inconclusive.

For the 333 matched worlds with a certificate, [exit_probe.py](exit_probe.py) evaluates the state immediately after dig seven. [Exit cost](../exit_cost/README.md) relaxes movement and support above six projected rows. Failure to dig in six further moves gives a lower bound of seven. On 123 paths even this optimistic bound makes the eighth dig later than Wide's actual eighth. On 114 of those, hole eight was already visible at the original decision. This excludes recovery by that particular milestone after those particular paths. It does not prove a loss in every possible continuation.

One **exploratory** forced continuation (game 37, conditional draw 6, arm A, lock 24) required a one-row spawn shift. The deployment checker conservatively rejects obstructed default spawns. [The offline check](check_follow.mjs) confirms the row-19 overlap and verifies the shift. [A separate replay](shifted.py) checks all 10,080 forced locks including that shift with the pinned reconstructor. Removing the entire game still gives −1.167 digs. The original prospective replay needed no shift extension. No deployment code changed.

## Run

From the repository root use Bash, GCC 14.2 with C++20, Node 24.22.3, Python 3.12.14, NumPy 2.3.5 and the pinned replay reconstructor. Use assertions. Full generation additionally needs the Rust project dependencies and toolchain (tested with rustc 1.100.1). Hardware was a Linux cloud Intel Xeon Platinum 8370C with four CPU slots. No Colab units were used.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/option_value/reproduce.sh
~~~

The default command rebuilds the public prefix tables, replays the recorded traces, regenerates the proof paths and recomputes statistics, the exit bounds and the figure in a temporary directory. To also regenerate all games and conditional interventions from the two registered random inputs use

~~~bash
bash research/option_value/reproduce.sh --regenerate
~~~

This rebuilds the frozen host and the separate exploratory host and uses repeat mode, never draw. It compares the full JSON contents apart from baseline wall times. Native builds can have different digests on other platforms. The author reran the archived-data analyses and separately regenerated the first triggered start with its twelve paired probes. A second full simulation of all 64 starts was not performed. The final analysis adds the visibility and curve tables to the same replay workflow.
