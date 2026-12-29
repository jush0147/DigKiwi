"""How much a better first lock could gain near the end (research/reach of research/opus/goal). Usage: ending.py COMMIT BASE > jobs.json"""
import json, sys
C, base = sys.argv[1:3]; N = 40
print(json.dumps([dict(name=f'reach-end-{k}', commit=C, build='cargo build --locked --release -p blockfish --features "convert-study split-study" --example reach',
    run=f"mkdir -p t; seq {k * N} {k * N + N - 1} | timeout 9600 xargs -P4 -I{{}} sh -c '$BIN/reach {base} {{}} $(({{}}+1)) 128 4 0.6 16:26 12:19 9:14 > t/{{}}.csv' || true; cat t/*.csv > \"$OUT/reach.csv\"; wc -l \"$OUT/reach.csv\"") for k in range(14)], indent=1))
