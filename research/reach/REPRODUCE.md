# Reproduce Reach and the Wide rotation study

[繁體中文報告](README.md) · [Reach protocol](PLAN.md) · [Wide protocol](wide/PLAN.md) · [Windows deployment evidence](https://github.com/jush0147/DigKiwi/blob/247574af1a1878144bbe4fb1129a1651e3555332/deploy/CHALLENGE.md)

Two offline CPU comparisons used separate OS draws. Every assignment used the default reject first bag, Current, Hold and Next-5, no in-game Bound and a 175-lock host cap. The public planner never receives a seed, an environment handle or a replay. Four workers play independent games. Real actions require legal key paths. Apply the stop and timing rules to the archived observations. Keep the unconditional starts even if the session would have stopped early.

| Study | Freeze | Manifest before play | Outcome |
|---|---|---|---|
| Reach vs Pivot | [f66997ef](https://github.com/jush0147/DigKiwi/commit/f66997efbdb910b1affc6bc7de91444cab526733) | [5d809f0f](results/draw.json) | [0/144 per arm by 161, 0/72 sessions](results/summary.json) |
| Wide with kick priority vs original Wide | [5294f6eb](https://github.com/jush0147/DigKiwi/commit/5294f6eb2d4e2f035305b7c0ccbcf6381c0955e8) | [68791873](wide/draw.json) | [0/48 per arm by 161, 0/24 sessions](wide/summary.json) |

Reach improved matched-progress prediction for nine digs over 14 locks. At lock 120 the AUC was .859 vs .612 for Exchange and .827 for the raw beam feature. Of 20 first-action changes on identical boards, three gained digs, five lost digs and twelve tied after 20 locks with Kite following. We traced the largest loss to an earlier valid S kick extending above a six-row search representation. A separate patch prevents an invalid later kick from receiving credit. On 48 new paired Wide openings it changed five games. The mean change in digs by 161 was +0.208 with a paired 95% bootstrap interval of [−0.188, +0.771]. Neither experiment establishes an improved chance of finishing within 161.

## Setup

Run Bash from the root of this branch. Keep Python assertions enabled. Tested with Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0. Use a checkout of the independent replay engine at the pinned revision. All generated outputs below go to a temporary directory.

```bash
set -eu
R=research/reach
W=$(mktemp -d)
D="$W/reach"
A="$W/wide"
cp -r "$R/results" "$D"
cp -r "$R/wide" "$A"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
export CARGO_TARGET_DIR="$W/control" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --locked --release -p blockfish --features reach-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
cargo build --locked --release -p blockfish --features reach-study,pivotal-audit,block-stacker --example reach_features --example reach_fork --example pivotal_probe
cargo build --locked --release -p blockfish --features reach-study,split-study --example reach_resample
cargo test --locked --release -p blockfish --features reach-study,block-stacker --lib --test pivotal
python3 "$R/test_study.py"
```

The last example alone needs conditional resampling. Keep it separate from play binaries. For the patched comparison, build in a disposable copy of the frozen source. The working tree and all existing strategies remain unchanged.

```bash
X="$W/isolated"
P="$W/priority/release"
mkdir -p "$X"
git archive f66997ef Cargo.toml Cargo.lock blockfish-engine blockfish-client block-stacker support models research/reach research/tail_value/mean.txt research/tail_value/tail.txt | tar -x -C "$X"
patch -d "$X" -p1 < "$R/priority.patch"
(
  cd "$X"
  export CARGO_TARGET_DIR="$W/priority"
  cargo build --locked --release -p blockfish --features reach-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
  cargo build --locked --release -p blockfish --features reach-study,pivotal-audit,block-stacker --example reach_features --example pivotal_probe
)
```

## Check the archives and recalculate

```bash
python3 research/paired_diagnostics/corpus.py --check "$D/draw.json"
python3 "$R/study.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/study.py" check "$D" --bins "$B"
python3 "$R/study.py" report "$D" --bins "$B/examples"
python3 "$R/effects.py" "$D"
python3 "$R/uncertainty.py" "$D"
python3 "$R/audit.py" "$D" "$B/examples/reach_features"
python3 "$R/resample.py" "$D"
python3 "$R/continuations.py" "$D"
python3 "$R/kicks.py" "$D"
python3 "$R/access.py" "$D" "$B/examples/reach_features"
python3 "$R/scan.py" "$D" "$B/examples/reach_features"
python3 "$R/priority.py" "$D" "$P/examples"
python3 "$R/cadence.py" "$D"
python3 "$R/wide_report.py" archive "$A"
sed 's@reach/study.py@reach/wide_report.py@' "$R/extended.sh" > "$W/check-wide.sh"
sh "$W/check-wide.sh" "$A"
python3 "$R/wide_report.py" report "$A"
python3 "$R/compatibility.py" "$A" "$B/digkiwi-play" "$P/digkiwi-play"
diff -rq "$D" "$R/results"
diff -rq "$A" "$R/wide"
```

* The archives contain input traces and Glide annotations keyed by draw index and arm. Both Wide executables report the same strategy name. File names identify the build and the [manifest](wide/draw.json) records both binary hashes. The Wide reader checks this mapping without rewriting any trace. The original verifier checks raw and Glide paths through 161. A separate JS check covers the suffix. An isolated extension checks complete finishes or flagged games. The RPC check also verifies Flux 159 with 729 keys, replay order independence and rejection of forbidden fields and wrong queue lengths.
* The reports resample whole openings. Conditional AUC excludes same-seed pairs, requires equal dig counts and awards half credit to ties. Missing classes give an undefined value. Analysis fixes after the first draw qualified the inherited trace reader, read annotations from the archive and used all 144 pairs for the bootstrap, without decile trimming. The engine, weights, precommitted assignments and outcomes were unchanged.
* In [matched.csv](results/matched.csv), a Gate value of 161 means no proof within the 20-lock window. Interpret the forecast column only for stage 7 in [decisions.csv](results/decisions.csv). Stage 8 records a geometry veto and inherits other diagnostic counters. [Synthetic summaries](results/synthetic.csv) leave the latter forecast blank.
* Resampling and the S-kick investigation are retrospective. The host reconstructs the exact prefix and asserts the same observation before and after replacing both unseen streams. SHAKE256 expands the public state into 32 paired draws with the residual seven-bag and last visible hole. Each first action gets the same draw, followed by 19 independent public decisions. The alternate continuations share eight draws per case and all 32 on the largest observed loss. These runs add no blind starts. The movement BFS tests instant soft drop and the engine's rotation and translation vocabulary. A one-step match gives no guarantee about deeper beams or real-time inputs.
* The [challenge benchmark](challenge-benchmark.json) is an exact copy of [the Windows file](https://github.com/jush0147/DigKiwi/blob/247574af1a1878144bbe4fb1129a1651e3555332/deploy/challenge-benchmark.json). The analysis checks its Git blob and all 159 reference observations. For the second study the primary timing model charges 10 s per start and 1000/3.68 ms per lock plus any excess of scaled compute over 100 ms. It includes Glide and a 15 ms proof allowance. The original first study used the earlier serial clock. Cadence is a sensitivity analysis for that study. The seconds column in both paired tables retains the legacy serial projection. Use the respective session summaries for the planned time metrics. Neither study measures real Windows performance of the new code.

## Rebuild diagnostics, training data and full games

The following commands replace derived files only in the copies. Compare decisions without the us column. Elapsed times, timing-based costs, archive hashes and compressed bytes can vary across hosts. The historical sample consists of correlated prior games and the [enriched development prefixes](development/effects.json). Keep these out of both blind tests.

```bash
python3 "$R/probe.py" "$B/examples" "$D"
python3 "$R/effects.py" "$D" --binary "$B/examples/reach_fork"
python3 "$R/resample.py" "$D" --binary "$B/examples/reach_resample"
python3 "$R/continuations.py" "$D" --binary "$B/examples/reach_resample"
diff <(cut -d, -f1-7,9- "$R/results/decisions.csv") <(cut -d, -f1-7,9- "$D/decisions.csv")
mkdir -p "$W/dev" "$W/fit"
python3 "$R/probe.py" "$B/examples" "$W/dev" --dev
python3 "$R/effects.py" "$W/dev" --dev --binary "$B/examples/reach_fork"
python3 "$R/audit.py" "$W/dev" "$B/examples/reach_features"
python3 "$R/uncertainty.py" "$W/dev"
python3 "$R/access.py" "$W/dev" "$B/examples/reach_features"
python3 "$R/fit.py" "$B/examples/reach_features" "$W/fit" "$W/fit"
for f in training.json mean.txt moment.txt; do cmp "$R/$f" "$W/fit/$f"; done
python3 "$R/study.py" fixtures "$D" --bins "$B"
python3 "$R/wide_latency.py" "$A" "$B/digkiwi-decide" "$P/digkiwi-decide"
```

Replay the fixed manifests with the collector options below. The reproduce option allows a locally rebuilt binary hash. Never use this option to collect a fresh study. Compare ordered observations, inputs and terminal records with the archives, excluding timing fields. Rebuilding and playing these lists does not yield new blind data.

```bash
mkdir "$W/new-reach" "$W/new-wide"
cp "$D/draw.json" "$W/new-reach/"
cp "$A/draw.json" "$W/new-wide/"
python3 "$R/draw.py" "$B/digkiwi-play" "$D/draw.json" --collect "$W/raw" --reproduce
python3 "$R/study.py" archive "$W/new-reach" --raw "$W/raw"
python3 "$R/wide_draw.py" "$A" "$B/digkiwi-play" "$P/digkiwi-play" --raw "$W/raw-wide" --reproduce
python3 "$R/wide_report.py" archive "$W/new-wide" --raw "$W/raw-wide"
```
