set -eu
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
export CARGO_TARGET_DIR="$(realpath -m "$1")"
export RUSTFLAGS='-C target-cpu=x86-64-v3'
git archive b9861e95df2ecce67a2ce32525d42912ca8dc3e6 Cargo.lock Cargo.toml blockfish-engine block-stacker blockfish-client support blockfish.proto | tar -xC "$root"
python3 research/nine/geometry/full/prepare.py "$root" "$2"
cd "$root"
cargo build -j2 --offline --locked --release -p blockfish --features block-stacker,numeric-probe --example zero_local
cp "$CARGO_TARGET_DIR/release/examples/zero_local" "$CARGO_TARGET_DIR/full-$2"
