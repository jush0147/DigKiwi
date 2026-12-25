#!/usr/bin/env bash
# Run from the repository root. Full mode expects the pinned reconstructor.
set -euo pipefail
N=research/reveal_order
W=$(mktemp -d)
echo "Output in $W"
build() {
  g++ -std=c++20 -O3 -march=native -Wall -Wextra "$1.cpp" -o "$W/${1##*/}"
}
build research/attainable/matrix
case "${1-}" in
  --tables) cp "$N"/results/*.gz "$W/" ;;
  '') build "$N/prefix"
      build "$N/reachable"
      python3 "$N/sample.py" "$W/prefix" "$W"
      python3 "$N/physical.py" "$W/reachable" "$W" ;;
  *) exit 2 ;;
esac
python3 "$N/scores.py" "$W"
python3 "$N/bounds.py" "$W"
python3 "$N/audit.py" "$W/matrix" "$W"
if [[ $# == 0 ]]; then
  python3 "$N/verify.py" "$W"
fi
for path in "$N"/results/*; do
  name=${path##*/}
  if [[ "$name" == *.gz ]]; then
    cmp <(gzip -dc "$path") <(gzip -dc "$W/$name")
  elif [[ "$name" != verified.json || $# == 0 ]]; then
    cmp "$path" "$W/$name"
  fi
done
echo 'All requested artifacts match.'
