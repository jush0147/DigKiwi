set -eu
deps=$1/release/deps
rustc --edition 2018 -C target-cpu=x86-64-v3 -O -L "dependency=$deps" --extern blockfish="$(ls -t "$deps"/libblockfish-*.rlib | head -1)" research/nine/geometry/full/edge.rs -o "$1/edge"
"$1/edge"
