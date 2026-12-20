# Reproducing Strata and Orbit

[繁體中文報告](README.md) · [Frozen protocol](PLAN.md) · [Manifest](results/draw.json) · [Outcomes](results/summary.json) · [Clock](results/clock.json) · [Allocation study](development/transfer.json)

This offline CPU study uses no Jstris account. The policy sees only one public observation per spawn. Current and five previews form a contiguous sequence. Hold is a separate slot. The evaluation host handles the seed and both private streams.

## Audit the archive

Run from the repository root with Bash, Rust 1.100.1, Node 24.22.3 and Python 3.12.14 with assertions enabled. Python packages used here were NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0 for training and Matplotlib 3.10.8 for plotting. Work on copies.

```bash
set -euo pipefail
R=research/strata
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
python3 "$R/clock.py" "$D"
diff -rq "$D" "$R/results"
for a in scout prism; do
  python3 "$R/panel.py" "$E" "$a"
  python3 "$R/study.py" "$E" "$a"
done
python3 "$R/bag.py" "$E"
python3 "$R/prefixes.py" "$E"
python3 "$R/transfer.py" "$E"
python3 "$R/cross.py" "$E"
python3 "$R/resample.py" "$E"
diff -rq "$E" "$R/development"
```

The original verifier checks up to lock 161. The extension adapts a temporary copy to replay both input sequences through the full finish. The [159 stop](../sub160/score.py) comes from the public supply proof. The [session clock](../relay/evaluate.py) consumes that stop. Each group keeps the original opening order and a fixed start cap. Clock sensitivities and the gravity stress test use the archived wall times. They cannot establish safe live deadlines on Windows.

## Build and test the research policies

```bash
export CARGO_TARGET_DIR="$W/build" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --locked --release -p blockfish --features strata-study,block-stacker \
  --bin digkiwi-play --bin digkiwi-decide
cargo test --locked --release -p blockfish --features strata-study,block-stacker --lib
"$B/digkiwi-decide" --strategy orbit < docs/opening.jsonl
STRATA_DECIDE="$B/digkiwi-decide" python3 "$R/test_strata.py" -v
python3 "$R/preflight.py" "$B" "$W/preflight.json"
python3 "$R/speed.py" "$B" "$W/timing.json"
python3 "$R/latency.py" "$D" "$B/digkiwi-decide"
```

Choose wide, orbit, strata or strataxl. The portable RPC only needs strata-study. Keep ledge-study disabled. With the two Windows Rust targets installed, run `RUSTFLAGS='' cargo check --locked -p blockfish --features strata-study --bin digkiwi-decide --target TARGET` for x86_64-pc-windows-gnu and x86_64-pc-windows-msvc. This checks types without running Windows.

Preflight compares earlier Wide and Convert games and checks Flux's historical 159-piece uniform fixture. The test suite also checks the registered draw, first Orbit divergence, scoring, allocation votes and public RPC. The timing script replays 521 common spawns from three old Windows Wide games. Latency retests deliberately select only slow calls before Bound. Both scripts produce fresh machine-dependent measurements.

## Replay the registered draw

```bash
N="$W/replay"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/check.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/analyze.py" "$N"
python3 "$R/compare.py" "$R/results" "$N"
diff "$R/results/routes.csv" "$N/routes.csv"
diff "$R/results/streams.csv" "$N/streams.csv"
```

The reproduce flag permits a different executable hash. Resume with the same binary and raw folder. Omitting the raw argument registers a new experiment. The comparison checks all observations, decisions and terminal records, ignoring wall time. Wall time and CPU costs can change the clock results.

## Refit and regenerate the historical diagnostics

```bash
cargo build --locked --release -p blockfish --features strata-study --example strata_features
python3 "$R/train.py" "$E" "$W/spawns.npy" --binary "$B/examples/strata_features"
diff "$R/development/fit.json" "$E/fit.json"
P="$B/examples/strata_probe"
cargo build --locked --release -p blockfish --features strata-grid --example strata_probe
for a in scout prism; do
  python3 "$R/panel.py" "$E" "$a" --probe "$P" --binary "$B/digkiwi-decide" --cache "$W/grid"
  python3 "$R/study.py" "$E" "$a"
done
cargo build --locked --release -p blockfish --features strata-bag-audit --example strata_probe
python3 "$R/bag.py" "$E" --probe "$P"
python3 "$R/prefixes.py" "$E"
python3 "$R/transfer.py" "$E"
for f in transfer.json bag.json prefixes.csv; do diff "$R/development/$f" "$E/$f"; done
```

The probes share a filename. Build them in order. The grid stores four legal roots and five matrices for depths 2, 4, 8, 16 and 20. Each cell holds three values in thousandths, nodes and nanoseconds. Only the first nine log entries are needed. The [offline host](../scout/fork.mjs) forces each alternative once and gets 19 further decisions from Wide. The historical data include skipped openings. Rebuilding changes cell timing and any summaries that use it.

The second probe stores the same roots followed by two paired bag schedules, the nomination votes, any confirmation votes and any deep votes. Its eight counters are nominal units spent, nominee index, nomination gain, confirmation gain, deep gain, largest positive deep gain, margin and final index. Index zero always denotes Wide. The transfer script evaluates the selected action on separate draws without reselecting. All historical choices, including diagnostics added after the freeze, are development evidence only.

## Rebuild the post hoc factorial

```bash
sh "$R/cross-build.sh" "$W/cross"
python3 "$R/cross.py" "$E" --probe "$W/cross"
python3 "$R/resample.py" "$E"
for f in cross.json cross.csv resample.json resample.csv; do diff "$R/development/$f" "$E/$f"; done
python3 "$R/plot.py" "$E"
```

The script instruments the diagnostic probe in a temporary source copy. It writes a separate executable using the same Cargo build directory. Rebuild the standard bag probe before using it again. Each matrix combines every residual order with 24 sampled remainders. Each row keeps all later bags and holes fixed. The 2- and 8-lock matrices must reproduce the original and balanced sample scores at matching cells. The 20-lock matrix measures actual narrow rollouts. The schedule simulation draws from these finite matrices with replacement, then checks selected actions on the original independent 64-world reference and Wide continuation. None of these samples increase the prospective sample size.
