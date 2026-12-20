# Reproduce Relay on V2

[繁體中文研究報告](README.md) · [Protocol](PLAN.md) · [Frozen policy](../../blockfish-engine/src/ai/flux/kite/relay.rs) · [Manifest](results/draw.json) · [Trial summary](results/summary.json) · [One-move interventions](results/effect.json)

Relay evaluates the top two or three close V2 Wide placements in paired 21-lock simulations, then checks a proposed change on another batch of simulated futures. Only the first action is executed. A player sees Current, a separate Hold, five previews, the public board and counters. Only the offline host receives an opening identifier.

The [policy freeze](https://github.com/jush0147/DigKiwi/commit/2da0d370d5d831271a110c3fc2dcf9b7ff7908e8) precedes the [OS draw commit](https://github.com/jush0147/DigKiwi/commit/493ce0267fbb4ca68344907f15a6d96c618c5855). Every assigned opening counts. The trial uses the Jstris first-bag rejection rule. The historical Flux witness uses its original uniform first bag. All reported games and time windows in the new trial are offline.

## Set up

Run from the repository root in Bash, with Python assertions enabled. Tested on Linux with Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5 and SciPy 1.17.0. Keep the replay verifier pinned.

```bash
set -euo pipefail
R=research/relay
W=$(mktemp -d)
D="$W/results"
cp -r "$R/results" "$D"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
export RUSTFLAGS='-C target-cpu=native' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
```

## Check stored paths and regenerate reports

```bash
python3 "$R/evaluate.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/evaluate.py" report "$D"
python3 research/ledge/routes.py "$D"
python3 "$R/pace.py" "$D"
python3 "$R/paired.py" "$D"
python3 "$R/extend.py" "$D"
diff -rq "$D" "$R/results"
```

The archive pass replays the first 161 locks, checks the independent physics table digest and verifies the saved trajectories. The extended pass uses a temporary copy of the independent physics checker with its terminal limit raised to 240. The extra fork check uses the JavaScript placement and refill rules. It validates revealed rows, inputs and dig counts. A newly spawned hole is only checked after it becomes visible.

## Run the player and tests

```bash
export CARGO_TARGET_DIR="$W/play"
B="$CARGO_TARGET_DIR/release"
cargo build --locked --release -p blockfish --features relay-study,block-stacker \
  --bin digkiwi-play --bin digkiwi-decide
cargo test --locked --release -p blockfish --features relay-study,block-stacker \
  --lib --test pivotal --test relay
RELAY_DECIDE="$B/digkiwi-decide" python3 "$R/test_study.py"
"$B/digkiwi-decide" --strategy relay < docs/opening.jsonl
"$B/digkiwi-play" --strategy relay --seed 810000 --limit 240
```

The name `wide` here denotes V2 Wide, which the Windows deployment calls `wide_v2`. The default engine stays BC-4. Keep `ledge-study` off. The live-style decision process needs only `relay-study`. This study has no live adapter. The following example is a separate offline diagnostic build.

```bash
export CARGO_TARGET_DIR="$W/tools"
T="$CARGO_TARGET_DIR/release/examples/relay_pairs"
cargo build --release --locked -p blockfish --features relay-study,pivotal-audit,block-stacker \
  --example relay_pairs
```

## Replay the full assignment

```bash
N="$W/rerun"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/evaluate.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/evaluate.py" report "$N"
python3 research/ledge/routes.py "$N"
python3 "$R/pace.py" "$N"
python3 "$R/paired.py" "$N" --host "$T"
python3 "$R/extend.py" "$N" --binary "$B/digkiwi-decide"
for f in routes.csv forks.csv effect.json pace.json extension.csv extension.json
do
    diff "$D/$f" "$N/$f"
done
```

Keep the committed manifest. Running draw.py without a raw directory is the prospective draw operation, intended only for a new study after a fresh freeze. Reproduction allows the compiler output hash to differ while retaining the same seeds. CPU, wall time and projected window costs depend on the machine. For exact action comparisons, use the archived traces with the original compiler and feature set. The fork host reads the Wide input prefix and reconstructs each state on the same original streams. It accepts no decision feedback from the replay outcome.

## Development and matched timing

The scripts below regenerate development artifacts in place. The Neon analysis requires the [independent evaluation commit](https://github.com/jush0147/DigKiwi/commit/2aacb7658b2fa00a87fa2a012fbad7f2eb87c980) in the local Git object database. The prospective replay above only needs this branch. The Windows reference and Neon manifest are verbatim copies of `ff9b9571:deploy/v2-windows.json` and `2aacb765:research/convert_paired_eval/draw.json`. Run the timing command with no other heavy CPU jobs.

```bash
git fetch origin research/convert-v2-paired-eval-5000
python3 "$R/neon.py"
python3 "$R/segments.py"
python3 "$R/witness.py" "$B/digkiwi-play" "$T"
python3 "$R/extend.py" "$R/development" --play "$B/digkiwi-play" --binary "$B/digkiwi-decide"
python3 "$R/timing.py" "$B" "$W/timing.json"
python3 "$R/latency.py" "$D" "$B/digkiwi-decide"
```

The serial test verifies V2 Wide input hashes, warms a fresh process per game and arm, alternates arm order and sends 521 identical public observations per arm. The matched projection multiplies the historical Windows V2 timing for each observation by its Linux Relay/Wide ratio. The pooled projection uses one scale factor equal to total Windows V2 time divided by total Linux V2 time. Both are approximations. The browser, screen recognition, input queue and i5 thermal behavior require separate measurements.

The last latency command replays the slowest 64 worker decisions per policy. These are selected outliers. The exploratory extension checks each 21-lock fork then continues approved changes to 42 locks. For the historical Wide 165 case it follows both proposed moves to lock 161. Its JavaScript host reconstructs source order from the complete Wide archive. Hold is already filled so one piece is exposed at each lock. It reveals new garbage only on refill. Only a public observation is written to the separate decision process. Replaying saved actions does not require that process.

To check the optional Windows targets after installing their Rust standard libraries, run the following at the repository root.

```bash
for target in x86_64-pc-windows-msvc x86_64-pc-windows-gnu
do
  cargo check --release --locked -p blockfish --features relay-study,block-stacker \
      --target "$target" --bin digkiwi-play --bin digkiwi-decide
done
```
