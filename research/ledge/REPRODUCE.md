# Reproduce the three Wide builds

[繁體中文報告](README.md) · [Protocol](PLAN.md) · [Original audit](../reach_audit/REPORT.md) · [Scores](results/paired.csv) · [Replay archive](results/games.zip)

V0 is the original six-row search. Neon V2 fixes kick order for the horizontal I. Ledge also tracks temporary motion above the cap before clipping the final landings. Only V2 is enabled by default on this branch for policies using this kernel. BC-4 remains the default strategy. No deployment, weights or gameplay runner changed.

All three builds completed 60/60 offline games. None reached 100L in 161 pieces or met that target in any of 30 two-start sessions. V2 averaged 185.17 pieces against 185.58 for V0. Ledge recovered missing representable landings on both stress sets and changed no inputs through lock 161 in the prospective study. The sample cannot resolve rare success rates. Hardware projections use a previous Windows trace. No new live games were played.

## Check the archived evidence

Use Bash from the root of a full checkout of this branch on Linux. Keep Python assertions enabled. Versions used were Rust 1.100.1, Node 24.22.3, Python 3.12, NumPy 2.3.5, SciPy 1.17.0 and scikit-learn 1.8.0. The independent physics checker uses the pinned replay library. Commands below write to a temporary directory.

```bash
set -euo pipefail
R=research/ledge
W=$(mktemp -d)
D="$W/results"
cp -r "$R/results" "$D"
export RUSTFLAGS='-C target-cpu=native' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python3 "$R/test_study.py"
git clone https://github.com/jush0147/jstris-replay-reconstructor.git "$W/reconstructor"
git -C "$W/reconstructor" checkout --detach 35eb0f574f327bdd939210157088e146eb7af25b
export PYTHONPATH="$W/reconstructor"
python3 "$R/evaluate.py" archive "$D"
sh "$R/extended.sh" "$D"
python3 "$R/evaluate.py" report "$D"
python3 "$R/routes.py" "$D"
python3 "$R/forks.py" "$D"
python3 "$R/horizon.py" "$D"
cp -r "$R/development" "$W/check"
python3 "$R/witness.py" "$W/check"
diff "$R/development/witness.json" "$W/check/witness.json"
diff -rq "$D" "$R/results"
```

The first checker verifies both input routes through 161. The second adapts a hash-checked temporary copy for the full 240-lock host limit. The archive includes all 33,355 actual locks. Timing and CPU observations are reused here. The three conditional forks and their longer follow-ups are post hoc diagnostics.

## Build the frozen policies and separate research tools

Use separate target directories to avoid sharing enabled features across builds. The two reference revisions precede the Ledge feature. The Ledge build uses the [policy freeze](https://github.com/jush0147/DigKiwi/commit/6ca7ffee38b5133fa60c808872e3f56ebf2c4f12). The [manifest](results/draw.json) was committed at 32b0c068 before any assignment ran.

```bash
build_policy() {
    local v=$1 rev=$2 features=$3
    mkdir "$W/$v-src"
    git archive "$rev" Cargo.toml Cargo.lock blockfish-engine blockfish-client block-stacker \
        support models research/reach research/tail_value/mean.txt research/tail_value/tail.txt |
        tar -x -C "$W/$v-src"
    (cd "$W/$v-src"
     CARGO_TARGET_DIR="$W/$v" cargo build --locked --release -p blockfish \
        --features "$features,block-stacker" --bin digkiwi-play --bin digkiwi-decide --example reach_features)
}
build_policy v0 576db441 reach-study
build_policy v2 9b3069d4 reach-study
build_policy ledge 6ca7ffee ledge-study
V0="$W/v0/release"
V2="$W/v2/release"
V3="$W/ledge/release"
programs=("$V0/digkiwi-play" "$V2/digkiwi-play" "$V3/digkiwi-play")
export CARGO_TARGET_DIR="$W/tools"
T="$W/tools/release/examples"
cargo build --locked --release -p blockfish --features ledge-audit --example ledge_audit
cargo build --locked --release -p blockfish --features reach-study,block-stacker --example ledge_labels
cargo build --locked --release -p blockfish --features reach-study,split-study --example reach_resample
cargo build --locked --release -p blockfish --features pivotal-study,block-stacker,zero-profile --example paired_eval_4p
cargo test --locked --release -p blockfish --features ledge-audit --test ledge
for policy in reach-study ledge-study
do
    cargo test --locked --release -p blockfish --features "$policy,split-study" --lib --test pivotal
done
```

## Replay every scheduled opening

The host keeps the seed and both hidden streams. The policy gets a public spawn, including Current, Hold and exactly five previews. All three policies play every assignment with the default first-bag rejection rule and Bound disabled. Gate and the time budget are applied later. Use the saved draw for reproduction. A local rebuild can have a different hash, so the reproduction switch logs local hashes separately and retains all seed checks. Omitting the raw directory invokes the original prospective draw procedure.

```bash
mkdir "$W/new"
cp "$D/draw.json" "$W/new/"
python3 "$R/draw.py" "$W/new" "${programs[@]}" --raw "$W/raw" --reproduce
python3 "$R/evaluate.py" archive "$W/new" --raw "$W/raw"
sh "$R/extended.sh" "$W/new"
python3 "$R/evaluate.py" report "$W/new"
python3 "$R/routes.py" "$W/new"
diff "$D/routes.csv" "$W/new/routes.csv"
python3 "$R/forks.py" "$W/new" --binary "$T/reach_resample"
python3 "$R/horizon.py" "$W/new" --binary "$T/reach_resample"
diff "$D/forks.json" "$W/new/forks.json"
diff "$D/horizon.json" "$W/new/horizon.json"
python3 "$R/latency.py" "$W/new" "$V0/digkiwi-decide" "$V2/digkiwi-decide" "$V3/digkiwi-decide"
```

Compare outcomes and decisions separately from host clocks. The RPC check rejects five malformed requests per build, verifies seven out-of-order calls and measures a fixed 159-board trace twice per build. Conditional samples replace both unseen streams before the first action. Both actions share each stream pair and then use V2 Wide, regardless of the original controller. No resampling feature is linked into a play binary.

## Repeat the development diagnostics

The original fuzzer inserts code into the V0 source. The wrapper uses an isolated archive and substitutes the local repository path. In the two-kernel output, arrays are ordered V2 then Ledge. Counts of missing landings differ from counts of affected board and piece pairs. The reference is FastPlaceGen within the shared output mask.

```bash
python3 "$R/recheck.py"
"$T/ledge_audit" > "$W/stress.json"
"$T/ledge_audit" extra > "$W/extra.json"
python3 "$R/observed.py" "$T/ledge_audit" "$W/observed.json"
for f in stress extra observed
do
    python3 -c 'import json,sys; a,b=map(lambda p: json.load(open(p)),sys.argv[1:]); assert a==b' \
        "$W/$f.json" "$R/development/$f.json"
done
E="$W/dev"
mkdir "$E" "$W/old" "$W/newfit"
python3 -c 'from research.paired_diagnostics.corpus import neon_seeds; print(*neon_seeds()[:40],sep="\n")' |
    "$T/paired_eval_4p" --threads 3 --strategies wide > "$E/wide40.jsonl"
python3 "$R/review.py" "$E" "${programs[@]}"
diff "$R/development/review.json" "$E/review.json"
python3 "$R/witness.py" "$E" --builds "$V2/digkiwi-play" "$V2/digkiwi-decide" "$T/reach_resample"
diff "$R/development/witness.json" "$E/witness.json"
python3 research/reach/fit.py "$V0/examples/reach_features" "$W/old" "$W/old"
python3 research/reach/fit.py "$V2/examples/reach_features" "$W/newfit" "$W/newfit"
for f in mean.txt moment.txt
do
    cmp "$W/old/$f" "research/reach/$f"
    cmp "$W/newfit/$f" "$R/development/refit/$f"
done
python3 "$R/value.py" "$E" "$W/old" "$W/newfit" "$V0/examples/reach_features" \
    "$V2/examples/reach_features" "$V3/examples/reach_features"
python3 "$R/labels.py" "$E" "$V0/examples/reach_features" "$V2/examples/reach_features" "$T/ledge_labels"
for f in features.json fixed_pairs.csv labels.csv labels.json
do
    diff "$R/development/$f" "$E/$f"
done
```

The 40 old seeds include a V0 top-out. The −2.025 result averages terminal locks across all 40. Among 39 common finishes the difference is −1.513. The archived Flux witness uses the uniform first bag. It retains 159 locks, with a two-move placement swap and 731 inputs on V2 against 729 originally. The Wide 166 and Pivot 167 witnesses use the default first bag.

The refit keeps historical targets fixed. The cross-check uses the archived integer trees, separately replays a subset of Wide labels and scores the old 16 accepted action pairs. Those pairs exclude actions that the original model rejected. All old data and conditional forks are excluded from the prospective sample.


The [witness follow-up](development/witness.json) takes all input disagreements between V2 Flux and V2 Wide on the uniform 159 replay from lock 120 onward. The host first replays the factual streams as a separate check. It then replaces the unseen streams with 64 paired samples per position. Each first action is followed by either Flux or Wide through 161. A missing completion time means the branch did not finish by 161. The three positions come from a known success on a single seed. Conditional rates describe only these snapshots and continuation policies.
