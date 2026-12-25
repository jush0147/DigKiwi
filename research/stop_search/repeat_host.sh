#!/usr/bin/env bash
# Rebuild via build.sh and build_last.sh before invoking with that output path.
set -euo pipefail
J=research/stop_search
W=${1:?build directory}
D=$(mktemp -d)
echo "Replays in $D"
for group in blind last; do
  mkdir "$D/$group"
  cp "$J/$group/draw.json" "$D/$group/"
  if [[ $group == blind ]]; then
    python3 "$J/register.py" repeat "$D/$group" "$W/build/release/digkiwi-play" "$W/solve"
  else
    python3 "$J/last_study.py" repeat "$D/$group" "$W"
  fi
  python3 - "$J/$group" "$D/$group" <<'PY'
import sys,json,gzip
from pathlib import Path
original,replayed=map(Path,sys.argv[1:])
def rows(file):
    with gzip.open(file,'rt') as f:
        for line in f:
            r=json.loads(line)
            r.pop('wall_us',None)
            yield r
seeds=json.loads((original/'draw.json').read_bytes())['seeds']
for i in range(len(seeds)):
    name=f'{i:02}.jsonl.gz'
    for j,(a,b) in enumerate(zip(rows(original/name),rows(replayed/name),strict=True)):
        assert a==b,(name,j)
print(len(seeds),'complete traces matched excluding wall_us')
PY
done
