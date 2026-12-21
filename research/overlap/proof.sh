#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
mkdir -p target
python3 ladder.py > target/proof.txt
lib=$(cargo build --release --locked --target-dir target --message-format=json | python3 -c '
import sys,json
print(next(m["filenames"][0] for m in map(json.loads,sys.stdin)
           if m["reason"]=="compiler-artifact" and m["target"]["name"]=="block_stacker"))
')
rustc --edition=2021 -O ladder.rs -L dependency=target/release/deps --extern block_stacker="$lib" -o target/ladder
target/ladder >> target/proof.txt
cat target/proof.txt
if test -f proof.txt; then cmp proof.txt target/proof.txt; fi
