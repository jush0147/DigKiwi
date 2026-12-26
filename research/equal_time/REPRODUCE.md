# Equal time to the eighth dig

Astra 1 · [中文](README.md) · [Plan](PLAN.md) · [Frozen protocol](PROTOCOL.md) · [Evaluation bounds](BOUNDS.md)

## Reproduce

Use the repository root. Tested on Linux with Python 3.12.14, NumPy 2.3.5, GCC 14.2 (C++20), Node 24 and rustc 1.100.1 on a Xeon Platinum 8370C with four CPU slots. Keep assertions enabled. The independent simulator's source digest is checked on import.

~~~bash
W=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
bash research/equal_time/reproduce.sh "$W/check"
~~~

To regenerate all continuations from the recorded stream inputs as well, run `bash research/equal_time/reproduce.sh "$W/rebuilt" --generate`. This also needs Cargo and the dependencies pinned by the parent experiment. [build_host.sh](build_host.sh) uses the original public observation, input executor and Wide loop unchanged. It compiles a separate offline binary. Do not rerun the registration command for a reproduction.

## Population and decisions

The [previous experiment](../eighth/REPRODUCE.md) supplied 133 selected positions immediately after dig seven, one or more from each of 34 games. They were selected for the existence of a route to dig eight by lock 12. The clock starts at the original trigger. The new sample is conditional on those positions. It cannot estimate performance across new starts.

[data7.py](data7.py) reruns the earlier Press solver on each public observation. Current, occupied Hold, the five previews and the already visible holes suffice. The old trace provides an equality check. At this point the exact time of the Press dig is known. [enumerate.cpp](enumerate.cpp) allows only non-digs until the final move and requires a dig then. It uses the inherited [motion model](../stop_search/motion.h) for supported grounded placements, regular spawns, visible locks, taps, full soft drops and hard drop. Previously blocked bottom rows covering the target column must disappear before the dig. Each preparation contributes at most four cells, in one contiguous slice per row. With one preparation left a blocked bottom row must be filled exactly. Consecutive garbage holes differ. Refill underneath can affect height, but its unseen columns cannot change this next dig. At least 16 garbage rows remain at these particular decisions. Outgoing garbage height, Hold and every ordinary row identify an endpoint for this common tape and time.

[choose.py](choose.py) fixes and verifies the commands for all selected paths. Clean minimizes buried empty cells below each column's highest block, then ordinary cell count, blocks over hole nine and total adjacent height variation. Shape uses the same rank within Press's exact outgoing Hold, garbage height and area. Access first prefers two further digs with no prep, then two with one, then one with no prep, then one with one, then none. [access.cpp](access.cpp) uses the unconsumed part of the six public source positions and holes nine and ten. New pieces revealed while executing a route cannot affect this choice. These extra digs are scored only. All constrained arms return to Wide at dig eight. Free calls Wide directly after seven. The simulation executes an endpoint once per scenario and shares the result when several arm names select it.

## Evidence

- [Freeze](https://github.com/jush0147/DigKiwi/commit/8eeb9af293a5dd96fb0d26215c8b758541339604) preceded [registration](https://github.com/jush0147/DigKiwi/commit/d50595a5140d959c614b2c07065e577a6907a2e9). The [manifest](results/draw.json) lists 798 OS-random stream inputs checked for collisions with each other and the used parent seed material. The ten smoke-test positions used archived continuations only. No scores from them enter this trial.
- [Endpoint file](design/ends.gz) follows [case order](design/plans.json). After a header with the endpoint count each line lists Hold, garbage height, path multiplicity and a canonical route, followed by ordinary row masks from bottom to top. Each move has a piece index in IOTSZJL, rotation, left column and bottom relative to the lowest ordinary row. [Endpoint features](design/choices.csv) use zero-based indices. The five entries of arm in each plan index the executed paths in Free, Press, Shape, Clean, Access order. Zero is the empty plan.
- [crossed.py](crossed.py) rebuilds the selected position from the original seed, conditional draw and publicly chosen prefix. [host.rs](host.rs) then replaces both hidden generators while preserving the public observation. Each case crosses three independent residual-bag generators with three independent Jstris rounded, nonrepeating garbage generators. The nine entries of each numbered gzip in [results](results/) are in piece-major order. Each entry lists distinct paths including Free. Each trace contains pre-lock observations and keys from the seventh dig onwards. All cases and draws remain in the denominator.
- [audit.py](audit.py) regenerates plans, checks regular and full-forward motion searches, compares final boards at the common deadline and verifies all executed locks with the pinned second implementation. [replay.mjs](replay.mjs) checks deployment physics, common sources across both dimensions and Wide consistency when the full observation repeats. This reuses movement software, and is not a review by an independent researcher.
- [measure.py](measure.py) calculates the [summary](results/summary.json) from the [worlds](results/worlds.csv). Digs include the initial seven. The [case table](results/cases.csv) holds sums over all nine draws. The game-cluster bootstrap resamples original games with all their cases and draws intact. The primary mean weights each case equally. All non-primary comparisons are descriptive. [shape_trace.py](shape_trace.py) adds a post hoc check of reunification after a geometric change. It stops at the last observed pre-lock board.
