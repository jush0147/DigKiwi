# Reproducing Lift and Reserve

[Report in Traditional Chinese](README.md) · [Geometric proof](GEOMETRY.md) · [Neon review](RESERVE.md) · [Lift protocol](LIFT_PLAN.md) · [Reserve protocol](PLAN.md) · [Conditional replication](RECHECK.md)

The two studies share an unchanged CPU V2 Wide player. The first registered 120 starts for a 159-piece target. The second registered 48 different starts after the target changed to 156. Each was run to completion without screening, replacements or early stops. The sampling manifests and conditional keys are public. Never reuse these starts for a fresh blind claim.

Run from the root of a full checkout. The archive uses Rust 1.100.1, GCC 14, Node 24.22.3, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0 and Matplotlib 3.10.8. Keep assertions enabled. The motion audit requires the pinned replay reconstructor. Three historical Git objects are needed by the checks. Fetch the corresponding branches if missing.

~~~bash
set -euo pipefail
R=research/reserve
W=$(mktemp -d)
D="$W/results"
L="$W/lift"
E="$W/development"
for a in results lift development; do cp -r "$R/$a" "$W/"; done
git fetch origin research/first-principles-sub160 research/convert-v2-paired-eval-5000 codex/bag-cap-bound
for ref in c21080be 2aacb765 5e4c425e; do git cat-file -t "$ref"; done
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
export CARGO_TARGET_DIR="$W/build" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
~~~

## Check the two-pattern proof

A 115-lock finish needs every non-O piece to dig. The first five digs therefore occur within six locks, using at most the first bag. The six consecutive visible draws determine its seventh member. Five garbage holes are already visible. The geometric enumerator allows all supported landings, a superset of reachable placements. A maximum of 4,796 out of 4,800 legal first bags rules out a single universal hole pattern. The separate constructive search uses only Hold, spawn rotations, horizontal taps and hard drop. It covers every first bag using the union of two patterns. This is a five-dig certificate. No full 115-piece game is claimed.

~~~bash
g++ -std=c++17 -O3 -Wall -Wextra "$R/five.cpp" -o "$W/five"
python3 "$R/five.py" "$E" --binary "$W/five"
python3 "$R/cover.py" "$E"
python3 "$R/straight.py" "$E"
python3 "$R/verify_routes.py" "$E"
python3 "$R/kernel.py" "$E"
for f in five.txt.gz five.json cover.json routes.json.gz straight.json verified.json kernel.json; do
  cmp "$E/$f" "$R/development/$f"
done
~~~

The two movement checks use different hole tails. The Python test exercises the pinned engine's spawn, ghost, shift and rotation logic with a separate deterministic garbage fixture. These are synthetic offline starts. Gzip bytes can vary between Python and zlib releases. Compare decompressed contents in that case.

## Check both blind archives

~~~bash
python3 "$R/check.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/score.py" "$D"
python3 "$R/pressure.py" "$D" "$E"
python3 "$R/headroom.py" "$D" "$E"
python3 "$R/intervene.py" "$D"
python3 "$R/transfer.py" "$D"
python3 "$R/repeat.py" "$D"
python3 "$R/lift_trial.py" archive "$L"
sed 's:reserve/check.py:reserve/lift_trial.py:' "$R/extended.sh" | sh -s "$L"
python3 "$R/lift_eval.py" "$L"
python3 "$R/evidence.py" "$E"
python3 "$R/test_lift.py" -v
python3 "$R/test_reserve.py" -v
diff -rq "$D" "$R/results"
diff -rq "$L" "$R/lift"
python3 "$R/figure.py" "$E"
~~~

The archive verifier first checks the historical 161-lock prefix. The extension edits an isolated copy to check the entire game. Both paths replay original inputs and Glide. The sed command only selects the 48-opening driver for the second archive. Lift checks permanent row IDs after all simultaneous clears at every visible prefix. Raw machine timings are preserved. Run the test files as separate programs so each loads its own registered sample size.

## Rebuild the CPU tools and recheck the estimates

~~~bash
cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
cargo build --locked --release -p blockfish --features reserve-study --example reserve_features --example reserve_combo
cargo build --locked --release -p blockfish --features reach-study,split-study --example prism_pairs
cargo build --locked --release -p blockfish --features prism-audit,scout-study --example prism_probe
cargo test --locked --release -p blockfish --features reserve-study,block-stacker --lib
cargo test --locked --release -p blockfish --features reserve-study --example reserve_combo
C="$B/examples/reserve_combo"
F="$B/examples/reserve_features"
H="$B/examples/prism_pairs"
P="$B/examples/prism_probe"
RESERVE_COMBO="$C" python3 "$R/test_reserve.py" -v
python3 "$R/score.py" "$D" --combo "$C"
python3 "$R/lift_eval.py" "$L" --binary "$C"
python3 "$R/evidence.py" "$E" --play "$B/digkiwi-play"
python3 "$R/intervene.py" "$D" --features "$F"
diff -rq "$D" "$R/results"
diff -rq "$L" "$R/lift"
~~~

Both proof replays check deterministic columns in saved CSVs and keep archived times. The example also accepts one public spawn per line with --check 156. To type-check the optional Windows build with the corresponding Rust targets installed, use the following commands. This does not run Windows.

~~~bash
for target in x86_64-pc-windows-gnu x86_64-pc-windows-msvc; do
  RUSTFLAGS='' cargo check --locked --target "$target" -p blockfish --features reserve-study \
    --example reserve_features --example reserve_combo --bin digkiwi-decide
done
~~~

## Replay all registered inputs from scratch

Use new directories. The reproduce flag allows a different local binary hash. Preserve the manifest and cache together if a run is interrupted. Machine-dependent times, archive hashes and loaded-clock results can change. Compare moves, final counts and deterministic proof columns. The intervention host is a separate conditional simulation build. It restores the observed state before replacing both hidden streams and handing public spawns to Wide. Only the evaluation host gets the seed. No intervention changes the full-game results.

~~~bash
mkdir "$W/primary" "$W/geometry"
cp "$D/draw.json" "$W/primary/"
cp "$L/draw.json" "$W/geometry/"
python3 "$R/draw.py" "$W/primary" "$B/digkiwi-play" --reproduce --raw "$W/raw"
python3 "$R/check.py" archive "$W/primary" --raw "$W/raw"
sh "$R/extended.sh" "$W/primary"
python3 "$R/score.py" "$W/primary" --combo "$C"
python3 "$R/lift_trial.py" play "$W/geometry" --binary "$B/digkiwi-play" --reproduce --raw "$W/raw48"
python3 "$R/lift_trial.py" archive "$W/geometry" --raw "$W/raw48"
sed 's:reserve/check.py:reserve/lift_trial.py:' "$R/extended.sh" | sh -s "$W/geometry"
python3 "$R/lift_eval.py" "$W/geometry" --binary "$C"
python3 "$R/intervene.py" "$D" --host "$H" --probe "$P" --features "$F" --cache "$W/pairs"
python3 "$R/repeat.py" "$D" --host "$H" --cache "$W/repeat"
mkdir "$W/fit"
python3 "$R/model.py" "$W/fit" "$W/training.npy" --binary "$F"
~~~

The fitted model in development/after.npz stays fixed during evaluation. Training uses older games only. The fixed 24 epochs trigger a convergence warning. The original 159-piece fixture in evidence.py uses the historical uniform source and is excluded from all fresh samples.

## Isolate the diagnostic dependency

The scripts compile the pinned Neon tree in temporary directories. They expose the snapshot converter to a test example. The second build masks unrevealed holes only for mode 2 before the shared prefix. Both tests use identical public observations and invented suffixes. No genuine hidden sequence is needed.

~~~bash
mkdir "$W/masked"
sh "$R/isolate.sh" "$W/original"
python3 "$R/isolate.py" "$E" "$W/original"
sh "$R/isolate.sh" "$W/fixed" mask
python3 "$R/isolate.py" "$W/masked" "$W/fixed"
python3 - "$E" "$W/masked" <<'PY'
import json, sys
from pathlib import Path
a,b=[json.loads((Path(p)/'isolation.json').read_bytes()) for p in sys.argv[1:]]
assert a['summary']==dict(n=48,first_action=3,cost=39,nodes=48)
assert b['summary']==dict(n=48,first_action=0,cost=0,nodes=0)
for x,y in zip(a['cases'],b['cases'],strict=True):
    assert x['obs']==y['obs'] and x['masked']==y['a']==y['b']==y['masked']
PY
~~~
