"""Test games for the give-up rule of the console. Usage: giveup.py COMMIT > jobs.json"""
import json, sys
def job(k):
    return dict(name=f'giveup-{k}', commit=sys.argv[1], build='cargo build --locked --release -p blockfish --features convert-study,block-stacker --example give_up',
                run=f'"$BIN/give_up" {150 * k} 150 4 159 161 167 170 172 175 < research/give_up/test-seeds.txt > "$OUT/games.csv"; test $(wc -l < "$OUT/games.csv") = 150')
print(json.dumps([job(k) for k in range(20)], indent=1))
