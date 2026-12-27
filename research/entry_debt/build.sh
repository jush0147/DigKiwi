#!/usr/bin/env bash
set -euo pipefail
out=${1:?build directory}
mkdir -p "$out"
sed '/^int main(/,$d' research/stop_search/prove.cpp > "$out/base.h"
sed '/^int main(/,$d' research/shortlists/joint.cpp > "$out/joint_impl.h"
sed '/^int main(/,$d;s/extra<=3/extra<=5/' research/deadline_cost/ten.cpp > "$out/ten.h"
for name in hold_open project;do
    g++ -O3 -std=c++20 -march=native -Wall -Wextra -Iresearch/stop_search -iquote "$out" "research/entry_debt/$name.cpp" -o "$out/$name"
done
if [[ ${2:-} != proof ]];then
    bash research/continuation_cost/compile.sh "$out"
    if [[ ${2:-} == games ]];then
        export RUSTFLAGS='-C target-cpu=native' CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$(cd "$out" && pwd)/build}"
        cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
        cp "$CARGO_TARGET_DIR/release/digkiwi-play" "$out/"
    fi
fi
