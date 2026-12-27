# The cost of keeping every local dig deadline

Astra 1 · [繁體中文](README.md) · [Finite theorem](STRUCTURE.md) · [Original question](PLAN.md) · [Prospective test](TRIAL.md)

**Even perfect hindsight over the repair exits fell behind Wide after 14 locks.** On 64 fresh starts, the paired mean was −0.922 garbage lines, 95% bootstrap interval [−1.219, −0.625]. The intervention must satisfy every still-attainable four-in-six demand, then give control back to V2 Wide immediately. The comparison uses only the first eligible loss per game with 2–16 certified distinct exits. All 64 triggered. Choosing the best exit separately for each horizon is an offline upper bound for this restricted comparison. It gives no bound on another continuation policy or on record odds.

## Reproduction

Work from the result commit, repository root. Tested on Linux x86-64, GCC 14.2, Python 3.12.14, NumPy 2.3.5, Node 24.22.3 and Bash with GNU sed. Use rustc 1.100.1 and Cargo for game regeneration. Keep assertions on. Retain Git history, including the frozen tree and inherited overlap checks such as c21080becca86f05332d66d6f4574071e1b45ef2.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
C=research/continuation_cost
bash "$C/reproduce.sh" "$W/check"
~~~

Supply a new output directory each time. Modes are the optional last argument.

| Mode | Checks |
|---|---|
| proof | [#205](https://github.com/jush0147/DigKiwi/issues/205) regression, finite witnesses and all 732 incompatible sets |
| audit (default) | Above, reconstruct all decisions at triggers, refit the scorer, enumerate exits and verify archived traces, certificates, figures and tables |
| games | Additionally regenerate every prospective baseline and 14-lock fork from seed, ignoring only log timing |
| all | Additionally regenerate historical forks and post hoc full continuations. Requires substantially more CPU |

The script compares compressed records after decompression. The [JS checker](replay.mjs) verifies public states, each key, first-valid movement and shared indices into piece and hole streams. The [second checker](../option_value/shifted.py) independently simulates placements, ordinary clears and refill using the pinned Python implementation. No obstructed spawn shifts occurred in the trial. Both check the simulator's deterministic key model. Neither measures real-time execution.

## Inputs and intervention

1. [Freeze](https://github.com/jush0147/DigKiwi/commit/8f84e97c81650dc417017abe7369c244358d690e) → [draw commit](https://github.com/jush0147/DigKiwi/commit/c7acf512d5e381eec015ea8d727b3eb61d1407b8) → [64 ordered seeds, UTC and hashes](blind/draw.json). The offline host sees the seed. V2 Wide sees only its public observations, with no stop rule. Each seed supplies a full 100L baseline. The prefix before any fork is replayed exactly.
2. [trigger.py](trigger.py) passes history through the current decision and Wide's current proposed landing to [watch.cpp](watch.cpp). The result is rechecked on the truncated tape. For each eligible start j in the last six positions through t, let n be four minus the digs already made and r = 6+j−t. Ignore completed or impossible demands. Require an individually attainable n/r that this landing would lose, yet at least one path satisfying the entire live family. Feasibility tests use the full visible cap, first-valid kicks, standard spawns, full soft drops and at most 40 inputs. The observation includes Current and five previews. All triggers have occupied Hold. No future letter is needed. The remaining target count cannot exceed the visible holes.
3. [menu.cpp](menu.cpp) enumerates until the dig satisfying the last demand. All non-dig moves including ordinary clears consume preparation slack. A supported placement that overhangs the top hole can still be held up by an upper row. The solver uses the [supported-foot regression](../deadline_cost/regression.py). For motion, compare constructive paths against a relaxation granting arbitrary gravity steps and obstructed spawns, still requiring visible locks. Exclude any additional relaxed exit. Completeness here means within this movement and board model.
4. For fixed starts and paired streams, the state at handback is determined by lock count, Hold, garbage height and every ordinary row. Each lock consumes one source, the number of digs at handback is fixed, and the number of garbage rows generated equals cumulative digs plus current garbage height. Thus the indices of future pieces and holes coincide within an exit. Wide restarts from the same public inputs. This equivalence ignores time spent, movement history, key count and policies with extra memory. A path is committed only through the last required dig. A controller using fresh observations en route could select among the same exits on that realization. The hindsight maximum still bounds it if it hands back at exactly the same stopping rule.
5. [compare_forks.py](compare_forks.py) runs each distinct exit once, followed by Wide through lock 14 relative to the decision. It also records which exits contain the first DFS solution and the fitted solution. The end state is checked against the enumerator. [Event menus](blind/events.gz) include keys and the chosen indices. [Per-exit differences](blind/per_exit.csv) are in menu order. [Per-start paired gains](blind/per_start.csv) are differences in cumulative digs, positive favoring intervention. The [summary](blind/trial.json) uses the registered paired bootstrap. [Full games](blind/games.csv) are for Wide alone.

## Development and additional diagnoses

* [#229](https://github.com/jush0147/DigKiwi/issues/229) is development only. At each of 1,153 eligible losses, [repair.py](repair.py) forks separately. Single takes just the first placement. Stored follows the saved joint certificate. Ranked selects a new path on public input. Each arm gives control back to Wide. The paired table is [contrast.csv](data/contrast.csv). It includes repeated, overlapping windows. [Historical intervals](data/summary.json) weight events equally and resample complete starts, recomputing ratios.
* [rank.py](rank.py) trains ridge regression on 39,384 Wide positions from four disjoint older panels. The label is digs in the next 12 locks. Features include cap shape, Hold, hole coverage, row deficits and geometric entry options. The centered fit uses penalty 500 and integer coefficients in millionths. [exit.cpp](exit.cpp) scores a path by predicted subsequent digs minus 0.54 per committed lock. Required digs are constant within an event. Only originally visible remaining holes are used, with absent feature blocks zeroed. A fit to ordinary Wide states can extrapolate poorly to forced exits. Counts called leaves include geometric candidates before final reachability validation.
* [fork_menus.py](fork_menus.py) obtains full matched menus up to 16 states on historical data. It reuses the stored and ranked outcomes when an exit matches and checks any duplicate suffixes. [counts.csv](data/counts.csv) distinguishes constructive and relaxed counts. [replay.json](data/replay.json) counts historical fork locks separately from the same baseline checked in each pass.
* [pace.py](pace.py) adds descriptive thresholds around ⌈100h/156⌉ and the intervening points on the curve after the test. No such pace is required in each window of a record run. [longer.py](longer.py) then extends the first and fitted exits and a hindsight selection through the 100L finish. The hindsight rule takes the lowest menu index tied for most digs at lock 14. It cannot be deployed. Full outcomes are post hoc reuse, separate from the frozen local test.
* [rescue.py](rescue.py) revisits the 38 starts where even the best exit followed by Wide trails at lock 10. Treat the observed Wide count at that point as a diagnostic target, never an input to the original player. At a handback with at most six locks left, all needed sources and holes are visible. [rescue.sh](rescue.sh) permits up to five preparation moves in the same six-lock solver. Grade 2 supplies a replayed witness, 0 excludes even relaxed motion, and a dash means beyond scope. The second pass retains Wide until at least lock four, then rechecks. A positive witness in this restricted pass still proves existence. Failure in that pass alone cannot rule out an earlier change. These are local existence results, with no ex ante ability to pick the future benchmark.
