# Reproducing Branching

[繁體中文研究報告](README.md) · [Protocol](PLAN.md) · [Manifest](results/draw.json) · [Paired outcomes](results/paired.csv) · [Inputs and observations](results/games.zip)

We tested whether playing out an exact short-term plan improves a 100-line Cheese Race. V2 Wide and a challenger shared 80 fresh, unscreened starts. The challenger could intervene once, for up to eight locks. It increased the number of six-dig successes within eight locks from 8 to 61 among 73 changed starts. Clearing the same seven holes took 2.34 extra locks on average in those starts. Across all 80 pairs the challenger finished 2.46 pieces later, with a paired 95% bootstrap interval of +1.16 to +3.76. Both best finishes were 174. Neither player reached 156 in any of the 20 projected three-minute sessions. This small offline study cannot resolve record odds.

![Mean paired progress and time to reach the seventh hole](results/horizon.png)

The [frozen program](https://github.com/jush0147/DigKiwi/commit/4ddd088380af3c5c9aa9033120dbbac47d6462aa) preceded the OS draw and [registration](https://github.com/jush0147/DigKiwi/commit/e421e4d1fba19628f117bbc1b0a5bed18c29b5cd). All 160 games ran to completion with no stopping or screening. The time model replays Combo separately. Four starts per session, 10 seconds per start and 3.7 PPS are modeling choices. All games are CPU simulations. Input checks do not measure gravity or real-time execution on Windows. No official Jstris record is claimed.

## Reproduce the counterexample first

Run these blocks in one Bash session from a full checkout. Keep assertions enabled. The first block only needs Python and Node. Tested with Python 3.12.14, Node 24.22.3, GCC 14.2, Rust 1.100.1, NumPy 2.3.5, SciPy 1.17.0 and Matplotlib 3.10.8.

~~~bash
set -euo pipefail
R=research/branching
W=$(mktemp -d)
D="$W/development"
F="$W/archive"
mkdir -p "$D"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLCONFIGDIR="$W/mpl"
python3 "$R/test_branching.py" -v
python3 "$R/case.py" "$D"
cmp "$D/example.json" "$R/development/example.json"
node "$R/example.mjs" "$D/example.json" > "$D/replay.json"
cmp "$D/replay.json" "$R/development/replay.json"
~~~

Reserve game 005 after 63 locks has L active, S held, IOJST in preview and eight visible holes in columns 52647675 from top to bottom. The next unseen draw begins a fresh bag. Every legal landing belongs to a larger set of grounded placements, with no height or movement restriction. The Python recursion permits advance knowledge of the suffix to bound each root from above. It then constructs hard-drop witnesses that share the same moves until the relevant draws are visible. Node verifies this shared-prefix property and reconstructs the physical inputs. Each goal is solved separately.

| First landing, zero-based left column | Six digs by lock eight | Seven digs by lock nine |
|---|---:|---:|
| Hold, S clockwise at 4 | 40/42 | 0/210 |
| L counterclockwise at 4 | 6/42 | 29/210 |
| All other grounded first placements | 0 | 0 |

The public witnesses attain the upper bounds in all four cells. Wide actually chose L. After S, all states reaching six digs within budget take exactly eight locks. Even a superset admitting extra suffixes has just nine possible masks for the lowest ordinary row. Every mask occupies column 7. The seventh hole is isolated until that row clears, which costs at least one additional lock before the next dig. The example was selected retrospectively. Its exact solution concerns these two objectives only.

## Check the archived games without playing again

~~~bash
cp -r "$R/results" "$F"
python3 "$R/analyze.py" "$F"
diff -rq "$R/results" "$F"
python3 "$R/exits.py" "$F"
cmp "$R/results/exits.csv" "$F/exits.csv"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/check.py" archive "$F"
bash "$R/extended.sh" "$F"
cmp "$R/results/extended.json" "$F/extended.json"
~~~

The first physics pass verifies the archive digest, original inputs, Glide and the 161-lock prefix. The extended check prepares a temporary copy of the independent verifier with the finish limit raised to 240 and the old 161-piece supply calculation clamped at zero. It verifies both input paths through all 29,549 locks. Expected counts are 160 finishes, zero mismatches and zero ignored inputs. For plots, running `python3 "$R/figure.py"` regenerates the tracked figure from the tracked tables. Rendering can vary across systems.

[exits.csv](results/exits.csv) is a hindsight diagnostic for 40 selected cases with a visible seventh hole at entry and an actual seal at the sixth dig within eight locks. Its numbers give the earliest prefix length from which even knowing the realized draws cannot achieve six digs by eight with an empty cell above hole seven. Zero means infeasible before playing the first move. The two columns allow direct drops in six rows or all grounded placements at arbitrary height. The decision client never imports this diagnostic.

## Rebuild the CPU tools

~~~bash
export CARGO_TARGET_DIR="$W/target" RUSTFLAGS='-C target-cpu=native'
g++ -O3 -std=c++17 -march=native -Wall -Wextra "$R/branch.cpp" -o "$W/solver"
g++ -O3 -std=c++17 -march=native "$R/extend.cpp" -o "$W/extend"
cargo build --locked --release --manifest-path "$R/Cargo.toml"
cargo build --locked --release -p blockfish --features reserve-study --example reserve_combo
cargo build --locked --release -p blockfish --features reach-study,split-study --example prism_pairs
H="$CARGO_TARGET_DIR/release/branching-host"
C="$CARGO_TARGET_DIR/release/examples/reserve_combo"
P="$CARGO_TARGET_DIR/release/examples/prism_pairs"
python3 "$R/analyze.py" "$F" --combo "$C"
python3 "$R/witness.py" "$F" "$W/solver"
diff -rq "$R/results" "$F"
~~~

The diagnostic extension includes the frozen solver with its entry point renamed. GCC may warn about the unused renamed function's implicit return. The extension has its own entry point. Rechecking Combo compares all proof columns except machine timings. The witness test visits every compatible pair of new draws at all 73 changed openings and disables Wide's tie preference. It checks the predicted count per opening and requires a common second action for every identical first reveal. The sum of 995 covered pairs over 1,316 combinations is a check of the implementation. Openings have different numbers of possible pairs.

## Repeat the development analyses

~~~bash
python3 "$R/develop.py" "$W/solver" "$P" "$D"
python3 "$R/analyze.py" "$D" --pilot
python3 "$R/reference.py" "$D"
python3 "$R/extend.py" "$D" "$W/extend"
for f in summary.json reference.json longer.csv longer.json; do
  cmp "$R/development/$f" "$D/$f"
done
python3 "$R/trial.py" "$H" "$W/solver" "$W/fixture"
~~~

The pilot uses 36 archived Wide starts. Only its first changed action is enforced before returning to Wide. The four conditional worlds per changed start share two piece sequences crossed with two hole sequences. They stay grouped by opening. The independent reference enumerates direct placements from a separate shape table and checks the adaptive and information-leak cases plus controls. The three fixtures require Wide to reproduce historical decisions exactly.

For a nonempty Hold, the six incoming pieces in Current and Next-5 are public. The next two, a and b, appear in preview after locks one and two. For each first move, represent feasible ordered pairs after second action u as a bit set Mᵤ with index 7a+b. The public solution sums, over a, the largest row count available from a single u. Taking a union over u before counting would let the second action depend on b. The later seven-dig diagnostic repeats this logic for a third draw, grouping by the first reveal before handling the next two. Seven by nine requires six by eight, so a zero upper bound for the shorter goal prunes that first move. Both solvers require direct drops in the six ordinary rows before clears, with the checked Wide first landing also available. The separate counterexample proof removes that restriction.

## Replay the registered starts from scratch

~~~bash
git fetch --no-tags origin research/first-principles-sub160 research/convert-v2-paired-eval-5000
A="$W/rerun"
mkdir -p "$A"
cp "$R/results/draw.json" "$A/"
python3 "$R/draw.py" "$H" "$W/solver" "$A" --raw "$W/raw" --reproduce
python3 "$R/check.py" archive "$A" "$W/raw"
bash "$R/extended.sh" "$A"
python3 "$R/analyze.py" "$A" --raw "$W/raw" --combo "$C"
python3 "$R/witness.py" "$A" "$W/solver"
python3 "$R/exits.py" "$A"
for f in interventions.csv horizon.csv witness.csv exits.csv extended.json; do
  cmp "$R/results/$f" "$A/$f"
done
PYTHONPATH="$R:$PYTHONPATH" python3 - "$R/results" "$W/raw" <<'PY'
import check, sys
from pathlib import Path
check.pack.audit(Path(sys.argv[1]), compare=Path(sys.argv[2]))
PY
~~~

The final comparison checks every recorded observation and decision with wall time removed. CPU timings, the timing sensitivity model, ZIP metadata and executable hashes can vary by build. The simulation seed enters the Rust host. The policy receives public observations and Wide decisions. Only the offline checks read completed trajectories. Keep these starts out of future blind claims.
