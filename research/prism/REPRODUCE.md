# Reproducing Prism

[繁體中文報告](README.md) · [Frozen plan](PLAN.md) · [Registered openings](results/draw.json) · [Summary](results/summary.json) · [Crossed futures](results/crossed.json)

This is an offline CPU experiment. The research player accepts only the public observation. Hold is a separate slot alongside Current and five previews. Play never requires a real account. The independent seeds and unseen futures are inputs to offline evaluation hosts only.

## Audit the evidence

Start at the repository root. Use Bash, Rust 1.100.1, Node 24.22.3, Python 3.12.14 with assertions enabled, NumPy 2.3.5 and SciPy 1.17.0. Work on copies. The external verifier is pinned by revision and checked by file hash. Run the full historical and prospective analyses from the stored traces.

```bash
set -euo pipefail
R=research/prism
W=$(mktemp -d)
D="$W/results"
E="$W/development"
cp -r "$R/results" "$D"
cp -r "$R/development" "$E"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2

python3 "$R/paired.py" "$E"
python3 "$R/development.py" "$E"
python3 "$R/noise.py" "$E"
python3 "$R/check.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/analyze.py" "$D"
python3 "$R/retention.py" "$D"
python3 "$R/grid.py" "$D"
python3 "$R/crossed.py" "$D"
python3 "$R/horizon.py" "$D"
python3 "$R/transfer.py" "$E" --folder "$D"
diff -rq "$D" "$R/results"
diff -rq "$E" "$R/development"
```

The optional chart can be rebuilt with Matplotlib 3.10.8 via `python3 "$R/plot.py" "$D"`. The transfer diagnostic additionally chooses actions on the replacement grid and checks them on the unused original future. It was added after registration.

The first verifier applies the earlier 161-lock check and replays the suffix separately. The extension uses a temporary copy to verify both key sequences to the actual end, including finishes beyond 161. [Scoring](../sub160/score.py) computes the 159 proof stop from the public state. The [session clock](../relay/evaluate.py) consumes that stop. Wall times include contention between workers. CPU seconds are per child. The clock model cannot reproduce Windows capture, scheduling or real input latency.

## Build the policy and run the checks

```bash
export CARGO_TARGET_DIR="$W/build" RUSTFLAGS='-C target-cpu=native'
B="$CARGO_TARGET_DIR/release"
cargo build --locked --release -p blockfish --features prism-study,scout-study,block-stacker \
  --bin digkiwi-play --bin digkiwi-decide
cargo test --locked --release -p blockfish --features prism-study,scout-study,block-stacker --lib
"$B/digkiwi-decide" --strategy prism < docs/opening.jsonl
PRISM_DECIDE="$B/digkiwi-decide" python3 "$R/test_prism.py" -v
python3 "$R/preflight.py" "$B" "$W/preflight.json"
python3 "$R/speed.py" "$B" "$W/timing.json"
python3 "$R/latency.py" "$D" "$B/digkiwi-decide"
```

The portable RPC needs only prism-study. Keep ledge-study disabled. For Windows type checks, install the x86_64-pc-windows-gnu and x86_64-pc-windows-msvc Rust targets. For each target run `RUSTFLAGS='' cargo check --locked -p blockfish --features prism-study --bin digkiwi-decide --target TARGET`. This does not run Windows.

The preflight compares older V2 Wide and Convert paths and the historical Flux 159 uniform fixture. The timing script validates three Wide path hashes, then gives the same 521 observations to each policy, warming the process once per trace. The first run in [timing_under_build.json](development/timing_under_build.json) overlapped compilation. [timing.json](development/timing.json) is the separate serial run. The retest in latency.json selects only decisions exceeding 250 ms before Bound under parallel load. It cannot characterize ordinary latency. Write new measurements outside the evidence tree.

## Replay the assigned games and isolated changes

```bash
N="$W/replay"
mkdir "$N"
cp "$D/draw.json" "$N/"
python3 "$R/draw.py" "$N" "$B/digkiwi-play" --raw "$W/raw" --reproduce
python3 "$R/check.py" archive "$N" --raw "$W/raw"
sh "$R/extended.sh" "$N"
python3 "$R/analyze.py" "$N"
python3 "$R/compare.py" "$D" "$N"
python3 "$R/retention.py" "$N" --binary "$B/digkiwi-decide"
for f in routes.csv streams.csv {scout,prism}-interventions.{csv,json}; do
  diff "$D/$f" "$N/$f"
done
```

The reproduce flag permits a different build hash. Resume an interrupted run with the same binaries and raw directory. Running draw.py without the raw argument registers a new experiment. The comparison ignores wall time and verifies each observation, decision and terminal result. Timings and any outputs that depend on timings may differ.

## Rebuild the conditional samples

```bash
cargo build --locked --release -p blockfish --features reach-study,split-study --example prism_pairs
cargo build --locked --release -p blockfish --features prism-audit,scout-study --example prism_probe
H="$B/examples/prism_pairs"
P="$B/examples/prism_probe"
python3 "$R/paired.py" "$E" --binary "$H" --cache "$W/old-cache"
python3 "$R/development.py" "$E" --binary "$P"
python3 "$R/noise.py" "$E"
python3 "$R/grid.py" "$N" --host "$H" --probe "$P" --cache "$W/grid-cache"
python3 "$R/crossed.py" "$N"
python3 "$R/horizon.py" "$N"
python3 "$R/transfer.py" "$E" --folder "$N"
diff -rq "$E" "$R/development"
for f in grid.csv grid.jsonl.gz crossed.json horizon.json transfer.json; do diff "$N/$f" "$D/$f"; done
```

[prism_pairs](../../blockfish-engine/examples/prism_pairs.rs) uses a separate conditional Stacker build. It reconstructs the prefix, verifies the observed board, replaces both hidden streams, verifies the board again, forces each fixed action and asks Wide to play the remaining 19 moves. [The grid check](grid.mjs) replays all these branches with the JavaScript physics, validates each preview and garbage row at its stream index and enforces the shared factors. No actions or results from these samples enter the primary comparison.

[prism_probe](../../blockfish-engine/examples/prism_probe.rs) is an instrumented public RPC. For each candidate the log holds rank offset (1 is Wide's runner-up), normalized deficit, containment in thousandths and inputs. A missing mass is −1. For each simulated validation world the log contains 0, merge step (0 if separate), estimated mean delta in thousandths and weighted tail delta in millionths. The final eight integers record decision status (0 skipped, 1 kept, 2 changed), rank offset, deficit, scenario count, unmerged count, total gain, largest favorable gain and positive count.

The old conditional data use [Scout's two replacement worlds](../scout/RESAMPLE.md). The [new grid](grid.py) uses the independent key committed in the new draw. Each row of grid.csv is one pair of actions for one of four conditional worlds. The row and column indices describe shared streams. Only opposite corners have both streams independently replaced. Rows from a given opening always stay together for inference.
