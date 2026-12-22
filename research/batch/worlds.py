"""Jobs for research/worlds. Prints jobs.json."""
import json
sha, J = '543e8384c779d9fdd7054cca9c57b713ab6955f9', []
def add(k, a, b, name):
    J.append(dict(name=name, commit=sha, build='cargo build --locked --release -p blockfish --features exit-study --example probe',
        run=f'export WORLDS={k}; sed -n "{a},{b}p" research/worlds/seeds.txt | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/probe" "$NET" 0 5 10 32 20 1 > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/{k}-{a}.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/{k}-{a}.csv")" -eq {b - a + 1}'))
for i in range(2): add(1, 500 * i + 1, 500 * i + 500, f'worlds-12-{i}')
for i in range(5): add(4, 200 * i + 1, 200 * i + 200, f'worlds-48-{i}')
for i in range(8): add(16, 50 * i + 1, 50 * i + 50, f'worlds-192-{i}')
print(json.dumps(J, indent=1, ensure_ascii=False))
