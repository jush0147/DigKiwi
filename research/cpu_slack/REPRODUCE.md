# Reproducing the offline CPU study

[Report in Traditional Chinese](README.md) · [Pre-draw plan](PLAN.md) · [Draw](results/draw.json) · [Windows data](../../deploy/evidence/)

Run at the repository root on the research branch. All commands are offline with respect to Jstris. The optional independent physics check needs the public reconstructor source. Keep Python assertions enabled. The study used Rust 1.100.1, Python 3.12 and Node 24.22.3 on Linux x86-64. The workers run independent simulations. A player makes one CPU decision at a time. No changes to the Windows launcher or account controls are needed.

## Recalculate from saved decisions

```sh
R=research/cpu_slack
W=$(mktemp -d)
cp -r "$R/results" "$W/saved"
python3 "$R/report.py" "$W/saved"
python3 "$R/opportunity.py" "$W/saved"
python3 "$R/budget.py" "$W/saved"
diff -r "$R/results" "$W/saved"
(cd "$R" && python3 -m unittest)
node deploy/audit.mjs
```

The archive contains 180 × 6 original JSONL traces and the corresponding path annotations. For example, `000-kite.jsonl.gz` has each public observation, action, elapsed microseconds, and simulator-only audit fields. Its last line is the outcome. In `path-000-kite.jsonl.gz` each entry is an array containing original contact tail length, sensitivity to a one-row fall, revised length, revised sensitivity, replacement inputs or null and Linux processing microseconds. A static planning error is recorded as an error object. The path pass sees only a single public observation and its proposed action. An index in a session is the zero-based index in the original draw.

```sh
unzip -p "$R/results/games.zip" 000-kite.jsonl.gz | gzip -dc | tail -1
```

## Replay the engines and verify physics

```sh
export CARGO_TARGET_DIR="$W/target"
export RUSTFLAGS='-C target-cpu=native'
cargo build --release --locked -p blockfish --features slack-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
cargo test --release --locked -p blockfish --features slack-study,block-stacker --lib
P="$CARGO_TARGET_DIR/release/digkiwi-play"
"$P" --seed 15818451016100473251 --strategy flux --uniform --limit 161
"$P" --seed 10712827379083146792 --strategy shield --limit 161 --trace > "$W/first.jsonl"

git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/archive.py" "$W/saved"
python3 "$R/contracts.py" "$W/saved" "$CARGO_TARGET_DIR/release"
python3 "$R/safety.py" "$W/saved" "$P"
```

The first example uses the historical **uniform** opening. The blind experiment uses the default Jstris-style rejection of SZ/ZS, never the uniform switch. The engine names are `flux`, `kite`, `wide`, `sail`, `dart`, `shield`. The production option `--bound 161` remains the original Bound. The research controllers operate on traces, with future rows withheld at each decision. To replay every assignment instead of drawing new seeds, run the following.

```sh
python3 "$R/collect.py" "$P" "$W/rerun" --draw "$R/results/draw.json"
python3 "$R/archive.py" "$W/saved" --compare "$W/rerun"
```

The short contracts test reruns the first pair of diverging Kite and Shield trajectories and the four other policies on that seed. It checks repeated and reordered public observations and rejects injected private fields. The full comparison ignores elapsed times only. The original compiler and sort behavior matter for tied beam entries. To remeasure the routes as well, copy the draw into an empty output directory and run `archive.py OUTPUT --raw "$W/rerun"`, then run the reporting scripts there. New clocks will differ. The binary digest in a copied draw identifies the original collection only.

## Development and timing

The checked-in timings are inputs to the reported analysis. Write new measurements in a disposable copy of the repository. The calibration expects a matching version of the deployment fixtures and does not run a browser.

```sh
python3 "$R/development.py" "$W/pilot" "$P"
python3 "$R/calibrate.py" "$CARGO_TARGET_DIR/release/digkiwi-decide"
python3 "$R/overhead.py" "$W/saved" "$CARGO_TARGET_DIR/release/digkiwi-decide"
```

[calibration/fit.json](calibration/fit.json) gives the nearest-rank median, P95, P99 and maximum in milliseconds. [results/summary.json](results/summary.json) contains the full sensitivity table. The `slots` fields count all admitted starts with at least the stated time after setup, including the first. [results/opportunity.json](results/opportunity.json) reports the fraction of pairs where the **second** start has the stated time. The latter file adds exploratory moving-window sensitivity. Neither measure estimates the chance of clearing 100 lines.


[results/budget.json](results/budget.json) is a separate, exploratory calculation. It uses the cost of the actual paired second path through lock 161, without a second stop. This asks how much time is needed for one stopped attempt plus all 161 decisions on a new draw, including both setup costs. Each such second attempt failed the target. [results/overhead.json](results/overhead.json) contains additional timings, including the archived Glide costs and the measured cost of applying Gate to the Kite traces on Linux. Neither supplementary script changes the frozen clock.
