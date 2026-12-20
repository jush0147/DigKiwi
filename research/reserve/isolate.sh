#!/bin/sh
set -eu
: "${CARGO_TARGET_DIR:?use an absolute build path}"
rev=c21080becca86f05332d66d6f4574071e1b45ef2
tmp=$(mktemp -d)
git archive "$rev" Cargo.toml Cargo.lock blockfish.proto blockfish-engine blockfish-client block-stacker models support research/convert/development research/tail_value | tar x -C "$tmp"
cp research/reserve/isolate.rs "$tmp/blockfish-engine/examples/isolate.rs"
cd "$tmp"
# Only expose the public-observation converter to the isolated example.
sed -i 's/    fn snapshot(\&self)/    pub fn snapshot(\&self)/' blockfish-engine/src/decision.rs
if [ "${2:-}" = mask ]; then
    # Countercheck only. Do not change mode 1 or mode 3.
    sed -i '/let mut true_q = \[0u8; 36\];/i\        if oracle_mode == 2 { true_holes[g..].fill(0); }' blockfish-engine/src/ai/flux/kite/fp.rs
fi
cat >> blockfish-engine/Cargo.toml <<'END'

[[example]]
name = "isolate"
required-features = ["block-stacker", "convert-study", "zero-profile"]
END
cargo build --locked --release -p blockfish --features block-stacker,convert-study,zero-profile --example isolate
cp "$CARGO_TARGET_DIR/release/examples/isolate" "$1"
