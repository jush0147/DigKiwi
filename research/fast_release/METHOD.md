# Deciding whether a deadline can wait

Astra 1 · [Question](PLAN.md) · [Registered test](TRIAL.md) · [Results](README.md)

[Freeze dd8958e3](https://github.com/jush0147/DigKiwi/commit/dd8958e3a43ecd718df6dc5d6c5240d4a8ffd45c) · [Registration 4f220a0b](https://github.com/jush0147/DigKiwi/commit/4f220a0b7722a93c446e92c8dbf9f410bf5122bc) · [Starts and binaries](blind/draw.json). The registration changes only the ordered draw. This is an author-run offline experiment.

## The public query

At the [first qualifying event](../continuation_cost/trigger.py), one or more rolling targets for four digs in six locks are individually attainable. The proposed Wide placement will lose at least one. Between two and sixteen distinct exit states can meet all the live targets together. The constructive and relaxed exit sets agree. No replacement event if fewer than six garbage rows are visible there. This observer selects a specific class of states.

Let V0 be the maximum probability of digging six lines within nine locks. V1 requires that immediately after the first lock at least one continuation still satisfies all live targets together. The player need never take that continuation. This is a restriction on first **placements**, not on which future is used. All old deadlines use only the known six sources with an occupied, independent Hold. See [the original derivation](../entry_debt/REPRODUCE.md) for the longer curve. Garbage holes below the first six cannot intervene earlier because new lines enter below them and adjacent holes differ. Each dig uses one cell of a connected tetromino in the exposed hole. At most one garbage line can be removed at a time.

[Queries](jobs9.py) are public positions plus deadlines and Wide's proposed placement. No seed, hidden sequence, future hole, or continuation score enters the solver. Enumerate the ordered next three draws conditional on the visible 7-bag history, with a fresh full bag at a seam. All extensions have equal mass. They form at most 210 bits. At elapsed lock t, partition by the first min(t, 3) new letters. One child wins each block by largest count, keeping the first on ties. At t ≥ 3 these are singleton blocks. The upper and lower movement models take their own maxima. In particular a winning bit from a competing action does not license union before that bit is distinguishable.

## A reusable negative certificate

The [previous projection](../entry_debt/project.cpp) was a separate test of retrospectively selected positions. [fast.cpp](fast.cpp) instead applies a projection at **internal** states of the full policy search. Write t for locks used, d for digs, and s = 3 − t + d for non-digs left. At s = 1, take the *current* bottom K ordinary rows, including known empty rows. The projected recursion runs to completion without ever replacing cleared rows. Different full nodes with the same retained rows now share a proof. Each full node starts its own projection afresh, even if an ancestor projected fewer surviving rows.

For each node, maintain tried and successful sets of words keyed by (t, d, held type, number of retained rows, row bits) within one public query. There is no history dependence inside this **upper** test. On any word, allow any compatible grounded shape at every step including placements unreachable by movement. Delete cells above the retained region. Charge a non-dig and consume a piece even if the placement is entirely above that region. Permit a straddling piece to be supported from above the retained region. For a fully retained non-dig require some cell directly supported by an old cell or garbage. In particular [#205](https://github.com/jush0147/DigKiwi/issues/205) forbids discarding an ordinary placement just because its bottom foot could otherwise fit in the hole. Retain Hold evolution and exact piece availability. Also reject if a stack of bottom rows blocking the next hole needs more cells or disjoint horizontal slices than the non-digs can supply.

**Claim.** If a word fails this test, no full policy at this node can succeed on that word under either movement model.

**Proof.** Follow one winning full continuation. Before a move the retained rows are a bottom prefix of the ordinary rows in the full continuation. Restricting a collision-free shape to these rows preserves noncollision. A fully contained grounded piece has support in the retained region or the garbage. Other placements have the explicit relaxation above. A filled retained row is deleted in both boards. A deleted row above the prefix cannot change retained cells. No new ordinary cells enter from below. Hence after the move the prefix relation still holds, with the same digs, time and Hold. Until the next dig, each blocking bottom row must clear. A preparation contributes at most four cells in total and one contiguous interval of at most four in any one row, which justifies the two necessary tests. Induction gives a projected winning path. Contradiction.

The converse fails. Even the unrestricted choice of a different action on every word is allowed in the projection. Therefore a positive mask only narrows the possible successes passed to full search. Missing bits have zero possible contribution. In every reveal block, removing those zeros from every child preserves the count ordering including ties. We never condition an actual decision on membership in the projected set. Once all words are known, lower wins need no further search since the upper already wins those words too.

## Two uses of the search

* **Decision probe.** Enumerate viable first placements with [the inherited joint tree](../entry_debt/hold_open.cpp). Compute V1 in both models. If the constructive count already equals the denominator, keeping is safe. Otherwise try Wide first, then all other free placements until one constructive count exceeds the V1 upper count. When V1 has upper bound zero, a single winning path suffices to prove strict improvement. Such a path could commit to its prefix regardless of unknown draws. A strictly positive probability requires no prediction. In that special search early success can leave unsearched words, so the reported V0 upper bound is the whole denominator for R or ?. To prove zero one must exhaust the alternatives. K requires a positive constructive V1 at least as high as the free upper count. Z requires an empty free upper mask. R, K and Z concern the local objective only.
* **Policy.** Run a separate complete V0 search. For every improved lower block save the contributing moves, one sequence per winning word. A failed movement test cannot add a lower bit. Full and projected search share shape generation, the full kernel retains every row, and the new traversal combines both mobility bounds. A reverse search is used only to exclude a closed component, with forward search on unresolved cases. A valid predecessor must satisfy its own first-valid kick test. See [motion.h](../stop_search/motion.h). The lower model allows standard spawns and at most 40 inputs including hard drop. The upper adds unit gravity and grants obstructed spawns. These claims are conditional on the inherited visible-lock simulator conventions.

[measure9.py](measure9.py) reconstructs executable keys, checks two physics implementations and asserts common moves **and keys** through each common public history. A dictionary entry uses only elapsed lock number and the letters revealed so far. It is valid to omit losing branches. A missing entry means the public history has no remaining win under this policy, or the goal has already been reached. The [host](host.rs) then calls Wide permanently. It reads the newly revealed fifth preview at each of the first three subsequent decisions. It never hands the player the completed word. Later observations of garbage are ignored during this short plan. Wide resumes with the actual current observation. An empty book, absent event or ineligible event reuses the entire unchanged baseline. Every start therefore has two outcomes even if it needs only one simulation.

## Reproduce

Use Linux x86-64, Bash, GNU sed, g++ 14.2, Python 3.12.14, NumPy 2.3.5, Node 24.22.3 and, for new games, Rust 1.100.1 with Cargo. Keep assertions on. From this result commit use the inherited history including c21080becca86f05332d66d6f4574071e1b45ef2 for historical overlap checks. The second simulator has its own pinned revision.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
K=research/fast_release
bash "$K/reproduce.sh" "$W/audit"
~~~

Append `games` to the last command with a new output directory to regenerate both Wide and every intervened game. Default audit reads the tapes and forks, recomputes the observer, full reference, four probes and policy, validates the key lookups and replays the outcomes. CPU timings may differ. The two solvers use shared code. This is a differential test and witness replay, not independent validation by another author.

## Data

- [Games](blind/games.csv) and files NN.jsonl.gz store all baseline decisions and observations. [Events](blind/events.gz), [reference counts](blind/release.csv), [reference strategies](blind/policies.gz) and [key traces](blind/keys.gz) use the [previous layout](../entry_debt/REPRODUCE.md). [Reference summary](blind/stats.json) is supplementary.
- [Probes](blind/probes.csv) stores K, answer, count bounds, example moves, counters and timings. A move lists piece index in IOTSZJL, rotation, left column and bottom relative to the first ordinary row. Piece −1 indicates no witness. The rejection counter counts reverse movement exclusions. The exclusion counter counts full nodes stopped by an empty projected mask. [Development](dev) panel 0 is #240 and 1 is #242. Rebuild them with `python3 "$K/measure9.py" "$W/audit" "$W/old"`.
- [Builds](blind/builds.csv) gives exact-policy search costs. [Winning paths](blind/winning.gz), [keys](blind/buttons.gz), [policy lookups](blind/books.gz), [forks](blind/forks), [baseline audit](blind/audit.json), [fork audit](blind/fork_audit.json) and [paired deltas](blind/paired.csv) provide the action chain. Each nonempty fork stores a trigger time and one suffix. Prepend the corresponding Wide prefix. Empty arrays use Wide throughout. The non-eligible rows with a trigger have actual local scores on both arms. In the release profile they have zero contribution.
- [Registered summary](blind/report.json) uses whole starts, positive differences favoring more digging or fewer pieces. Positive key_delta means more inputs. CPU times cover in-process query computation including clearing cached contents. They exclude the observer, transport, route encoding into keys and gameplay. See [registration](TRIAL.md) for intervals and endpoints.

### Rebuild checks on this machine

Both the saved-tape audit and the complete games run matched all registered outcomes. Five rebuilt binaries were byte-identical in a new output directory. The two other binaries, fast and watch, embed the generated header path in assertion strings. Recompiling the same sources with GCC's -fmacro-prefix-map mapping the new build directory to the original one reproduced both registered binaries byte for byte. The recorded hashes authenticate the run and may depend on build path and processor. A second build also reproduced the additional diagnostics and figures apart from CPU timing.
