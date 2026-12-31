# jobs.py COMMIT KEEP PREFIX SEEDS_PER_JOB >> jobs.json entries
import sys, json, hashlib
commit, keep, prefix, per = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
seeds = [int(hashlib.sha256(f"luck steady {i}".encode()).hexdigest()[:15], 16) for i in range(112)]
out = []
for j in range(0, 112, per):
    run = "printf '%s\\n' " + " ".join(map(str, seeds[j:j + per])) + f" | timeout 10200 $BIN/tail_whole -8.370,1.8660,1.363,0.7540,0.5299 165 64:177:{keep} 4 luck both > \"$OUT/tail.csv\""
    out.append(dict(name=f"{prefix}-{j // per}", commit=commit, build='cargo build --locked --release -p blockfish --features convert-study,split-study --example tail_whole', run=run))
json.dump(out, sys.stdout, indent=1)
