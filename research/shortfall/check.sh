#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
d=$(mktemp -d)
echo "Writing verification output in $d"
compare() { cmp "results/$1" "$d/$1"; }
if [[ ${1:-audit} == rebuild ]]; then
  host=${2:?supply absolute path to switch-host}
  for f in choices visible reveal relaxed panel challenge exceptions split wall delay; do
    name=$f
    if [[ $name == relaxed ]]; then name=upper; fi
    node "$f.mjs" > "$d/$name.json"
    compare "$name.json"
  done
  node barriers.mjs "$d/cycle.json" "$d/timings.json" > "$d/barriers.json"
  python3 -B -c 'import json,sys; a,b=[json.load(open(p)) for p in sys.argv[1:]]; assert a["n"]==b["n"] and a["excluded"]==b["excluded"]' benchmark.json "$d/timings.json"
  compare cycle.json
  compare barriers.json
  node commute.mjs "$host" > "$d/commute.json"
  compare commute.json
elif [[ ${1:-audit} == audit ]]; then
  cp results/*.json "$d/"
else
  echo 'Usage: bash check.sh [audit | rebuild /path/to/switch-host]' >&2
  exit 2
fi
for f in cover order structure; do
  python3 -B "$f.py" "$d" > "$d/$f.json"
  compare "$f.json"
done
python3 -B verify.py "$d"
compare games.csv
python3 -B analyze.py "$d" > "$d/stats.json"
compare stats.json
python3 -B handoff.py > "$d/handoff.json"
compare handoff.json
python3 -B checks.py "$d"
python3 -B figure.py "$d" > "$d/evidence.svg"
for f in results/*; do compare "$(basename "$f")"; done
echo 'Verified'
