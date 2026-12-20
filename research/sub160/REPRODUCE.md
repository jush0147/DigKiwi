# Reproducing Carry and V2 Wide

[繁體中文報告](README.md) · [Frozen protocol](PLAN.md) · [New assignment](results/draw.json) · [Training](fit.py) · [Leaf scores](../../blockfish-engine/src/ai/flux/kite/tail.rs)

The task is a 100-line finish by lock 159. Decisions use a CPU, the visible matrix, Current, a separate Hold, five previews and public counters. The simulator owns both random streams. No live Jstris access is involved. This branch uses `wide` for the same V2 geometry that the Windows branch calls `wide_v2`. The default engine remains BC-4.

## Environment and audit of saved games

Use Bash from the root of this branch. Tested with Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0. Run Python with assertions enabled. Audit on a copy of the evidence.

```bash
set -euo pipefail
R=research/sub160
W=$(mktemp -d)
D="$W/results"
cp -r "$R/results" "$D"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
export RUSTFLAGS='-C target-cpu=native' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python3 "$R/check.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/score.py" "$D"
python3 "$R/fork.py" "$D"
diff -rq "$D" "$R/results"
```

The historical independent verifier retains its original 161-lock boundary. A temporary copy extends the terminal check to 240, verifying both original and Glide inputs. These are physics checks. The study reads the actual progress at **159** and recomputes Bound from the public bag. Neither the host's upper_161 field nor the legacy Gate determines a study outcome.

## Build and run

```bash
export CARGO_TARGET_DIR="$W/build"
B="$CARGO_TARGET_DIR/release"
cargo build --locked --release -p blockfish --features carry-study,block-stacker \
    --bin digkiwi-decide --bin digkiwi-play
cargo test --locked --release -p blockfish --features carry-study,block-stacker \
    --lib --test carry
CARRY_DECIDE="$B/digkiwi-decide" python3 "$R/test_study.py"
"$B/digkiwi-decide" --strategy carry < docs/opening.jsonl
"$B/digkiwi-play" --strategy carry --seed 14235046517448194451 --limit 240
```

The last line is a development case, the independently audited Wide 164 opening. Keep ledge-study off. The portable decision executable needs only carry-study. No sampling or model training tool is required at runtime.

## Replay the assigned 60 pairs

```bash
N="$W/rerun"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/check.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/score.py" "$N"
python3 "$R/fork.py" "$N" --binary "$B/digkiwi-decide"
diff "$D/forks.csv" "$N/forks.csv"
diff "$D/roots.csv" "$N/roots.csv"
diff "$D/roots.json" "$N/roots.json"
```

[Freeze 5a742bf4](https://github.com/jush0147/DigKiwi/commit/5a742bf45fca7168b9f26846cb12ed4f72eff5e4) precedes the [OS draw 9e081d76](https://github.com/jush0147/DigKiwi/commit/9e081d76597c75569381e7c4cc587dcc7a0995c4). The draw path without a raw directory is for a new prospective study only. Reproduction permits another executable hash and keeps the same assignments. CPU and wall time, projected sessions and byte hashes that include timestamps can change.

The additional fork test is exploratory. Its JavaScript simulator reconstructs draw and garbage order from the complete control replay. Only the current public observation is sent to a separate Wide process. The control, a single Carry choice followed by Wide and repeated Carry are compared from the same first divergence. A stored replay can be checked without invoking a player. Positions must have 42 locks of follow-up through 159. Exclusions apply only to this diagnostic.

## Regenerate the model and diagnostics

Only the selected panel stress test and witness need the separate Git object. Fetch the pinned [historical panel study](https://github.com/jush0147/DigKiwi/commit/1e1ec6bae82e35f8843e64e802febe4a801a1ef6) before running those steps. The training split uses three local unfiltered archives. No panel records enter model fitting.

```bash
git fetch origin research/wide-v2-fixed-panels
export CARGO_TARGET_DIR="$W/encoder"
cargo build --locked --release -p blockfish --features tail-train --example tail_leaves
T="$CARGO_TARGET_DIR/release/examples/tail_leaves"
E="$W/development"
python3 "$R/fit.py" "$T" "$E" --diagnose
python3 "$R/uncertainty.py" "$T" "$E"
python3 "$R/panel.py" "$B" "$E"
for f in fit.json stress.json carry.txt panel.json uncertainty.json
do
    diff "$R/development/$f" "$E/$f"
done
python3 "$R/calibrate.py" "$B" "$E/timing.json"
```

The training target measures the weakest of three standardized progress margins in a V2 continuation. It does not predict a game's winning probability. We keep selected cases out of the draw and the fit. The development AUC intervals resample entire games.

Timing uses the 521 published Windows spawns from ff9b9571, with one outstanding decision per process and alternating arm order. Run this step without concurrent benchmarks. The inherited timing writer labels the per-spawn projection `projected_relay`. In this study that field refers to Carry, as confirmed by the two raw timing arrays `wide` and `carry`. The pooled projection applies one overall scale factor. These are Linux measurements and extrapolations. They do not include real screen or input latency.

With the appropriate Rust standard libraries installed, check the Windows targets separately.

```bash
for target in x86_64-pc-windows-gnu x86_64-pc-windows-msvc
do
  cargo check --release --locked -p blockfish --target "$target" \
    --features carry-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
done
```
