"""Jobs that write lessons from the board itself (`limit NET teach`), 20 jobs of four threads.
Usage: lessons.py COMMIT NAME DENSE BOARDS SEED   DENSE is the teacher's net.bin under results/, on the round-one tables.
BOARDS is per thread and part; every job writes parts until 150 minutes are over."""
import json, sys
commit, name, dense, boards, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
assert len(commit) == 40
R = '../batch/research/batch/results'
J = []
for k in range(20):
    run = (f'gunzip -c {R}/nets-self/small.bin.gz > small.bin; cp {R}/{dense} dense.bin; sha256sum small.bin dense.bin > "$OUT/nets.txt"; '
           f'head -c "$(stat -c %s small.bin)" /dev/zero > zero.bin; end=$(( $(date +%s) + 9000 )); i=0; '
           f'while [ "$(date +%s)" -lt $end ]; do for t in 1 2 3 4; do echo $(( {seed + k * 1000} + i * 4 + t )); done | '
           f'"$BIN/limit" small.bin+dense.bin teach zero.bin "$DATA/part-{k}-$i.log" {boards} 16 4 0.7; i=$((i+1)); done; '
           f'ls -l "$DATA" > "$OUT/log.txt"')
    J.append(dict(name=f'{name}-{k}', commit=commit, run=run,
        build='cargo build --locked --release -p blockfish --features exit-study,v2-eval-study --example limit'))
json.dump(J, open('research/batch/jobs.json', 'w'), indent=1)
print([j['name'] for j in J], J[0]['run'])
