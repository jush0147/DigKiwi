# jobs_end.py COMMIT PREFIX > jobs.json   the same 112 seeds to the end with 36 copies, one seed and one player a job
import sys, json, hashlib
commit, prefix = sys.argv[1:3]
seeds = [int(hashlib.sha256(f"luck steady {i}".encode()).hexdigest()[:15], 16) for i in range(112)]
out = [dict(name=f"{prefix}-{who}-{i}", commit=commit, build='cargo build --locked --release -p blockfish --features convert-study,split-study --example tail_whole',
            run=f"echo {s} | timeout 10200 $BIN/tail_whole -8.370,1.8660,1.363,0.7540,0.5299 165 64:177:36 4 {who} > \"$OUT/tail.csv\"") for i, s in enumerate(seeds) for who in ('luck', 'both')]
json.dump(out, sys.stdout, indent=1)
