set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export RUSTFLAGS='-C target-cpu=x86-64-v3'
export CARGO_TARGET_DIR="$(realpath -m "$1")"
python3 research/nine/p1/cross/build.py "$tmp/probe" "${@:2}"
cd "$tmp/probe"
cargo build -j1 --offline --release --locked -p blockfish --features block-stacker,zero-profile --example astra_9l
cp "$CARGO_TARGET_DIR/release/examples/astra_9l" "$CARGO_TARGET_DIR/release/examples/cross_trace"
