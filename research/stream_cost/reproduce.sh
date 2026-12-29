#!/bin/bash
# At repository root with the pinned reconstructor on PYTHONPATH.
set -euo pipefail
k=research/stream_cost
out=$(realpath "$1")
mkdir -p "$out"
b=$(mktemp -d "$out/verify-XXXXXX")
mode=${2:-audit}
py() { python3 -B "$k/$1.py" "${@:2}"; }
g++ -std=c++20 -O3 -march=native -Wall -Wextra "$k/stream.cpp" -o "$b/withdrawn"
g++ -std=c++20 -O3 -march=native -Wall -Wextra "$k/ordered.cpp" -o "$b/stream"
py regression "$b/stream" "$b/withdrawn" | cmp "$k/examples/regression.json" -
py oracle "$b/stream" | cmp "$k/examples/tiny.json" -
py ninth | cmp "$k/examples/ninth.json" -
py examples "$b/stream" | cmp "$k/examples/results.json" -
node "$k/five.mjs" | cmp "$k/examples/five.json" -
py figure | cmp "$k/examples/five.svg" -
case "$mode" in
  audit|full) ;;
  repeat)
    export RUSTFLAGS="-C target-cpu=native" CARGO_TARGET_DIR="$b/target"
    cargo build --locked --release -p blockfish --features strata-study,block-stacker --bin digkiwi-play
    cp "$b/target/release/digkiwi-play" "$b/"
    bash "$k/build.sh" "$b"
    ;;
  *) exit 2 ;;
esac
for name in confirm blind; do
  sc=confirm
  table=confirm
  if [[ $name = blind ]]; then
    sc=cross_panel
    table=revised
  fi
  data="$b/$name"
  mkdir "$data"
  host=audit
  if [[ $mode = repeat ]]; then host=repeat; fi
  py "$sc" "$host" "$b" "$data/host"
  if [[ $mode = audit ]]; then
    py check "$k/$name" "$data"
  else
    py bounds "$k/$name" "$data/fresh" "$b/stream" 4
    py check "$k/$name" "$data" "$data/fresh"
  fi
  py interaction "$data" | cmp "$k/$table/interaction.json" -
done
