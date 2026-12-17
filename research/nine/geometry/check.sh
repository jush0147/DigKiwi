set -eu
d=research/nine/geometry
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
export CARGO_TARGET_DIR="$(realpath -m "$1")"
export RUSTFLAGS='-C target-cpu=x86-64-v3'
git archive b9861e95df2ecce67a2ce32525d42912ca8dc3e6 Cargo.lock Cargo.toml blockfish-engine block-stacker blockfish-client support blockfish.proto | tar -xC "$root"
python3 "$d/inject.py" "$root" cache
cat "$d/boundaries.rs" >>"$root/blockfish-engine/src/ai/fast.rs"
echo 'fn main(){blockfish::ai::fast::boundary_checks();}' >"$root/blockfish-engine/examples/zero_local.rs"
cd "$root"
GEO_MODE=cache_verify cargo run -j2 --offline --locked --release -p blockfish --features block-stacker,numeric-probe --example zero_local
