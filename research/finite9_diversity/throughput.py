"""Descriptive finite-9L throughput. Resample paired sources, not individual games."""
import numpy as np
from collect9 import DATA,ex,sys,json


def compute(rows):
    rng=np.random.default_rng(348714)
    b,e=rows[::2],rows[1::2]
    n=len(b)
    assert n==len(e) and all(x["seed"]==y["seed"] for x,y in zip(b,e))
    def array(g):
        return [ex.objective(g),g["cpu_ticks"]/100,*(int(ex.objective(g)<=i) for i in (12,13,14))]
    v=np.asarray([[array(x),array(y)] for x,y in zip(b,e)])
    draws=np.concatenate([rng.choice([i for i,g in enumerate(b) if g["task"]==t],size=(10000,n//2))
                          for t in ("fresh9","cap9")],axis=1)
    samples=v[draws].sum(axis=1)
    def percentiles(x):
        return np.quantile(x,[.025,.975],axis=0).tolist()
    rates=samples[:,:,2:]*100/samples[:,:,1:2]
    total=v.sum(axis=0)
    return dict(n=n,cpu_ratio_ci=percentiles(samples[:,1,1]/samples[:,0,1]),
                left12_13_14_per_100_cpu_s=(total[:,2:]*100/total[:,1:2]).tolist(),
                rate_difference_ci=percentiles(rates[:,1,:]-rates[:,0,:]),
                cost_difference_ci=percentiles((samples[:,1,0]-samples[:,0,0])/n))


if __name__=="__main__":
    first=ex.load(DATA/"native.jsonl.gz")
    second=ex.load(DATA/"confirm.jsonl.gz")
    result=dict(first=compute(first),second=compute(second),pooled=compute(first+second))
    print(result["pooled"])
    if sys.argv[1]=="audit":
        assert result==json.loads((DATA/"throughput.json").read_text())
    else:
        ex.save(DATA/"throughput.json",result)
