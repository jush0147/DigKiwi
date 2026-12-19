# Reproduce Convert on the V2 baseline

[繁體中文研究報告](README.md) · [Protocol](PLAN.md) · [Policy source](../../blockfish-engine/src/ai/flux/kite/convert.rs) · [Trial data](results/paired.csv) · [Development pairs](development/pairs.csv)

Convert asks whether the first action proposed by Flux preserves a better chance of a fast dig than the one proposed by Wide. It scores both on the same public spawn and replans every turn. The horizon models use historical games with V2 features. The switch rule was chosen on a separate development corpus. Read the unconditional trial and conditional diagnostics separately.

Run Bash at the repository root on this branch with Python assertions enabled. Tested on Linux with Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0. The historical replay library must be importable. All generated results go to temporary directories.

## Check the archive without replaying the search

```bash
set -euo pipefail
R=research/convert
W=$(mktemp -d)
D="$W/results"
E="$W/development"
cp -r "$R/results" "$D"
cp -r "$R/development" "$E"
export RUSTFLAGS='-C target-cpu=native' OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/test_study.py"
python3 "$R/evaluate.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/evaluate.py" report "$D"
python3 research/ledge/routes.py "$D"
python3 "$R/contrast.py" follow "$D"
python3 "$R/distribution.py" "$D"
python3 "$R/contrast.py" development "$E"
diff -rq "$D" "$R/results"
diff -rq "$E" "$R/development"
```

This rechecks the archived key paths, including Glide, using the independent replay implementation. The first pass checks through lock 161. A temporary copy of the verifier with an extended terminal limit checks the rest. The archive retains original clocks. Session estimates use the [previous Windows trace](../reach/challenge-benchmark.json). These are offline results.

## Build and play

```bash
export CARGO_TARGET_DIR="$W/play"
B="$W/play/release"
cargo build --locked --release -p blockfish --features convert-study,block-stacker \
    --bin digkiwi-play --bin digkiwi-decide
"$B/digkiwi-decide" --strategy convert < docs/opening.jsonl
"$B/digkiwi-play" --strategy convert --seed 810000 --limit 240
cargo test --locked --release -p blockfish --features convert-study,block-stacker \
    --lib --test pivotal --test convert
export CARGO_TARGET_DIR="$W/tools"
T="$W/tools/release/examples"
cargo build --locked --release -p blockfish --features convert-study,block-stacker,pivotal-audit \
    --example convert_probe --example reach_features
cargo build --locked --release -p blockfish --features reach-study,split-study --example reach_resample
```

Keep these feature sets separate. The play binary contains no conditional resampling host. Enabling ledge-study changes the search kernel. Keep it off for V2. The default policy is still BC-4. The input interface requires Current, Hold, five previews, the board and public counters. The offline host owns both unrevealed streams.

## Replay the fixed prospective draw

```bash
N="$W/new"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/evaluate.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/evaluate.py" report "$N"
python3 research/ledge/routes.py "$N"
diff "$D/routes.csv" "$N/routes.csv"
python3 "$R/contrast.py" follow "$N" --host "$T/reach_resample"
python3 "$R/distribution.py" "$N"
diff "$D/effect.json" "$N/effect.json"
python3 "$R/timing.py" "$N" "$B/digkiwi-decide"
```

The original draw was committed at e17cc5a1 after the policy freeze at 26798729 and before play. Use the saved [draw](results/draw.json) for reproduction. Omitting the raw directory invokes the prospective draw path. Reproduction allows a changed executable hash on another machine. Seed checks remain enabled. Wall time, CPU time and projected session duration vary. The timed RPC test uses two passes in opposite order over 159 identical observations. Run it with no other heavy CPU jobs.

## Train, collect paired labels and check the forecasts

```bash
F="$W/refit"
mkdir "$F"
python3 "$R/train.py" "$T/reach_features" "$W/arrays" "$F"
for f in mean.txt curve.txt training.json
do
    diff "$E/$f" "$F/$f"
done
python3 "$R/collect.py" "$F" --rpc "$B/digkiwi-decide" --host "$T/reach_resample"
python3 "$R/signals.py" "$F" "$T/convert_probe"
python3 "$R/check_chance.py" "$F" "$B/digkiwi-decide" "$T/reach_features"
python3 "$R/contrast.py" development "$F"
for f in jobs.jsonl.gz signals.jsonl.gz wide.jsonl.gz flux.jsonl.gz
do
    diff <(gzip -dc "$F/$f") <(gzip -dc "$E/$f")
done
diff "$E/pairs.csv" "$F/pairs.csv"
diff "$E/contrast.json" "$F/contrast.json"
```

The deployed estimates use the committed integer trees. Training on different library versions can change fitted thresholds. Start with an empty output directory for new paired work because the offline labeller resumes existing shards. The independent Python check reconstructs the two afterstates, bag, hypothetical refills and first-step predictions. It shares the V2 feature encoder. It does not independently simulate the six-step approximation.

Each development job stores a public snapshot and two real input paths. The prefix, seed and one synthetic stream pair are host-only provenance. The synthetic streams replace the hidden suffix before the first action. Continuations use the same sampled streams under both first actions. The order within each pair is Wide first, Flux first. The filename identifies the controller used for the next 19 moves. In the blind follow-up the order is Wide first, Convert first with Wide following both. Only the first pre-Gate divergence per opening is selected. Three synthetic continuations share that state. Uncertainty summaries resample whole openings.
