"""Full-route weighted conditional imitation. Each move competes with all generated placements."""
import numpy as np
from scipy.optimize import minimize
from routes import DATA, HERE, Path, sys, json, ex, Counter
from games import CASES
import time, gzip


def fit(scratch):
    folder=Path(scratch)
    paths=json.loads((folder/"routes.json").read_text())
    assert not {s for _,s in CASES}&{p["seed"] for p in paths}
    assert all(len(p["indices"])==p["length"]-1 and min(p["indices"])>=0 for p in paths)
    raw=np.load(folder/"x.npz")
    offsets=raw["offsets"]
    x=raw["x"].astype(float)
    assert len(x)==offsets[-1] and x.shape[1]==23 and np.isfinite(x).all()
    starts=offsets[:-1]
    owner=np.repeat(np.arange(len(starts)),np.diff(offsets))
    x-=x[starts][owner]
    scale=np.sqrt((x*x).mean(0)).clip(.1)
    x/=scale
    indices=np.concatenate([p["indices"] for p in paths])
    routes=np.repeat(np.arange(len(paths)),[len(p["indices"]) for p in paths])
    elite=np.array([p["elite"] for p in paths])
    info=dict(sources=len({p["seed"] for p in paths}),routes=len(paths),elite=int(elite.sum()),
              lengths=dict(Counter(p["length"] for p in paths)),steps=len(indices),states=len(starts),
              choices=len(x),models={})
    columns=json.loads((HERE.parent/"finite9_rank/head.json").read_text())["columns"]
    print(info,flush=True)
    for name,factor in [("uniform",1),("elite",8),("only",0)]:
        t=time.process_time()
        w=elite.astype(float) if name=="only" else np.where(elite,factor,1).astype(float)
        # Equal mass per source. Weight full routes, not individual lucky locks.
        mass=Counter()
        for p,v in zip(paths,w):
            mass[p["seed"]]+=v
        w/=np.array([max(mass[p["seed"]],1)*len(p["indices"]) for p in paths])
        target=np.bincount(indices,weights=w[routes],minlength=len(x))
        target/=target.sum()
        state_weight=np.add.reduceat(target,starts)
        def objective(theta):
            z=x@theta
            z-=np.maximum.reduceat(z,starts)[owner]
            exp=np.exp(z)
            sums=np.add.reduceat(exp,starts)
            loss=state_weight@np.log(sums)-target@z+.005*(theta@theta)
            grad=(exp*(state_weight/sums)[owner]-target)@x+.01*theta
            return loss,grad
        result=minimize(objective,np.zeros(x.shape[1]),jac=True,method="L-BFGS-B")
        assert result.success,result.message
        head=dict(columns=columns,weights=[0.]+(-result.x/scale).tolist(),imitation_gap=.0125,
                  intervention_margin=.7)
        ex.save(DATA/(name+".json"),head)
        info["models"][name]=dict(loss=result.fun,iterations=result.nit,sources=int(sum(v>0 for v in mass.values())),elite_mass=float(w[elite]@
            np.array([len(p["indices"]) for p in paths])[elite]/sum(v>0 for v in mass.values())))
        print(name,info["models"][name],"cpu",time.process_time()-t,flush=True)
    ex.save(DATA/"training.json",info)
    with gzip.open(DATA/"routes.jsonl.gz","wt") as f:
        for p in paths:
            print(json.dumps(p,separators=(",",":")),file=f)


if __name__=="__main__":
    fit(sys.argv[1])
