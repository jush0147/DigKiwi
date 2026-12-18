"""Hold the simulator and subsequent 11 Kite decisions fixed as a policy, not as moves."""
import csv
import json
from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
from zipfile import ZipFile
from history import HERE, HISTORY, load


def calls(binary, jobs):
    def run(group):
        data = ''.join(json.dumps(job)+'\n' for job in group).encode()
        return list(map(json.loads,subprocess.check_output([binary],input=data).splitlines()))
    with ThreadPoolExecutor(4) as pool:
        parts = list(pool.map(run,[jobs[i::4] for i in range(4)]))
    return [parts[i%4][i//4] for i in range(len(jobs))]


def request(seed, turns, j, actions):
    return dict(seed=seed, prefix=[t["decision"]["inputs"] for t in turns[:j]],
                observed=turns[j]["observation"], actions=actions)


def main(binary):
    seeds=json.loads((HISTORY / "draw.json").read_bytes())["seeds"]
    with (HERE / "results/divergences.csv").open() as f:
        rows=list(csv.DictReader(f))
    jobs=[]
    with ZipFile(HISTORY / "games.zip") as z:
        for r in rows:
            i,j=int(r["i"]),int(r["locked"])
            x,y=[load(z,i,r[k]) for k in ("arm","reference")]
            jobs.append(request(seeds[i],x,j,[t[j]["decision"]["inputs"] for t in (x,y)]))
    scores=calls(binary,jobs)
    for r, (a,b) in zip(rows,scores,strict=True):
        assert len(a)==len(b)==12 and int(r["gain1"])==a[0]-b[0]
        for t in (1,6,12):
            r[f"a{t}"]=a[t-1]
            r[f"b{t}"]=b[t-1]
    with (HERE / "results/forced.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__=="__main__":
    main(sys.argv[1])
