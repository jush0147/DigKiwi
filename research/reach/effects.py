"""Independent 20-lock consequences after swapping only the first action."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path
import sys

import numpy as np
from probe import calls, examples, save, TIMES, HERE

sys.path.append(str(HERE.parent/"cpu_slack"))
from gate import impossible, low


def paired_auc(rows, target):
    valid = [r for r in rows if target(r) is not None]
    y = np.array([target(r) for r in valid], dtype=bool)
    g = np.array([r["seed"] for r in valid])
    c = np.array([int(r["c"]) for r in valid])
    left,right = np.where(y[:,None] & ~y[None,:] & (g[:,None]!=g[None,:]) & (c[:,None]==c[None,:]))
    results = dict(positive=int(y.sum()),n=len(y),pairs=len(left))
    for name in ("exchange","frontier","mean","moment","mix"):
        score = np.array([float(r[name]) for r in valid])
        delta = score[left]-score[right]
        results[name] = float(((delta>0)+.5*(delta==0)).mean()) if len(left) else None
    return results


def stats(folder):
    with (folder/"positions.csv").open() as f:
        records=list(csv.DictReader(f))
    tasks={"ge90":lambda r:int(r["d"])>=90,"le175":lambda r:bool(int(r["win"])),
           "gate140":lambda r:int(r["gate"])>140,
           "pace":lambda r:int(r["gain14"])>=9 if r["gain14"] else None}
    return {str(t):{k:paired_auc([r for r in records if int(r["t"])==t],v)
                    for k,v in tasks.items()} for t in TIMES}


def outcome(job,r,safe):
    gate=161
    for m in r["path"]:
        o=m["observation"]
        safe &= low(o)
        if m["upper"]<o["remaining"] or (safe and impossible(o,m["upper"])):
            gate=o["locked"]
            break
    if r["topout"] or (len(r["path"])<20 and r["remaining"]>0):
        gate=min(gate,job["observed"]["locked"]+len(r["path"])+1)
    return dict(gain=job["observed"]["remaining"]-r["remaining"],gate=gate,
                survived=int(gate>job["observed"]["locked"]+20),
                fail=int(r["topout"] or (len(r["path"])<20 and r["remaining"]>0)))


def run(folder,dev,binary):
    with (folder/"decisions.csv").open() as f:
        rows=list(csv.DictReader(f))
    changes=[r for r in rows if int(r["changed"])]
    jobs=list(map(json.loads,gzip.open(folder/"jobs.jsonl.gz")))
    output=folder/"consequences.jsonl.gz"
    if binary:
        matched=calls(binary,jobs)
        output.write_bytes(gzip.compress(''.join(json.dumps(case,separators=(',',':'))+'\n'
                              for case in matched).encode(),mtime=0))
    histories={}
    for i,seed,arm,turns,*_ in examples(folder,dev):
        if arm=="pivot":
            for t in TIMES:
                histories[i,t]=all(low(x["observation"]) for x in turns[:t+1])
    pairs=[]
    for r,j,(a,b) in zip(changes,jobs,map(json.loads,gzip.open(output)),strict=True):
        t=int(r["t"])
        assert j["seed"]==r["seed"] and j["observed"]["locked"]==t
        flag=histories[int(r["i"]),t]
        u,v=outcome(j,a,flag),outcome(j,b,flag)
        pairs.append(dict(i=r["i"],seed=r["seed"],t=t,alive=int(r["alive"]),
                          forecast=(int(r["w1"])+int(r["w2"]))/2000,
                          delta=v["gain"]-u["gain"],**{"base_"+k:x for k,x in u.items()},
                          **{"new_"+k:x for k,x in v.items()}))
    if pairs:
        save(pairs,folder/"matched.csv")
    results = dict(auc_equal_progress=stats(folder),stages=Counter(r["stage"] for r in rows))
    for name,group in [("all",rows),("alive",[r for r in rows if int(r["alive"])])]:
        part=[r for r in pairs if name=="all" or r["alive"]]
        if not group:
            continue
        d=np.array([r["delta"] for r in part])
        origins={s:i for i,s in enumerate(sorted({r["seed"] for r in group}))}
        n=len(origins)
        weights=np.random.default_rng(839).multinomial(n,np.full(n,1/n),size=10000)
        count=np.bincount([origins[r["seed"]] for r in group],minlength=n)
        totals=np.bincount([origins[r["seed"]] for r in part],weights=d,minlength=n)
        reps=(weights@totals)/(weights@count)
        rec=dict(n=len(group),seeds=n,changed=len(part),better=int(sum(d>0)),worse=int(sum(d<0)),
                 tie=int(sum(d==0)),net=int(d.sum()),effect=float(d.sum()/len(group)),
                 ci95=np.quantile(reps,[.025,.975]).tolist())
        for label,fn in [("pace",lambda r,a:r[a+"_gain"]>=13),
                         ("survival",lambda r,a:r[a+"_survived"]==1)]:
            rec[label]=dict(saved=sum(fn(r,"new") and not fn(r,"base") for r in part),
                            lost=sum(fn(r,"base") and not fn(r,"new") for r in part))
        results[name]=rec
        print(name,rec)
    (folder/"effects.json").write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--dev",action="store_true")
    p.add_argument("--binary",type=Path)
    run(**vars(p.parse_args()))
