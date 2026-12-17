"""Locked independent finite 9L pairs: one case per opening, no tuning."""
import concurrent.futures
import hashlib
import resource
from run import bin_dir, csv, gzip, json, out, repo, run, subprocess

def baseline(i):
    seed = int.from_bytes(hashlib.sha256(f"DigKiwi/window-duel/v1/{i}".encode()).digest()[:8],"big")
    cmd = ["prlimit","--cpu=180:180","--",bin_dir/"astra_9l",str(seed),"9",str(i),"formal","base"]
    # Separate worker process for each baseline, so child CPU is attributable.
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    data = subprocess.check_output(cmd,cwd=repo)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu = after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    subprocess.run([bin_dir/"astra_9l","--replay"],input=data,cwd=repo,check=True)
    path=out/f"baseline/{i}.jsonl.gz"
    path.write_bytes(gzip.compress(data,mtime=0))
    return run((path,i,f"fresh-{i}",cpu))

if __name__=="__main__":
    (out/"baseline").mkdir(exist_ok=True)
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(baseline,range(4)))
    with (out/"fresh.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
