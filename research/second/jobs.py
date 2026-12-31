"""jobs.py COMMIT     The cloud jobs of PLAN.md."""
import sys, json
N = 10
print(json.dumps([dict(name=f'second-level-{i}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features convert-study --example second_level', run=f"zcat research/second/boards.tsv.gz | awk 'NR%{N}=={i}' | timeout 10200 $BIN/second_level 8 40 4 quick trials > \"$OUT/second.tsv\"") for i in range(N)], indent=1))
