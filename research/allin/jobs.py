# jobs.py COMMIT JOBS SEEDS_PER_JOB ARGUMENTS   entries for jobs.json: every seed played by V2 Wide 48 Net and with ARGUMENTS on top
import sys, json
commit, jobs, per, args = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
out = []
for j in range(jobs):
    seeds = f"python3 -c \"import hashlib; [print(int(hashlib.sha256(f'all in 1 {{i}}'.encode()).hexdigest()[:15], 16)) for i in range({j * per}, {(j + 1) * per})]\" > /tmp/seeds"
    play = "export P=\"$BIN/../digkiwi-play --strategy wide_v2 --samples 4 --leaf\"; export MORE=\"" + args + "\"; " \
        "timeout 10200 xargs -P 4 -I @ sh -c 'a=$($P --seed @ | tail -1); b=$($P $MORE --seed @ | tail -1); echo \"$a|$b\"' < /tmp/seeds | " \
        "sed -E 's/.*\"pieces\":([0-9]+),\"seed\":\"([0-9]+)\".*\\|.*\"pieces\":([0-9]+).*/\\2 \\1 \\3/' > \"$OUT/games.txt\"; wc -l \"$OUT/games.txt\"; tail -3 \"$OUT/games.txt\""
    out.append(dict(name=f"all-in-{j}", commit=commit, build='cargo build --locked --release -p blockfish --features convert-study,block-stacker --bin digkiwi-play', run=seeds + "; " + play))
json.dump(out, sys.stdout, indent=1)
