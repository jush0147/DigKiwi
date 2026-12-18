"""Diagnostics. Only public observations cross the predictor and decision boundaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "pivotal"))
from exchange import log_odds

SCORE = json.loads((HERE.parent/"pivotal/exchange.json").read_bytes())
HOT = HERE.parent/"paired_diagnostics/results"
TIMES = (100,110,120)


def calls(binary, data, *args):
    def batch(rows):
        raw = ''.join(json.dumps(r)+'\n' for r in rows)
        lines = subprocess.check_output([binary, *args], input=raw, text=True).splitlines()
        assert len(lines)==len(rows)
        return list(map(json.loads,lines))
    with ThreadPoolExecutor(4) as pool:
        groups = list(pool.map(batch,[data[i::4] for i in range(4)]))
    return [groups[i%4][i//4] for i in range(len(data))]


def examples(folder,dev):
    if dev:
        with (HOT/"forks.csv").open() as f:
            summary={(r["seed"],r["source"],r["continuation"]):r for r in csv.DictReader(f)}
        with gzip.open(HOT/"replays.jsonl.gz") as f:
            for i, row in enumerate(map(json.loads,f)):
                for s in row["suffixes"][:4]:
                    seed,src=row["seed"],row["prefix"]["arm"]
                    outcome=summary[seed,src,s["arm"]]
                    yield i,seed,s["arm"],row["prefix"]["moves"]+s["moves"],int(outcome["d"]),int(outcome["gate"]),s["status"]=="finish" and s["pieces"]<=175
    else:
        seeds=json.loads((folder/"draw.json").read_bytes())["seeds"]
        with (folder/"paired.csv").open() as f:
            results={int(r["i"]):r for r in csv.DictReader(f) if r["arm"]=="pivot"}
        with ZipFile(folder/"games.zip") as z:
            for i,seed in enumerate(seeds):
                r=results[i]
                x=list(map(json.loads,gzip.decompress(z.read(f"{i:03}-pivot.jsonl.gz")).splitlines()))[:-1]
                for t in x:
                    t["keys"]=t["decision"].get("inputs",[])
                yield i,seed,"pivot",x,int(r["digs"]),int(r["gate"]),bool(int(r["finish175"]))


def save(rows,path):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(bins,folder,dev):
    meta,obs,ids,states=[],[],[],[]
    for i,seed,arm,turns,d,gate,win in examples(folder,dev):
        for t in TIMES:
            if t>=len(turns) or not turns[t]["keys"]:
                continue
            o=turns[t]["observation"]
            assert o["locked"]==t
            if arm=="pivot":
                ids.append(len(obs))
                states.append((turns[t]["keys"], [m["keys"] for m in turns[:t]]))
            obs.append(o)
            future=next((k["observation"]["remaining"] for k in turns[t+14:t+15]),None)
            meta.append(dict(i=i,seed=seed,arm=arm,t=t,c=100-o["remaining"],d=d,gate=gate,
                             win=int(win),gain14=o["remaining"]-future if future is not None else "",
                             exchange=round(log_odds(o,SCORE),7)))
    for r,v in zip(meta,calls(bins/"reach_features",obs,"score"),strict=True):
        # Missing features retain a neutral, constant future value.
        old,m,h=v if v is not None else [0,7500,7800]
        r.update(encoded=int(v is not None),frontier=old,mean=m,moment=h,mix=(m+h)/2)
    save(meta,folder/"positions.csv")
    decisions=calls(bins/"pivotal_probe",[obs[k] for k in ids],"reach")
    jobs=[]
    rows=[]
    for k,state,p in zip(ids,states,decisions,strict=True):
        base,prefix=state
        p=p["reach"]
        r=meta[k]
        candidate=p["decision"]["inputs"] if p["decision"]["action"]=="play" else base
        changed=base!=candidate
        rows.append(dict(i=r["i"],seed=r["seed"],t=r["t"],c=r["c"],alive=int(r["gate"]>r["t"]),
                         stage=p["work"][0],changed=int(changed),us=p["us"],
                         **{f'w{i}':v for i,v in enumerate(p["work"][1:],1)}))
        if changed:
            jobs.append(dict(seed=r["seed"],observed=obs[k],prefix=prefix,actions=[base,candidate]))
    save(rows,folder/"decisions.csv")
    (folder/"jobs.jsonl.gz").write_bytes(gzip.compress(
        ''.join(json.dumps(j,separators=(',',':'))+'\n' for j in jobs).encode(),mtime=0))
    print(len(obs),"checkpoints",len(rows),"Pivot decisions",len(jobs),"changes")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bins",type=Path)
    p.add_argument("folder",type=Path)
    p.add_argument("--dev",action="store_true")
    run(**vars(p.parse_args()))
