"""Expand within each original minibatch, preserving per-decision mass."""
import gzip
import hashlib
import json
import subprocess
import time
from collections import defaultdict
import numpy as np
from mine_joins import here,train


def fit():
    started=time.process_time()
    games=train.routes()
    data=train.data(games)
    x,g,start,y,target,w,idx,payload=data
    rows=list(map(json.loads,gzip.open(here/"witnesses.jsonl.gz")))
    labels={}
    original=defaultdict(set)
    observations=[]
    for j,b in enumerate(payload):
        obs=json.loads(b)["obs"]
        key=json.dumps(obs,sort_keys=True)
        original[key].add(int(y[j]-start[j]))
        observations.append(key)
    unseen=set()
    pairs=[]
    for r in rows:
        j=r["index"]
        assert start[j+1]-start[j]==r["count"] and start[j]+r["chosen"]==y[j]
        alts=[a["id"] for a in r["alts"]]
        ids=[r["chosen"],*alts]
        assert len(ids)==len(set(ids)) and min(ids)>=0 and max(ids)<r["count"]
        labels[j]=ids
        for a in alts:
            if a not in original[observations[j]]:
                unseen.add((observations[j],a))
            pairs.append((y[j],start[j]+a))
    def expanded(data,selected):
        ii,yy,denom=[],[],[]
        for j in selected:
            ids=labels.get(j,[y[j]-start[j]])
            ii.extend([j]*len(ids))
            yy.extend(ids)
            denom.extend([len(ids)]*len(ids))
        mat,g0,offset,group,_,t,weights=train.batch(data,np.array(ii))
        weights=weights/denom
        assert abs(weights.sum()-w[selected].sum())<1e-9
        return mat,g0,offset,group,offset+yy,t,weights
    params={}
    for name,fn in [("original",train.batch),("joined",expanded)]:
        p,_=train.fit(data,np.arange(len(idx)),[],8,training_batch=fn)
        raw=(json.dumps(dict(embeddings=p[:-1].tolist(),head=p[-1].tolist()),separators=(",",":"))+"\n").encode()
        if name=="original":
            assert raw==(here.parent/"nine.json").read_bytes()
        else:
            (here/"joined.json").write_bytes(raw)
        params[name]=p
    info=dict(steps=len(idx),eligible=len(idx)-len(games),rows=len(rows),witnesses=len(pairs),
              problems=len({r["problem"] for r in rows}),unique_obs=len({observations[j] for j in labels}),
              novel_obs_actions=len(unseen),seed=train.seed,epochs=8)
    a,b=np.array(pairs).T
    for name,p in params.items():
        scores=train.output(x,g,p)[0]
        gap=scores[b]-scores[a]
        path=here/"joined.json" if name=="joined" else here.parent/"nine.json"
        info[name]=dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            mean_abs_gap=float(np.mean(abs(gap))),mean_gap=float(gap.mean()),
            over_one=int(sum(abs(gap)>1)),prefer_demo=int(sum(gap>0)))
        raw=subprocess.check_output([train.binary,"--nine-features",path],
            input=b"\n".join(payload[j] for j in labels))
        for j,(k,opts) in zip(labels,map(json.loads,raw.splitlines()),strict=True):
            assert k==labels[j][0]
            np.testing.assert_allclose(scores[start[j]:start[j+1]],[o[2] for o in opts],atol=.0001,rtol=0)
    info["python_cpu_s"]=time.process_time()-started
    print(info)
    (here/"fit.json").write_text(json.dumps(info,indent=2)+"\n")


if __name__=="__main__":
    fit()
