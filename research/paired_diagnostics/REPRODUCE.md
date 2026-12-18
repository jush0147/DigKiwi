# Reproduce the paired diagnostics

[繁體中文結果](README.md) · [Original independent study](../paired_eval/REPORT.md) · [Source commit](https://github.com/jush0147/DigKiwi/commit/36c561fcd6dcf2dbe5f4b61e632feebed5c14917)

All runs are offline. Use the root of the diagnostics branch. The source archive, simulator, release binaries' source, weights and all earlier runners are unchanged. This directory contains retrospective development experiments. No additional blind draw was made.

## Recalculate from archived records

Tested with Linux, Python 3.12, NumPy 2.3.5, SciPy 1.17.0, scikit-learn 1.8.0 and Matplotlib 3.10.8. Keep assertions enabled. The first command that reads the corpus requires only the Python standard library.

```sh
R=research/paired_diagnostics
W=$(mktemp -d)
D="$W/copy"
cp -r "$R/results" "$D"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MPLCONFIGDIR="$W/mpl"
python3 "$R/corpus.py"
(cd "$R" && python3 -m unittest -v)
python3 "$R/diagnose.py" "$D/corpus.json"
python3 "$R/choose.py" "$D"
python3 "$R/budget.py" "$D/sessions.csv"
python3 "$R/forks.py" "$D"
python3 "$R/checkpoint.py" "$D"
python3 "$R/plot.py" "$D/progress.svg"
diff -rq "$R/results" "$D"
```

* The 20 shards must match every field of the original [CSV](../paired_eval/results/games_20000.csv.gz) in [draw](../paired_eval/draw.json) order. IDs are unsigned 64-bit integers or decimal strings. Keep them out of floating point. Progress histograms store counts of all starts, 90 digs by lock 161, finishes by 175 and finishes by 170, in that order. An early topout retains terminal progress and fails every finish event.
* [Opening features](results/openings.jsonl.gz) are in draw order, one line per opening. The first 1,000 indices form fold one and so on. All four outcomes are held out together. The board model sees the six visible pieces and distances, edge proximity and repeated columns in the nine visible holes. The proposals model adds visible first choices, agreement and Pivot's allocation counters. This second input has extra search cost. Neither includes elapsed time, ID, draw order or later moves. Predictions from each model are four scores. Select the maximum, breaking ties in Flux, Kite, Wide, Pivot order. Relative skill centers each vector on its own mean. Common skill compares the means. Both use one minus squared error divided by the corresponding training-fold constant predictor's squared error on held-out rows.
* [Budget scenarios](results/sessions.csv) use consecutive pairs in the random draw. A session can exchange once at lock 100. No restart follows an early terminal failure. The second attempt must reach the specified event in its remaining time. The fixed per-lock costs cover observation, search, waiting and inputs together. They cannot recover hardware latency from an aggregate game record. The ordered-pair column `rate` includes every distinct first/second ordering with equal weight. The 2,500 disjoint sessions are the unit for `stay` and `swap_rule`.
* [Fork traces](results/replays.jsonl.gz) are in source draw order filtered by 59 or more digs after 100 locks. Each line holds one prefix and every continuation, including the original control. Reassemble a path by concatenating their move lists. Noncontrols end by 175. Controls run to termination to verify Neon's FNV-1a hash of the first 31 keys per lock and the original total inputs, holds, progress and terminal state. Time fields vary between runs. The separate time column in `forks.csv` applies the older 4 PPS Clock to the observed Linux wall times through lock 161, including setup and the 15 ms proof allowance, with raw keys and no contact abort. It is a projection for selected paths only.
* The [checkpoint comparison](results/checkpoint.json) uses the frozen Exchange score on the four common continuations, evaluated from public observations at locks 100 and 120. A pair contributes only if it comes from different seeds and opposite outcome classes. Ties receive half credit. Conditional AUC restricts comparisons to identical progress. Repeated prefixes and outcomes remain dependent. In [fork summaries](results/forks.json) pooled change intervals resample whole seed clusters 10,000 times, retaining every eligible prefix for a sampled seed. Gate and Bound are evaluated after play. A missing Gate proof does not certify that a win is possible.

## Rebuild and verify

The Rust study used 1.100.1 and four parallel games. Use the standard release binaries with research features and one extra standalone example. For the independent physics check, set `PYTHONPATH` to a checkout of [jstris-replay-reconstructor](https://github.com/jush0147/jstris-replay-reconstructor/tree/35eb0f574f327bdd939210157088e146eb7af25b). The script checks the simulator file hash and uses an isolated copy of the earlier verifier with a longer game limit and zero remaining budget beyond lock 161.

```sh
export CARGO_TARGET_DIR="$W/target" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --release --locked -p blockfish --features pivotal-study,block-stacker --bin digkiwi-play --bin digkiwi-decide --example paired_continue
cargo build --release --locked -p blockfish --features pivotal-audit,block-stacker --example pivotal_probe
cargo test --release --locked -p blockfish --features pivotal-study,block-stacker --lib --test pivotal
python3 "$R/witness.py" "$B" "$D"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
sh "$R/physics.sh" "$B/examples/paired_continue" "$D"
diff -rq "$R/results" "$D"
```

To repeat one known development example or all searches, use the following commands. The host alone gets a seed. Every player sees a fresh public Observation on each decision. The audit mode replays saved inputs without running a player.

```sh
"$B/examples/paired_continue" 3891492812704061089 flux > "$W/example.json"
python3 "$R/collect.py" "$B/examples/paired_continue" "$W/rerun"
python3 "$R/openings.py" "$B" "$W/rerun/openings.jsonl.gz"
python3 "$R/forks.py" "$W/rerun"
python3 "$R/witness.py" "$B" "$W/rerun"
sh "$R/physics.sh" "$B/examples/paired_continue" "$W/rerun"
diff "$D/witness.json" "$W/rerun/witness.json"
diff "$D/physics.json" "$W/rerun/physics.json"
diff <(gzip -dc "$D/openings.jsonl.gz") <(gzip -dc "$W/rerun/openings.jsonl.gz")
diff <(cut -d, -f1-12 "$D/forks.csv") <(cut -d, -f1-12 "$W/rerun/forks.csv")
```

The final two comparisons use Bash. Use a new directory for a new build. The collector resumes validated traces already in its destination.

## Future blind evaluations

Freeze the policy, stopping rule, budget and assignments before drawing fresh OS random seeds. Save the new manifest before any games. Run `python3 research/paired_diagnostics/corpus.py --check PATH_TO_NEW_DRAW_JSON` on its `seeds` array or import `check_fresh` in the new collector. A duplicate, malformed ID or overlap fails the check. The guard covers the 5,000 Neon openings, Flux's screened and unfiltered draws, Bounded and its pilot and systems, and the release_02, CPU slack, tail-value and pivotal draws. It does not establish how a new list was generated or cover every development fixture ever used. Older frozen runners are unchanged and do not invoke it automatically.
