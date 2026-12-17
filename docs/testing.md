# Release verification

[Overview](../README.md) · [Decision interface](decision.md) · [Paired evaluation](../research/release_02/README.md)

## Build boundaries

Build from the repository root with the lock file. The policy library and streaming executable need Rust only. Python is used for offline regression checks. Tests for this release used Linux x86-64, Rust 1.100.1 and Python 3.12. Other compilers may break ties differently.

| Cargo feature for package `blockfish` | Targets and purpose |
| --- | --- |
| `decision` | `blockfish::decision`, `digkiwi-decide`. No simulator or process CPU timer. |
| `decision,block-stacker` | All four release binaries, including the Neon simulator `digkiwi-play`. |
| `block-stacker` | Original BC-4 batch CLI `digkiwi` and viewer `digkiwi-replay`. |
| `flux`, `bounded`, `split-study` | Linux research profiles. The historical Runner, finite-budget example and conditional study require progressively more instrumentation. |
| `research-tools` | Archived examples such as `verify_jstris_rules`. Some experiments require external files. Follow the matching historical commit to reproduce older reports. |

In the v0.1 batch format, `baseline_commit` identifies the original policy. Set `--git-commit "$(git rev-parse HEAD)"` for local batch provenance. Otherwise the CLI uses `GITHUB_SHA` or falls back to the original baseline ID. Keep v0.1 and v0.2 datasets separate.

The feature flags for older research binaries retain their historical meaning. Use runtime strategy names for both v0.2 executables. Research scripts, the CPU profiler, oracle experiments and the optional GUI are outside the decision build. Historical GitHub Actions files are kept [as data](../research/workflows/). The v0.1 batch workflow remains manual.

## Routine regression

On Linux with Cargo, Python 3.10+ and gzip, run

```sh
scripts/check-release.sh
```

This runs the simulator, policy, legacy prefix, Runner and budget tests. It verifies the model digests, saved 168-piece game, JSON protocol, 159-piece solution, representative corrected Flux/Kite/Tilt paths, the high-board I-piece case, archived Flux screening manifests and the paired tables. The BC-4 prefix search can take several minutes. The script does not rerun screening or draw seeds.

For portable builds, the following narrower commands need no Python or Linux profiler.

```sh
cargo test --locked --release -p blockfish --features decision --lib
cargo build --locked --release -p blockfish --features decision,block-stacker --bins
```

For a cross-check on Linux, install Rust targets with `rustup target add x86_64-pc-windows-msvc x86_64-pc-windows-gnu`. Run the following command for each target. This checks Rust types and platform-specific compilation. Linking and live Windows behavior require a Windows toolchain and runtime.

```sh
cargo check --locked --release -p blockfish --target x86_64-pc-windows-msvc --features decision,block-stacker --bins
```

The optional full workspace test requires SDL2 and SDL2_ttf development libraries. Checking every research feature also requires a `protoc` executable on PATH.

```sh
cargo test --locked --release --workspace --features blockfish/decision
cargo check --locked --release -p blockfish --all-features --all-targets
```

## Verify the two Flux transcripts

The historical Runner prints its original BC-4 header. Check for `flux` in the trace stages. The resimulation checks decisions and audit mode, ignoring timing. Keep the two source trees and build directories separate.

```sh
work=$(mktemp -d)
CARGO_TARGET_DIR="$work/current" cargo build --locked --release -p blockfish --features flux --bin digkiwi-hunt
python3 -B research/flux/recheck.py research/neon_baseline/results "$work/current/release/digkiwi-hunt" 15818451016100473251
mkdir "$work/flux"
git archive 3b9fbb1 | tar -x -C "$work/flux"
(cd "$work/flux" && CARGO_TARGET_DIR="$work/original" cargo build --locked --release -p blockfish --features flux --bin digkiwi-hunt)
python3 -B research/flux/recheck.py research/flux/evidence "$work/original/release/digkiwi-hunt" 15818451016100473251
```

For the old BC-4 benchmark, the following **full search** compares all moves, including inputs. Run from the repository root so that the original CLI can verify its model file.

```sh
cargo build --release --locked -p blockfish --features block-stacker --bin digkiwi
python3 -B scripts/mass_legal/verify_replay.py benchmarks/bc4_m5005/seed_102015_pcs_168.replay.json --binary target/release/digkiwi
```

## Independent physics and rules

The independent replay implementation is an optional test dependency. Use the pinned version, including its sample replays. These commands rebuild the two external placement fixtures and check 329 recorded locks, rule edge cases, 900 archived Neon games, Flux 159 and the paired release traces through lock 161.

```sh
work=$(mktemp -d)
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$work/reconstructor"
git -C "$work/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$work/reconstructor"
python3 -B -m jstris_replay -i "$PYTHONPATH/data/sample_100l_cheese_replay.txt" -o "$work/out_1"
python3 -B -m jstris_replay -i "$PYTHONPATH/data/sample_100l_cheese_replay_2.txt" -o "$work/out_2"
JSTRIS_FIXTURES="$work" cargo run --release --locked -p blockfish --features research-tools --example verify_jstris_rules
python3 -B research/neon_baseline/verify.py research/neon_baseline/results/corrected.zip "$work/neon" --independent
cmp "$work/neon/physics.json" research/neon_baseline/results/physics.json
python3 -B research/release_02/analyze.py research/release_02/results "$work/release" --independent
cmp "$work/release/physics.json" research/release_02/results/physics.json
```

The [original audit](../research/bounded_audit/REPORT.md) and [corrected regression](../research/neon_baseline/README.md) cover different engine versions. The 900 archived games reuse the same 300 seeds. Their statistics are separate from the new paired comparison.
