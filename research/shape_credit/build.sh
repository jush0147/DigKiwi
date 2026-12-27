#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
for f in stop_search/prove.cpp shortlists/joint.cpp entry_debt/hold_open.cpp;do
    case "$f" in stop*) file=base;;short*) file=joint_impl;;entry*) file=cover9;;esac
    sed '/^int main(/,$d' "research/$f" >"$out/$file.h"
done
g++ -O3 -std=c++20 -Wall -Wextra -march=native -Iresearch/stop_search -iquote "$out" research/shape_credit/cycles.cpp -o "$out/cycles"
sed '/^int main(/,$d' research/shape_credit/cycles.cpp > "$out/cycles.h"
g++ -O3 -std=c++20 -Wall -Wextra -march=native -Iresearch/stop_search -iquote "$out" research/shape_credit/finish.cpp -o "$out/finish"
g++ -O3 -std=c++20 -Wall -Wextra -march=native -Iresearch/stop_search -iquote "$out" research/equal_time/single.cpp -o "$out/single"
if [[ ${2:-} == games ]];then
    out=$(cd "$out" && pwd)
    tmp=$(mktemp -d "$out/host-XXXXXX")
    Y=research/option_value
    sed "s|../../block|$PWD/block|g;s/option-host/shape-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
    sed 's/option-host/shape-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
    sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
    sed 's/t + 14/240/' research/continuation_cost/host.rs >> "$tmp/host.rs"
    export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
    cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
    cp "$CARGO_TARGET_DIR/release/shape-host" "$out/"
    cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
    cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
fi
