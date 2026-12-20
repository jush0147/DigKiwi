# Reproducing Scout

[繁體中文報告](README.md) · [Development design](DESIGN.md) · [Trial protocol](PLAN.md) · [Draw](results/draw.json) · [Results](results/summary.json)

Scout separates proposing a legal input sequence from estimating its incremental value over V2 Wide. The portable player receives one public spawn per request. Hold is independent of Current and five previews. It never receives a seed, host RNG state, hidden board, or future trace. Historical counterfactuals use separate offline processes. All local files below are relative to the repository root.

## Check the published results

Use Bash with assertions enabled. Tested with Rust 1.100.1, Node 24.22.3, Python 3.12.14, NumPy 2.3.5 and SciPy 1.17.0. Work on copies of both archives. Optionally regenerate the chart with Matplotlib 3.10.8 and `python3 research/scout/plot.py "$D"` after the comparisons.

```bash
set -euo pipefail
R=research/scout
W=$(mktemp -d)
D="$W/results"
E="$W/development"
cp -r "$R/results" "$D"
cp -r "$R/development" "$E"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python3 "$R/check.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/analyze.py" "$D"
python3 "$R/retention.py" "$D"
python3 "$R/attribution.py" "$D" --study "$E"
python3 "$R/fit.py" "$E"
python3 "$R/repeatability.py" "$E"
diff -rq "$D" "$R/results"
diff -rq "$E" "$R/development"
```

The historical physics verifier has a 161-lock cutoff. The extended check adapts a temporary copy for terminal playback through 240. Both the original keys and the Glide rewrites are checked. The actual target here is 159. [Scoring](../sub160/score.py) recomputes the first provable stop from the visible pieces and public bag, ignoring the old upper_161 field. The [session clock](../relay/evaluate.py) consumes this updated stop. CPU time is per child process. Simulated session time uses measured wall times under concurrent load.

## Build the frozen player

```bash
export CARGO_TARGET_DIR="$W/build" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --release --locked -p blockfish --features scout-study,block-stacker \
  --bin digkiwi-play --bin digkiwi-decide
cargo test --release --locked -p blockfish --features scout-study,block-stacker --lib
SCOUT_DECIDE="$B/digkiwi-decide" python3 "$R/test_scout.py" -v
"$B/digkiwi-decide" --strategy scout < docs/opening.jsonl
python3 "$R/preflight.py" "$B" "$W/preflight.json"
python3 "$R/speed.py" "$B" "$W/timing.json"
python3 "$R/latency.py" "$D" "$B/digkiwi-decide"
```

Only scout-study is necessary for the decision RPC. Leave ledge-study disabled. The regular player does not link the conditional resampling host. Preflight verifies V2 Wide and Convert against older traces and checks the historical Flux uniform fixture under V2. The timing script verifies original path hashes, warms each persistent process once per fixture and rotates policy order across the same 521 archived Windows observations. Every measured parallel decision above 250 ms before the proof stop is retested serially by latency.py. Do not use the selected slow subset to estimate a latency distribution.

## Replay the 60 assigned triples

```bash
N="$W/replay"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/check.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/analyze.py" "$N"
python3 "$R/retention.py" "$N" --binary "$B/digkiwi-decide"
for f in routes.csv streams.csv interventions.csv interventions.json; do
  diff "$D/$f" "$N/$f"
done
python3 "$R/compare.py" "$D" "$N"
```

The reproduction flag permits a different build hash without changing the assignment. Reuse the same raw directory to resume interrupted collection with identical binaries. The no-raw path creates a new trial and must not be used for reproduction. Only timings and their dependent outputs are expected to vary across identical builds. The comparison ignores wall time and checks each decision, observation and terminal record.

## Regenerate the action labels

```bash
cargo build --release --locked -p blockfish --features scout-audit,block-stacker --example scout_probe
P="$B/examples/scout_probe"
python3 "$R/collect.py" "$E" "$P" --binary "$B/digkiwi-decide"
python3 "$R/fit.py" "$E"
python3 "$R/attribution.py" "$D" --study "$E" --probe "$P"
diff "$R/development/weights.txt" "$E/weights.txt"
diff "$R/development/fit.json" "$E/fit.json"
diff "$R/results/attribution.json" "$D/attribution.json"
cargo build --release --locked -p blockfish --features reach-study,split-study --example reach_resample
python3 "$R/resample.py" "$E" --binary "$B/examples/reach_resample"
python3 "$R/repeatability.py" "$E"
diff "$E/repeatability.csv" "$R/development/repeatability.csv"
```

The model is already checked in. The generator uses all offers regardless of the scorer's chosen action. The initial label collection used a neutral scorer. Re-extraction with the final scorer reproduced the same proposals, features and fit. The optional no-binary mode of collect.py verifies public roots and replays the archived branch decisions through the offline JavaScript engine. The development input is the [479 archived contrasts](../convert/development/pairs.csv) plus old V2 Wide control paths, with the [Sprint3 openings](../sprint3/results/draw.json) held out of fitting.

In [branches.jsonl.gz](development/branches.jsonl.gz), the first offer is Wide. Subsequent entries store a source mask, executable inputs and nine pair differences. Mask bits 1, 2 and 4 identify V2 Flux, the short beam and Wide's second choice. A source that agrees with the incumbent can set a bit on the first offer. At most two distinct alternatives survive. The first seven features are the unchanged [Convert signals](../convert/METHOD.md). The last two are relative Wide credit and relative credit in favorable simulated worlds. The integer ranking function is in [scout.rs](../../blockfish-engine/src/ai/flux/kite/scout.rs).

The [extra diagnostic](RESAMPLE.md) uses a separately compiled host with the saved [key](development/resample.key). It reconstructs each public prefix before replacing the hidden draws and hole stream. The two replacements are shared across all candidates at a position. Only the first move differs, followed by 19 V2 Wide decisions. A historical winner chosen with hindsight is an oracle on the original suffix. It has no foreknowledge of either replacement. The primary trial and this retrospective diagnostic have disjoint openings.
