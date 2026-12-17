"""Set likelihood for replayed joins, retaining original value calibration."""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
import train


def loss(batch,p,backward=True):
    x,g,start,group,y,target,w,positive=batch
    score,h,r=train.output(x,g,p)
    z=-score
    peak=np.maximum.reduceat(z,start)
    ex=np.exp(z-peak[group])
    norm=np.add.reduceat(ex,start)
    # Separate logsumexp for the positive subset to avoid underflow.
    ok=np.where(positive,z,-np.inf)
    best=np.maximum.reduceat(ok,start)
    selected=np.exp(ok-best[group])
    total=np.add.reduceat(selected,start)
    err=score[y]-target
    wt=w/w.sum()
    if not backward:
        ce=peak+np.log(norm)-best-np.log(total)
        return wt@(ce+np.where(abs(err)<1,.5*err**2,abs(err)-.5))
    grad=-ex/norm[group]*wt[group]
    grad[positive]+=(selected/total[group]*wt[group])[positive]
    grad[y]+=wt*err.clip(-1,1)
    dh=np.empty_like(h)
    dh[:,0]=grad
    dh[:,1:]=grad[:,None]*p[-1,1:]/(1+abs(h[:,1:]))**2
    dp=np.zeros_like(p)
    dp[:-1]=x.T@dh
    dp[-1,1:]=grad@r
    return dp


def checks(b):
    rng=np.random.default_rng(1241)
    p=rng.normal(0,.03,(2049,16))
    single=np.zeros_like(b[-1])
    single[b[4]]=True
    np.testing.assert_allclose(loss((*b[:-1],single),p),train.objective(b[:-1],p),atol=1e-10)
    assert b[-1].sum()>single.sum()
    grad=loss(b,p)
    errors=[]
    for _ in range(16):
        d=rng.normal(size=p.shape)
        d/=np.linalg.norm(d)
        eps=1e-5
        est=(loss(b,p+eps*d,False)-loss(b,p-eps*d,False))/(2*eps)
        errors.append(abs(est-np.sum(d*grad)))
    assert max(errors)<1e-7
    return max(errors)


def main():
    clock=time.process_time()
    data=train.data(train.routes())
    x,g,start,y,target,w,idx,payload=data
    labels={}
    for r in map(json.loads,gzip.open(here.parent/"joins/witnesses.jsonl.gz")):
        j=r["index"]
        assert start[j]+r["chosen"]==y[j] and start[j+1]-start[j]==r["count"]
        labels[j]=[v["id"] for v in r["alts"]]
    assert len(labels)==757
    def batch(data,indices):
        b=train.batch(data,indices)
        mask=np.zeros(len(b[1]),bool)
        mask[b[4]]=True
        for k,j in enumerate(indices):
            for a in labels.get(j,()):
                mask[b[2][k]+a]=True
        return (*b,mask)
    err=checks(batch(data,np.arange(64)))
    p,_=train.fit(data,np.arange(len(idx)),[],8,training_batch=batch,gradient=loss)
    assert np.isfinite(p).all()
    dest=here/"set.json"
    dest.write_text(json.dumps(dict(embeddings=p[:-1].tolist(),head=p[-1].tolist()),separators=(",",":"))+"\n")
    info=dict(seed=train.seed,epochs=8,gradient_error=err)
    prior=json.loads((here.parent/"joins/fit.json").read_text())
    for arm,path in [("original",here.parent/"nine.json"),("joined",here.parent/"joins/joined.json"),("set",dest)]:
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        if arm!="set":
            assert digest==prior[arm]["sha256"]
        raw=subprocess.check_output([train.binary,"--nine-features",path],input=b"\n".join(payload[j] for j in labels))
        scores=train.output(x,g,p)[0] if arm=="set" else None
        mass,mae,hit,gaps=[],[],[],[]
        for j,(chosen,opts) in zip(labels,map(json.loads,raw.splitlines()),strict=True):
            s=np.array([o[2] for o in opts])
            if scores is not None:
                np.testing.assert_allclose(s,scores[start[j]:start[j+1]],atol=.0001,rtol=0)
            prob=np.exp(s.min()-s)
            ids=[chosen,*labels[j]]
            mass.append(prob[ids].sum()/prob.sum())
            hit.append(s[ids].min()==s.min())
            mae.append(abs(s[chosen]-target[j]))
            gaps.extend(abs(s[labels[j]]-s[chosen]))
        info[arm]=dict(sha256=digest,mass=float(np.mean(mass)),hit=int(sum(hit)),
                       demo_mae=float(np.mean(mae)),gap=float(np.mean(gaps)))
    info["python_cpu_s"]=time.process_time()-clock
    print(info)
    (here/"fit.json").write_text(json.dumps(info,indent=2)+"\n")


if __name__=="__main__":
    main()
