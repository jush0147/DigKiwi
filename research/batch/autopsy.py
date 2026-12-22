"""Prints the 64 jobs of the autopsy."""
import json
jobs = []
for k in range(64):
    a = 2 * k + 1
    jobs.append(dict(name=f'autopsy-{k}', commit='7403de9ba48db3b265f62805c94bf606464b3154',
        build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example autopsy',
        run=f'sed -n "{a},{a + 1}p" research/autopsy/seeds.txt | "$BIN/autopsy" "$NET" research/v2_leaf_eval/v2_eval_full.txt 270 0.3 64 20 4 > "$OUT/autopsy-{k}.csv"; test "$(grep -c end "$OUT/autopsy-{k}.csv")" -eq 2'))
print(json.dumps(jobs, indent=1))
