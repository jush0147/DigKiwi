# Reproduce the breadth and continuation study

[Report in Traditional Chinese](README.md) · [Frozen protocol](PLAN.md) · [Engine freeze](https://github.com/jush0147/DigKiwi/commit/062607b91cf3a45089cd8fbcf5597cc7f4769608) · [Draw](results/draw.json)

Run at the repository root on `research/kiwi-tail-value`. The release launcher, Jstris, a browser and an account are unnecessary. The original run used Linux x86-64, Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0 and Matplotlib 3.10.8. Use this Python stack to reproduce training and rendering. Leave assertions enabled. Output goes into a disposable copy.

## From the archived games

```sh
R=research/tail_value
W=$(mktemp -d)
D="$W/data"
cp -r "$R/results" "$D"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3 MKL_NUM_THREADS=1
export MPLCONFIGDIR="$W/mpl" XDG_CACHE_HOME="$W/cache"
(cd "$R" && python3 -m unittest)
(cd research/cpu_slack && python3 -m unittest)
python3 "$R/analyze.py" "$D"
python3 "$R/tail_stats.py" "$D"
python3 "$R/checkpoints.py" "$D"
python3 "$R/power.py" "$D"
python3 "$R/exposure.py" "$D"
python3 "$R/plot.py" "$D"
diff -r "$R/results" "$D"
```

For a quick check, run just `tail_stats.py` on the copy. It needs NumPy and SciPy and reads [paired.csv](results/paired.csv). Use strings or unsigned 64-bit integers for seeds. The primary contrast in [tail.json](results/tail.json) is `paired.wide-kite-480`. In its `delta` object, `p90` means the change in the probability of at least 90 digs, `gap` is the change in upper-decile mean minus central mean, and `beyond_shift` is the difference from a linear interpolation after shifting the reference. Frequencies and changes are fractions. In the older [clock summary](results/summary.json) format, the arm-level `p90` is the 90th percentile in rows. An omitted relative interval means a zero reference count occurred in resampling. The 180 historical games have their own section. Never add them to this draw.

[games.zip](results/games.zip) stores original gzip streams. Each assignment has a JSONL trace through 175 or termination and a separate array of path annotations in the [previous format](../cpu_slack/REPRODUCE.md). The end record carries the host seed. Only the observation goes to the decision interface. The first 161 moves are projected in memory. If play continued, the pre-lock observation at zero-based index 161 supplies the progress, with no contribution from the next move. A time-budget calculation never credits a hit after a stop. The counterfactual second-path budget counts an unsafe second path as unavailable, including the early topout. The extra 600 s two-start clock removes time censoring but retains controller aborts.

```sh
unzip -p "$D/games.zip" 000-wide.jsonl.gz | gzip -dc | tail -1
```

## Rebuild and verify

```sh
export CARGO_TARGET_DIR="$W/target"
export RUSTFLAGS='-C target-cpu=native'
cargo build --release --locked -p blockfish --features tail-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
B="$CARGO_TARGET_DIR/release"
"$B/digkiwi-play" --strategy wide --seed 13926630797732891526 --limit 175
"$B/digkiwi-play" --strategy flux --seed 15818451016100473251 --uniform --limit 161
python3 "$R/verify.py" "$D" "$B"
for f in decision tail-study tail-train
do
  cargo test --release --locked -p blockfish --features "$f,block-stacker" --lib
done
```

The policies in this trial are `kite wide span flux tilt mean lift crest surge`. For a single decision, pipe one JSON observation per line to `digkiwi-decide --strategy wide`. The public contract is unchanged. The archived opening is replayed from scratch for all nine arms. Repeated and out-of-order requests must match. A seed, private fields or the wrong preview length must fail. The historical 159 uses uniform opening generation. The new draw uses the default SZ/ZS rejection and no Bound at collection time.

To verify physics, use a local copy of the independent reconstructor pinned below. The first two commands require GitHub access if the source is not already available.

```sh
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/pack.py" "$D"
sh "$R/extended.sh" "$D"
```

The unchanged bounded verifier checks every original and Glide path through 161, including Hold, the six queue entries, the bag, board, deadline, kicks, non-O supply and ignored inputs. The JavaScript release physics separately checks the last part from lock 161, logging moves a screen controller could not authenticate. For all finishes, early failures and flagged games, `extended.sh` uses an isolated copy of the pinned verifier to check both paths to the end. Two expressions change in that copy. The trace length cap becomes 175 and the Bound horizon saturates at zero after 161. This is a local replay using independent code. It carries no Jstris certification.

To replay **every** assignment with the recorded seeds and compare all fields except elapsed times, use the following. With four concurrent games this can take tens of minutes. To reproduce the time projection use the archived timings. To benchmark on a new host, keep its output separate. The original binary hash in the copied draw identifies the original executable only.

```sh
python3 "$R/draw.py" "$B/digkiwi-play" "$W/replay" --draw "$D/draw.json"
python3 "$R/pack.py" "$D" --compare "$W/replay"
python3 "$R/verify.py" "$D" "$B" --fixtures
```

The last command remeasures one outstanding RPC at a time on two fixed public observation streams. It replaces the copy of `fixtures.json`. The first run overlapped analysis. We repeated that command in a separate output folder after analysis finished and retained its output as `fixtures_solo.json`. A Windows cross-check can be run with each installed target using `env -u RUSTFLAGS cargo check --release --locked -p blockfish --features tail-study,block-stacker --target x86_64-pc-windows-msvc --bin digkiwi-play --bin digkiwi-decide` or the GNU equivalent. It checks compilation only.

## Inspect or regenerate the synthetic training set

```sh
cargo build --release --locked -p blockfish --features tail-train --example tail_leaves
T="$B/examples/tail_leaves"
unzip -q "$D/labels.zip" -d "$W/labels"
python3 "$R/diagnostic.py" "$W/labels" "$T" "$D"
python3 "$R/checkpoints.py" "$D" "$T"
diff "$D/diagnostic.json" "$R/results/diagnostic.json"
diff "$D/checkpoints.csv" "$R/results/checkpoints.csv"
```

The optional second argument to `checkpoints.py` recomputes forecasts from the saved public boards. No terminal score enters those estimates. The held-out diagnostic uses the integer predictions in the player. The pre-draw [training check](validation.json) used micro-unit scores before truncation and can differ slightly on ties.

For a complete rebuild, run the following. The copy of `fit.py` writes the fitted trees beside itself, leaving the frozen models untouched. Numerical libraries and compiler-dependent tie order can affect retraining. To check just the learner, substitute the unpacked labels for the regenerated ones.

```sh
python3 "$R/labels.py" "$T" "$W/regenerated"
cp "$R/fit.py" "$W/fit.py"
python3 "$W/fit.py" "$W/regenerated" "$T"
for f in mean.txt tail.txt validation.json
do
  diff "$W/$f" "$R/$f"
done
python3 "$R/pilot.py" "$B/digkiwi-play" "$W/pilot" mean lift crest span surge
python3 "$R/diagnostic.py" "$W/regenerated" "$T" "$D" "$W/pilot"
diff "$D/pilot.csv" "$R/results/pilot.csv"
```

The pilot and synthetic labels come from historical studies only. The label digest covers all 300 decompressed files in index order. The pilot compares the first 40 CPU study openings with old controls. Neither set contributes games to [the new paired draw](results/draw.json).
