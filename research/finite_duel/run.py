"""Independent policy versus frozen, replay-checked BC-4 on identical finite states."""
import concurrent.futures
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
repo = out.parents[1]
bin_dir = Path(sys.argv[1]).resolve()
width = int(sys.argv[2]) if len(sys.argv)>2 else 96
assert width in (96, 960)
raw = out / ("raw" if width==96 else "wide")
raw.mkdir(exist_ok=True)

def records(f):
    return list(map(json.loads, gzip.decompress(f.read_bytes()).splitlines()))

def run(task):
    source, prefix, name, base_cpu = task
    rows = records(source)
    data = gzip.decompress(source.read_bytes())
    result = subprocess.run(["prlimit","--cpu=45:45","--",bin_dir/"finite_duel",str(prefix),str(width)],
                            input=data, stdout=subprocess.PIPE, check=True, cwd=repo)
    (raw/f"{name}.jsonl.gz").write_bytes(gzip.compress(result.stdout,mtime=0))
    trial = list(map(json.loads,result.stdout.splitlines()))
    end = trial[-1]
    if end["status"] in ("finish", "cap"):
        subprocess.run([bin_dir/"astra_9l","--replay" if end["status"]=="finish" else "--replay-cap"],input=result.stdout,check=True,cwd=repo)
    return dict(case=name, source=str(source.relative_to(repo)), turn=prefix, g=rows[prefix+1]["g"],
                baseline=len(rows)-2-prefix, challenger=end["pieces"], status=end["status"],
                cpu_s=end["policy_cpu_us"]/1e6, baseline_cpu_s=base_cpu,
                nodes=sum(t.get("nodes",0) for t in trial[1:-1]))

if __name__ == "__main__":
    tasks=[]
    with (repo/"research/astra_9l/formal-debt.csv").open() as f:
        for row in csv.DictReader(f):
            if row["arm"]=="base":
                i=int(row["index"])
                src=repo/f"research/astra_9l/raw/formal-debt-{i:02d}-base.jsonl.gz"
                tasks.append((src,int(row["prefix"]),f"9L-{i}",row["cpu_s"]))
    for i in range(8):
        src=repo/f"research/zero_local/raw/{i}-A.jsonl.gz"
        rows=records(src)
        for g in range(1,9):
            finite=next((t for t in rows[1:-1] if t["remaining"]==t["g"]==g),None)
            if finite is None: continue
            turn=finite["turn"]
            cpu=sum(s[1] for r in rows[turn+1:-1] for s in r["profile"]["stages"])/1e6
            tasks.append((src,turn,f"tail-{i}-{g}",cpu))
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        results=list(pool.map(run,tasks))
    with (out/("games.csv" if width==96 else "wide.csv")).open("w") as f:
        w=csv.DictWriter(f,fieldnames=results[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(results)
