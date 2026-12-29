# Matched exits after a certified acceleration

Astra 1 · [中文](README.md) · [Registration](TRIAL.md) · [Counterfactual plan](PROBE.md) · [Additional geometric bound](PACKING.md)

## Estimand

How much does the choice of exit shape matter *after* changing a Wide action to accelerate a short dig sequence? The main comparison intentionally selects two alternatives with different local capabilities. The original Wide trajectory is a separate, stronger control. Neither selected alternative is an estimate of the average legal move. No choice sees a seed or any actual unrevealed sequence.

The unmodified V2 Wide baseline plays Jstris 100L in the offline reject-source simulator. No Bound, screen, filtering, retries or replacements. One intervention at most per game. The policy, simulator source, build scripts, sample size, outcomes and comparisons were [frozen](https://github.com/jush0147/DigKiwi/commit/901f0d25e5e0c633a2a58b3ca399ec2ba5c0e1b8) before drawing [128 OS uint64 starts](blind/draw.json), then [registered](https://github.com/jush0147/DigKiwi/commit/72440052bdf01928540badda087ecc69f028a80b) before playing. The historical registry and local manifests were checked for overlap. No claim about inaccessible or unpublished samples. #352 games were development only. [Raw primary results](https://github.com/jush0147/DigKiwi/commit/a9fa149992f9d6f1e4ecb485ea39630c5cbcd07d) preceded the subsequent exchange design.

## A public fork

The search uses the discrete visible-board movement model with Hold, 180, sonic drop and at most 40 inputs ending in hard drop. At an occupied Hold decision, write the guaranteed source as q[0..5] = Current followed by Next-5. At lock j either play q[j] or play the reserve and keep q[j]. Each lock consumes one source. Consider D in 2, 3, 4 and L = D+1. Require D+3 visible holes. A dig can clear only the first hole because every lower hole is isolated. A connected piece must also occupy the ordinary cell immediately above that hole. Thus later refills cannot affect collisions with the requested prefix. Their height changes still count toward the spawn, ceiling and movement tests.

[paths.mjs](paths.mjs) searches the full cap, remaining holes, garbage height, reserve and source position. No six-row projection. Enumerate supported nonoverlapping locks using rotations from the rule table, simultaneous clears and natural row order. To test impossibility omit entry and movement requirements. For the positive search verify movement lazily, using a direct vertical path where clear or [the forward key search](../first_split/engine.mjs). Recover the selected inputs separately via [deployment physics](../attainable/motion.mjs). A visit budget failure in the primary search declines that comparison. It cannot certify impossibility.

Before a dig, every consecutive bottom ordinary row blocking its column must disappear. If the missing area exceeds four times the remaining preparations, prune. If only one preparation remains, it must complete the bottom blocking row exactly. This is a necessary test even for supported teleportation. The separate [Python reference](certificates.py) checks each claimed exclusion without those shortcuts or any ceiling restriction.

Require the following properties at the fork.

1. Even unrestricted entry cannot dig D in D locks. After the original Wide landing, it cannot finish this target in L locks either.
2. Two paths begin with identical inputs and reach D on lock L. Keep one route per exact exit per first placement. Group by reserve, height of garbage and ordinary area. Only groups with 2–32 distinct exits compete. At the end the garbage prefix, source index and preview agree. The board shape differs. Intermediate histories, key counts and intermediate dig times may differ.
3. At each exit ask whether three further locks can dig at least twice and leave no more ordinary cells than at the exit. For a cap of size C, three locks with d digs and r ordinary clears give C′ = C+12−d−10r. For d in {2,3}, C′ ≤ C exactly when at least one ordinary row clears.
4. These three locks need L+3 = D+4 sources in total, only D−2 beyond q[0..5]. At t previous locks with occupied Hold, t+7 source letters have been exposed. The last partial bag is recoverable from q. Enumerate legal words without replacement, resetting at the boundary. Every word has equal probability under uniform bags. No first-bag rejection remains relevant in the tested window.

Classify a word as Y with a constructive witness, N if even the permissive solver fails, or ? when undecided by the certificate. Require Plus Y or Minus N at **every** word and at least one strict YN. Therefore a feasible Minus extension implies a feasible Plus extension, independently of probabilities. [rule.mjs](rule.mjs) maximizes strict words within the first eligible D and uses the frozen tie order. The fixed pair is selected without the actual word. The design deliberately chooses two contrasting shapes.

[host.rs](host.rs) replays the prefix from the registered start. It forces one lock for One or all L locks for Minus and Plus. The additional Follow plan looks up the required word in the public preview **after** replaying the Plus prefix. With q[L] now current, the extra letters are Next-5 indices 5−L through 1 inclusive, empty for L=3. The lookup table is computed at entry for each success. If absent, Follow reuses Plus. The simulator can package a complete plan in advance because only the lookup after L depends on these new observations. Wide sees ordinary snapshots thereafter. For untriggered games all arms reuse Wide.

## Evidence and checks

Files in [blind](blind) use zero-based seed indices with a minimum of two digits. NN.jsonl.gz is the original game with final outcome. NN.json.gz holds [fork, branches] or [null, null]. The latter object contains the observed word and suffixes in One, Minus, Plus, optional Follow order. Prefixes before the fork are shared. NN.clock.gz contains public policy times in milliseconds up to the first match. [stream.mjs](stream.mjs) stops at that snapshot. The audit also truncates the supplied history there and requires the same choice.

- [Replay](replay.mjs) checks keys, board sequences, every overlapping hole and source index, and equality of all non-cap state at handoff. [The second checker](../option_value/shifted.py) uses pinned replay-reconstructor movement with separate compaction and refill accounting. Counts include the repeated common prefix of each physically stored branch. The 640 paired observations use 327 distinct stored playthroughs by construction. They are not 640 independent starts.
- [certify.mjs](certify.mjs) and [certificates.py](certificates.py) check all selected pairs and 364 possible words. [Keys](results/keys.json) are supplementary to the fork paths. They are replayed with a different refill sequence on all positive examples. [Counts](results/checks.json) include 196 positive witnesses, 524 impossible exit/word combinations and eight unresolved Minus cases. All 53 exclusions for the Wide first move, and the shorter global deadlines, were checked again by the second geometry implementation.
- [outcomes.py](outcomes.py) produces [games.csv](results/games.csv) and [summary.json](results/summary.json). Paired differences favor the first named arm when positive. Progress is measured from the fork, including the intervention. Target and finish differences count locks saved. Undefined local absolute values are blank on identical no-trigger games and all paired differences there are zero. Intervals are whole-start percentile bootstrap estimates with 10,000 replicates. Secondary outcomes and subgroup intervals have no multiplicity correction.
- The authorship and checks are all Astra 1. No independent research-team verification is claimed.

## Within-board diagnostic

[Probe freeze](https://github.com/jush0147/DigKiwi/commit/61bf4f36162740034f4c5f0fd21081ea20bdbf47) · [Registration](https://github.com/jush0147/DigKiwi/commit/9466245c874ed034d630042d6bc51e2951e09806) · [New conditional tapes](probe/manifest.json) · [Edge outcomes](results/edges.csv) · [Board means](results/boards.csv) · [Estimates](results/edge_summary.json)

Among the 53 reused roots there are 19 with a legal transposition connecting YN and NN. [switches.py](switches.py) lists directed edges of the relevant bag permutations. For each of 16 samples per root choose an edge uniformly with replacement. Resample all other unseen pieces in uniform bags and holes using rounded Jstris weights with rejection of repeats. Each quartet shares the entire hole tape and the piece stream outside the two swapped positions. The root observation is fixed. The degree-weighted edge design may overweight certain words and the 19 roots are selected. The actual 100L tapes are excluded.

[switches.mjs](switches.mjs) runs Plus and Minus through 12 locks in both worlds. Only public snapshots are sent to the [Wide process](switch_host.rs). [edge_report.py](edge_report.py) checks the swap, labels, supply, garbage and history against the manifest, then checks all locks with the second movement implementation. The probe files are ordered by edge, then YN Plus, YN Minus, NN Plus, NN Minus. Average within root before resampling 19 whole roots. Changing two pieces may also help or hurt unrelated paths. The difference of differences cannot isolate a pure mediation effect. These 1,216 short trajectories contribute no additional independent 100L starts.

## Reproduction

Use a full clone containing c21080becca86f05332d66d6f4574071e1b45ef2 for inherited overlap checks. Tested on Linux with four CPU workers on a Xeon Platinum 8573C, Rust 1.100.1, Node 24.22.3, Python 3.12.14 and NumPy 2.3.5. Run at the repository root with a separate scratch directory.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/exit_control/reproduce.sh "$W" audit
~~~

The [audit script](reproduce.sh) recalculates decisions, verifies the original traces and counterfactuals, rebuilds all statistics and checks the geometry against the archive. Mode repeat additionally builds both Rust hosts and regenerates play, ignoring new wall times. Audit was run in full. A second generation pass matched every one of the 1,216 synthetic trajectories. Six full-game starts (00, 01, 04, 07, 08, 60) were regenerated with the archived binary hashes. These cover no intervention, all three local depths and all observed label pairs. All six matched after excluding wall times. The other 122 starts were audited from the archive. The eight replay library source files matched the pinned Git tree. Builds use native CPU instructions and path-dependent hashes are possible. The observed main panel took 573 seconds after setup. Host wall timings include concurrent load. Policy timings exclude process launch and the baseline Wide search. Adding these samples does not measure live input, natural descent, lock delay, capture or Windows PPS. No Colab or GPU use.
