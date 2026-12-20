#!/usr/bin/env bash
# Build immutable source trees separately, without switching the checkout.
set -euo pipefail
work=$1
mkdir -p "$work/bin"
export CARGO_TARGET_DIR="$work/target"
export RUSTFLAGS='-C target-cpu=native'
for source in sprint windows; do
    if [ "$source" = sprint ]; then
        ref=81bf012396b059ce292179c334d13632c4eff054
        features=extreme
    else
        ref=ff9b9571b5ac2acb627f7abac55d46a08b6bf3bc
        features=convert-study
    fi
    mkdir "$work/$source"
    git archive "$ref" | tar -xf - -C "$work/$source"
    cargo build --locked --release --manifest-path "$work/$source/Cargo.toml" -p blockfish \
        --features "$features,block-stacker" --bin digkiwi-play --bin digkiwi-decide
    for cmd in play decide; do
        cp "$CARGO_TARGET_DIR/release/digkiwi-$cmd" "$work/bin/$source-$cmd"
    done
done
