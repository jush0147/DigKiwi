#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C
unset PYTHONOPTIMIZE
case "${1:-}" in
  ""|--full) ;;
  *) echo "Usage: bash verify.sh [--full]" >&2; exit 1 ;;
esac
mkdir -p target
dest=$(mktemp -d target/recheck.XXXXXXXX)
echo "Writing only under $dest and Cargo target/"
python3 replay.py "$dest"
python3 openings.py "$dest"
python3 deletion.py "$dest"
python3 antichain.py "$dest"
if [[ ${1:-} == --full ]]; then
    bash sample.sh "$dest" samples loose
else
    g++ -O3 -std=c++17 -Wall -Wextra -pedantic sample.cpp -o target/sample
    cp evidence/{samples,loose}.csv "$dest/"
fi
python3 summarize.py "$dest"
cargo run --release --locked -- "$dest"/*.jsonl "$dest/openings.tsv" > "$dest/verified.txt"
cat "$dest/verified.txt"
diff -ru evidence "$dest"
python3 -m unittest -v test_research
