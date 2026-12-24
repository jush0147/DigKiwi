"""What makes a hole sequence good: 1,000 hole sequences, two piece sequences each, everything known. Usage: holes.py COMMIT > jobs.json"""
import json, sys
R = 'R=$PWD/../batch/research/batch/results; gunzip -c $R/nets-self/small.bin.gz > small.bin; cp $R/see-whole-cel4/net.bin cel4.bin; '
def job(k):
    run = (R + f'for i in $(seq {100 * k} {100 * k + 99}); do echo "$((950000 + 2 * i)) $((940000 + i))"; echo "$((950001 + 2 * i)) $((940000 + i))"; done > todo; split -n r/4 todo todo.; '
           'export HOLES=1; for f in todo.??; do "$BIN/limit" small.bin+cel4.bin crossed 3000 25 < $f > "$OUT/$f.csv" & done; wait; cat "$OUT"/todo.*.csv | sort > "$OUT/holes.csv"; rm "$OUT"/todo.*; test $(wc -l < "$OUT/holes.csv") = 200')
    return dict(name=f'holes-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features exit-study --example limit', run=run)
print(json.dumps([job(k) for k in range(10)], indent=1))
