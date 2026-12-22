"""Prints the 32 jobs of the price test."""
import json
jobs = []
for w, first in (('wide', 1), ('own', 65)):
    for k in range(16):
        a = first + 4 * k
        jobs.append(dict(name=f'price-{w}-{k}', commit='49833971572c74b0db1f63511280ce21d9ab64aa',
            build='cargo build --locked --release -p blockfish --features exit-study --example price',
            run=f"sed -n \"{a},{a + 3}p\" research/price/seeds.txt | xargs -P 4 -I{{}} sh -c 'echo {{}} | \"$BIN/price\" \"$NET\" {w} 270 64 10 5 32 32 12 > \"$OUT/{{}}.one\"'; cat \"$OUT\"/*.one > \"$OUT/{w}-{k}.csv\"; rm \"$OUT\"/*.one; test \"$(grep -c end \"$OUT/{w}-{k}.csv\")\" -eq 4"))
print(json.dumps(jobs, indent=1))
