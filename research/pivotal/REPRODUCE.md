# Reproduce the pivotal search study

[Report in Traditional Chinese](README.md) · [Frozen protocol](PLAN.md) · [Frozen engine](https://github.com/jush0147/DigKiwi/commit/ab1dc927a4d9a4348b87440b0a0c32b9a72c1811) · [Draw](results/draw.json) · [Study archive](results/games.zip)

Use the root of `research/kiwi-pivotal-search` on Linux. The study used Rust 1.100.1, Python 3.12, Node 24.22.3, NumPy 2.3.5, SciPy 1.17.0 scikit-learn 1.8.0 and Matplotlib 3.10.8. Keep Python assertions enabled. No browser, network game, Jstris credentials or live adapter is needed. All commands below operate on local files after dependencies and the optional physics reference are available.

## Recalculate statistics

```sh
R=research/pivotal
W=$(mktemp -d)
D="$W/data"
cp -r "$R/results" "$D"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MPLCONFIGDIR="$W/mpl" XDG_CACHE_HOME="$W/cache"
(cd "$R" && python3 -m unittest)
python3 "$R/study.py" report "$D"
python3 "$R/outcomes.py" "$D"
python3 "$R/sessions.py" "$D"
python3 "$R/order.py" "$D"
python3 "$R/margin.py" "$D"
diff -rq "$R/results" "$D"
```

For a quick check, run just `outcomes.py` on the copy. It uses the saved [per-game](results/paired.csv) and [fork](results/checkpoints.csv) records. In [tail.json](results/tail.json), `pivot-wide-180` is the primary search contrast. In that file `p90` is the fraction at or above 90 digs. In the legacy [clock report](results/summary.json) the arm-level field with this name is a percentile in rows. Fractions range from 0 to 1. Bootstrap intervals are paired, with all checkpoint rows from the same seed resampled together.

[study.py](study.py) binds this study's [assignments](draw.py) to the previous study's [archiver](../tail_value/pack.py) and [clock analysis](../tail_value/analyze.py). All controls use the same v0.3.0 play driver. Each zip entry `000-pivot.jsonl.gz` contains actual public observations, moves, wall times in microseconds, audit fields and a terminal outcome. The corresponding `path-000-pivot.jsonl.gz` contains [Glide annotations](../tail_value/REPRODUCE.md). Treat seeds as strings. The host's terminal record is never a player input.

[exchange_sessions.csv](results/exchange_sessions.csv) lists actual charged starts by task, rule and pair. A negative check index means no decision point was reached. The authoritative Gate-only sessions are cross-checked against [sessions.csv](results/sessions.csv). The progress and relaxed-finish comparisons each have their own clock and keep the proof allowance even though the 161-only proof is disabled. [permutations.json](results/permutations.json) is supplementary. The off-diagonal average over possible first and second starts uses each distinct pair of origins, with a paired bootstrap on origins for differences. It measures order sensitivity, without adding independent games.

## Build and replay

```sh
export CARGO_TARGET_DIR="$W/target"
export RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --release --locked -p blockfish --features pivotal-study,block-stacker --bin digkiwi-play --bin digkiwi-decide
cargo build --release --locked -p blockfish --features pivotal-audit,block-stacker --example pivotal_probe --example pivotal_replay
for f in decision pivotal-study pivotal-audit
do
  cargo test --release --locked -p blockfish --features "$f,block-stacker" --lib --test pivotal
done
python3 "$R/study.py" check "$D" --bins "$B"
python3 "$R/probe.py" "$D" "$B/examples"
diff "$R/results/checkpoints.csv" "$D/checkpoints.csv"
```

The optional policies are `blend`, `pivot` and `haste`. The control arms are `kite`, `wide` and `surge`. The checks include the historical Flux 159 with 729 keys, replay of the first assignment in each arm, shuffled and repeated decision requests and rejection of non-public inputs. Only `pivotal-audit` exports the second placement's input sequence for the matched intervention. It is absent from the blind play build. The two example programs separate decision and outcome measurement. The probe has no simulator input. The simulator replays a prefix, checks the entire current observation, clones the state, applies one proposed move, then asks Kite to decide anew at each following spawn. Held pieces, queue consumption and garbage refills can therefore differ.

To replay the actual draw with no replacements and compare every action, use the commands below. The physics reference can be a local copy at the pinned revision. Only cloning it requires network access. The original release, independent verifier and simulator source are unchanged.

```sh
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/study.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/draw.py" "$B/digkiwi-play" "$W/rerun" --draw "$D/draw.json"
python3 "$R/study.py" archive "$D" --compare "$W/rerun"
```

The archive check covers both original and rerouted inputs through 161. For finishes and exceptional traces through 175, the extra verifier uses a disposable copy of the independent code with only the length cap and saturated post-161 Bound horizon adjusted. Neither check certifies an official Jstris result. The compiler version may affect beam tie ordering. The archived executable digest identifies the original collection. Wall times vary across machines and are excluded from move equality checks.

To measure a single outstanding RPC on the historical 159 and 195 observation streams use `python3 "$R/study.py" fixtures "$D" --bins "$B"`. It replaces only the copy of `fixtures.json`. A Windows compile check can use `env -u RUSTFLAGS cargo check --release --locked -p blockfish --features pivotal-study,block-stacker --bin digkiwi-play --bin digkiwi-decide --target x86_64-pc-windows-msvc` or the GNU equivalent with the corresponding target installed.

## Historical development data

Use a disposable checkout for this section. The development scripts write alongside themselves. None of these rows are added to the new blind sample.

```sh
python3 "$R/history.py"
python3 "$R/intervene.py" "$B/examples/pivotal_replay"
python3 "$R/pilot.py" "$B/digkiwi-play" "$W/pilot"
python3 "$R/probe.py" "$D" "$B/examples" --dev
python3 "$R/exchange.py"
```

The classifier uses old Kite, Wide and Surge observations only. Its target is reaching 90 rows by 161. The saved coefficients are part of the pre-draw freeze. The comparison never refits on the new sample.
