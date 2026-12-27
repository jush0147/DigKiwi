#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
if [[ ${2:-} != quick && ${2:-} != host ]];then bash research/entry_debt/build.sh "$out" "${2:-}";fi
sed '/^int main(/,$d;s/    Mask searchFree(/    virtual Mask searchFree(/;s/auto start=clock();/auto start=clock(); begin();/;s/    void run(){/    virtual void begin(){}; virtual void extraStats(){}; void run(){/;s/<<clock()-start<<endl;/<<clock()-start;extraStats();cout<<endl;/' research/entry_debt/hold_open.cpp >"$out/reference.h"
g++ -O3 -march=native -Wall -Wextra -std=c++20 -iquote "$out" -Iresearch/stop_search research/fast_release/fast.cpp -o "$out/fast"
if [[ ${2:-} == games || ${2:-} == host ]];then
    out=$(cd "$out" && pwd)
    tmp=$(mktemp -d "$out/host-XXXXXX")
    Y=research/option_value
    sed "s|../../block|$PWD/block|g;s/option-host/nine-host/g" "$Y/Cargo.toml" > "$tmp/Cargo.toml"
    sed 's/option-host/nine-host/g' "$Y/Cargo.lock" > "$tmp/Cargo.lock"
    sed '/^fn main()/,$d' "$Y/host.rs" > "$tmp/host.rs"
    cat research/fast_release/host.rs >> "$tmp/host.rs"
    export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$out/build}"
    cargo build --locked --release --manifest-path "$tmp/Cargo.toml"
    cp "$CARGO_TARGET_DIR/release/nine-host" "$out/"
fi
