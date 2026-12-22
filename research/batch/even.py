"""Jobs for research/even. Prints jobs.json."""
import json
J = []
def add(name, env, k, size):
    a, b = k * size + 1, k * size + size
    J.append(dict(name=f'even-{name}-{k}', commit='e1b7cba645769a8a6ab0759c1cf9062f083b3436', build='cargo build --locked --release -p blockfish --features exit-study --example probe',
        run=f'export {env}; sed -n "{a},{b}p" research/even/seeds.txt | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/probe" "$NET" 0 5 10 32 20 1 > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/{name}-{k}.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/{name}-{k}.csv")" -eq {size}'))
for k in range(16): add('more', 'WORLDS=4', k, 250)
for k in range(8): add('plain', 'EVEN=0', k, 500)
for k in range(8): add('even', 'EVEN=1', k, 500)
print(json.dumps(J, indent=1, ensure_ascii=False))
