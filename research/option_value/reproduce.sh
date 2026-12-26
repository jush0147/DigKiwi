#!/usr/bin/env bash
# Bash at repo root with the pinned replay reconstructor on PYTHONPATH.
set -euo pipefail
Y=research/option_value
D=$(mktemp -d)
echo "Reproduction files at $D"
mkdir -p "$D"/{development,results,diagnostic}
if [[ ${1:-} == --regenerate ]]; then
  bash "$Y/build.sh" "$D"
  bash "$Y/build_follow.sh" "$D"
  cp "$Y/results/draw.json" "$D/results/"
  python3 "$Y/study_run.py" repeat "$D" "$D/results"
  python3 - "$Y/results" "$D/results" <<'PY'
from pathlib import Path
import json,gzip,sys
s,d=map(Path,sys.argv[1:])
def load(folder,name):
    with gzip.open(folder/name,'rt') as f:
        for row in f:
            x=json.loads(row)
            if isinstance(x,dict):x.pop('wall_us',None)
            yield x
for i in range(64):
    for ext in ('jsonl.gz','json.gz'):
        name=f'{i:02}.{ext}'
        assert list(load(s,name))==list(load(d,name)),name
print('All 64 baseline tapes, interventions and probes matched except wall times.')
PY
else
  cp "$Y"/results/{draw.json,[0-9]*.gz} "$D/results/"
  cp "$Y"/diagnostic/*.gz "$D/diagnostic/"
  python3 -c 'import sys;sys.path.insert(0,"research/option_value");import panel;panel.compile_table(panel.Path(sys.argv[1]))' "$D"
fi
python3 "$Y/panel.py" "$D/development"
python3 "$Y/develop.py" "$D/development"
python3 "$Y/paired_stats.py" "$D/results" "$D/results"
python3 "$Y/audit.py" "$D/results" "$D" "$D/results"
python3 "$Y/frontier.py" "$D" "$D/diagnostic" "$D"
python3 "$Y/ties.py" "$D/results" "$D/diagnostic"
if [[ ${1:-} == --regenerate ]]; then
  python3 "$Y/follow.py" run "$D/results" "$D/diagnostic" "$D"
  for f in "$Y"/diagnostic/*.gz; do
    cmp <(gzip -cd "$f") <(gzip -cd "$D/diagnostic/${f##*/}")
  done
fi
python3 "$Y/follow.py" combine "$D/results" "$D/diagnostic"
python3 "$Y/curve.py" "$D/results" "$D/diagnostic"
cmp "$Y/diagnostic/curve.svg" "$D/diagnostic/curve.svg"
python3 "$Y/exit_probe.py" "$D/results" "$D/diagnostic"
python3 "$Y/visibility.py" "$D/results" "$D/diagnostic"
for f in "$Y"/{development,results,diagnostic}/*.{csv,json}; do
  cmp "$f" "$D/${f#$Y/}"
done
for f in development/masks.gz results/proofs.gz; do
  cmp <(gzip -cd "$Y/$f") <(gzip -cd "$D/$f")
done
echo "All tables and proof records agree."
