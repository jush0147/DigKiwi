"""Supplement the frozen metrics with whole-seed intervals and reconvergence."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

import numpy as np

from effects import paired_auc


def interval(rows, event):
    src,idx=np.unique([r["seed"] for r in rows],return_inverse=True)
    n=len(src)
    label=np.array([event(r) for r in rows],dtype=bool)
    c=np.array([int(r["c"]) for r in rows])
    a,b=np.where(label[:,None] & ~label[None,:] & (c[:,None]==c[None,:]) &
                 (idx[:,None]!=idx[None,:]))
    if not len(a):
        return None
    # Repeated occurrences of one original cannot be ranked against itself.
    w=np.random.default_rng(826).multinomial(n,np.ones(n)/n,size=10000).astype(float)
    def total(values):
        m=np.zeros((n,n))
        np.add.at(m,(idx[a],idx[b]),values)
        return ((w@m)*w).sum(1)
    denom=total(1)
    ok=denom>0
    out={"positive_seeds":len(set(idx[a])),"negative_seeds":len(set(idx[b])),
         "matched_pairs":len(a),"valid":int(ok.sum())}
    def wins(k):
        s=np.array([float(r[k]) for r in rows])
        d=s[a]-s[b]
        return (d>0)+.5*(d==0)
    mix=wins("mix")
    for key in ("mix","exchange","frontier","mean"):
        change=mix if key=="mix" else mix-wins(key)
        rep=total(change)[ok]/denom[ok]
        out["auc" if key=="mix" else "minus_"+key]=dict(
            value=float(change.mean()),ci95=np.quantile(rep,[.025,.975]).tolist() if len(rep) else None)
    return out


def supplement(folder):
    with (folder/"positions.csv").open() as f:
        rows=[r for r in csv.DictReader(f) if r["t"]=="120"]
    data={"pace":interval([r for r in rows if r["gain14"]],lambda r:int(r["gain14"])>=9),
          "gate140":interval(rows,lambda r:int(r["gate"])>140),
          "D90":interval(rows,lambda r:int(r["d"])>=90)}
    # Sensitivity check on the positions still relevant under the session rule.
    live=[r for r in rows if int(r["gate"])>120 and r["gain14"]]
    def pace(r):
        return int(r["gain14"])>=9
    data["live_pace"]={"scores":paired_auc(live,pace),"intervals":interval(live,pace)}
    reunite=Counter()
    for x,y in map(json.loads,gzip.open(folder/"consequences.jsonl.gz")):
        common=[j+1 for j,(u,v) in enumerate(zip(x["path"],y["path"]))
                if u["observation"]==v["observation"]]
        reunite[str(common[0]) if common else "none"]+=1
    data["first_identical_public_state"]=reunite
    (folder/"uncertainty.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    supplement(**vars(p.parse_args()))
