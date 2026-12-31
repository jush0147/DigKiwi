"""jobs_all.py COMMIT     The cloud jobs that play every lock on (PLAN.md, second part)."""
import sys, json
N = 45
print(json.dumps([dict(name=f'strong-room-{i}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features convert-study --example second_level', run=f"zcat research/second/boards-all.tsv.gz | awk 'NR%{N}=={i}' | ALL=1 SALT=1 timeout 10200 $BIN/second_level 8 48 4 quick trials > \"$OUT/second.tsv\"") for i in range(N)], indent=1))
