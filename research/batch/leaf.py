"""Jobs for research/leaf. Prints jobs.json."""
import json
J = []
def add(name, times, k, size):
    a, b = k * size + 1, k * size + size
    J.append(dict(name=f'leaf-{name}-{k}', commit='81aa7adb1a8023dce117c69807f0e9bd145235e7', build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example leaf',
        run=f'sed -n "{a},{b}p" research/leaf/seeds.txt | xargs -P 4 -I{{}} sh -c \'echo {{}} | "$BIN/leaf" "$NET" research/v2_leaf_eval/v2_eval_full.txt {times} {"plain" if name == "more" else name} > "$OUT/{{}}.one"\'; cat "$OUT"/*.one > "$OUT/{name}-{k}.csv"; rm "$OUT"/*.one; test "$(wc -l < "$OUT/{name}-{k}.csv")" -eq {size}'))
for k in range(20): add('narrow', 4, k, 150)
for k in range(20): add('more', 12, k, 150)
for k in range(15): add('residual', 4, k, 200)
for k in range(12): add('plain', 4, k, 250)
print(json.dumps(J, indent=1, ensure_ascii=False))
