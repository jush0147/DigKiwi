"""Train cost-difference heads and lock the independent opening decisions."""
from statistics import mean
import numpy as np
from probe import DATA, ex, load, probe, sys, json
from pool9 import compact

MODELS={"gap":1,"structure":5,"hold":6}


def features(q):
    f=np.array(q["frontier"],float)
    assert f.shape==(3,5)
    f[:,1:]=np.log1p(f[:,1:])
    ratings=np.array([c["rating"] for c in q["candidates"]])
    gap=ratings[1:]-ratings[0]
    assert (gap>=0).all()
    return np.column_stack([np.log1p(gap),f[1:]-f[0]])


def dataset(tag):
    rows=load(tag)
    geom=probe(rows,tag,"audit")
    x=np.stack([features(q) for q in geom])
    y=np.array([[c["average"] for c in compact(r,tag)["candidates"][1:]] for r in rows])
    return rows,x,y


def train(x,y,n):
    x=x[:,:,:n].reshape(-1,n)
    y=y.clip(-5,5).flatten()
    mu=x.mean(0)
    sd=x.std(0).clip(.1)
    z=(x-mu)/sd
    w=np.linalg.solve(z.T@z+.35*len(y)*np.eye(n),z.T@(y-y.mean()))/sd
    return dict(w=w.tolist(),bias=float(y.mean()-mu@w))


def predict(x,model):
    return x[:,:,:len(model["w"])]@model["w"]+model["bias"]


def choose(p):
    return int(p.argmin()+1) if p.min()<0 else 0


def evaluate(rows,y,p):
    out=[]
    for r,truth,est in zip(rows,y,p,strict=True):
        k=choose(est)
        out.append(dict(seed=r["seed"],task=r["task"],delta=float(truth[k-1]) if k else 0.,
                        mse=float(np.mean((est-truth)**2)),rank=k,pred=est.tolist(),truth=truth.tolist()))
    return out


def summary(out):
    return dict(mse=mean(r["mse"] for r in out),switches=sum(r["rank"]!=0 for r in out),
                delta=mean(r["delta"] for r in out))


def compare(tag,results):
    stats={}
    for name,out in results.items():
        s=summary(out)
        groups=[[r["mse"]-b["mse"] for r,b in zip(out,results["gap"],strict=True) if r["task"]==t]
                for t in ("fresh9","cap9")]
        s["mse_minus_gap_ci"]=ex.intervals(groups)
        stats[name]=s
        print(tag,name,s,flush=True)
    ex.save(DATA/(tag+".json"),dict(stats=stats,records=results))


def fit():
    rows,x,y=dataset("train")
    rng=np.random.default_rng(134812)
    folds=np.full(len(rows),-1)
    for t in ("fresh9","cap9"):
        ids=[i for i,r in enumerate(rows) if r["task"]==t]
        assert len(ids)==130
        folds[rng.permutation(ids)]=np.arange(130)%5
    results={}
    heads={}
    for name,n in MODELS.items():
        p=np.full_like(y,np.nan,dtype=float)
        for i in range(5):
            held=folds==i
            p[held]=predict(x[held],train(x[~held],y[~held],n))
        assert np.isfinite(p).all()
        results[name]=evaluate(rows,y,p)
        heads[name]=train(x,y,n)
    ex.save(DATA/"heads.json",heads)
    compare("cv",results)


def freeze():
    rows,x,y=dataset("test")
    heads=json.loads((DATA/"heads.json").read_text())
    results={name:evaluate(rows,y,predict(x,h)) for name,h in heads.items()}
    compare("choices",results)


if __name__=="__main__":
    {"fit":fit,"freeze":freeze}[sys.argv[1]]()
