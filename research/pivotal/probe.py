"""Blind fork diagnostics. A public-observation pass, then a separate outcome pass."""
import csv
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from history import HERE, HISTORY, load
from intervene import calls, request


def measure(folder, bins, dev=False):
    source = HISTORY if dev else folder
    seeds=json.loads((source/"draw.json").read_bytes())["seeds"][:180]
    obs, rows = [], []
    with ZipFile(source/"games.zip") as z:
        for i,seed in enumerate(seeds):
            x=load(z,i,"wide")
            for k in range(3):
                j=10+35*k+(i*17+7*k)%35
                if j>=len(x):
                    raise ValueError("Missing checkpoint, keep this game and inspect the terminal")
                rows.append(dict(i=i,locked=j))
                obs.append(x[j]["observation"])
    def query(part):
        data=''.join(json.dumps(o)+'\n' for o in part).encode()
        raw=subprocess.check_output([bins/"pivotal_probe","blend","pivot"], input=data)
        return list(map(json.loads,raw.splitlines()))
    with ThreadPoolExecutor(4) as pool:
        parts=list(pool.map(query,[obs[i::4] for i in range(4)]))
    jobs=[]
    with ZipFile(source/"games.zip") as z:
        for t,r in enumerate(rows):
            i,j=r["i"],r["locked"]
            x=load(z,i,"wide")
            p=parts[t%4][t//4]
            b,v=p["blend"],p["pivot"]
            stage,gap6,joint6,dis6,_,_,_,delta=v["work"]
            _,_,_,_,gap,joint,disagree,_=b["work"]
            base=b["decision"]["inputs"]
            action=v["decision"]["inputs"]
            other=b["other"]
            options=[base]
            if other is not None and other!=base:
                options.append(other)
            if action not in options:
                options.append(action)
            r.update(stage=stage,gap6=gap6,joint6=joint6,dis6=dis6,gap=gap,joint=joint,
                     disagree=disagree,delta=delta,alt=int(other is not None and other!=base),
                     changed=int(base!=action),index=options.index(action), wide_equal=int(
                         base==x[j]["decision"]["inputs"]))
            jobs.append(request(seeds[i],x,j,options))
    outcomes=calls(bins/"pivotal_replay",jobs)
    for r, scores in zip(rows,outcomes,strict=True):
        assert all(len(s)==12 for s in scores)
        for k in (1,6,12):
            r[f"base{k}"]=scores[0][k-1]
            r[f"second{k}"]=scores[1][k-1] if r["alt"] else ""
            r[f"pivot{k}"]=scores[r["index"]][k-1]
    dest=folder/("development.csv" if dev else "checkpoints.csv")
    with dest.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__=="__main__":
    measure(Path(sys.argv[1]),Path(sys.argv[2]),"--dev" in sys.argv)
