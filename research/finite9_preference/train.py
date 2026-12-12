"""Pair complete trajectories within a common source and suffix."""
from common import DATA, IM, CASES, ex, Path, json, sys
from itertools import combinations
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit


def pairs(paths):
    result=[]
    for start in range(0,len(paths),3):
        triple=paths[start:start+3]
        assert [r["rank"] for r in triple]==[0,1,2]
        assert len({(r["seed"],r["world"],r["worlds"]) for r in triple})==1
        for i,j in combinations(range(start,start+3),2):
            diff=paths[j]["length"]-paths[i]["length"]
            result.append((i,j,diff,1/paths[i]["worlds"]))
    return result


def fit(folder):
    paths=ex.load(IM/"data/routes.jsonl.gz")
    assert paths==json.loads((Path(folder)/"routes.json").read_text())
    assert not {s for _,s in CASES}&{p["seed"] for p in paths}
    raw=np.load(Path(folder)/"x.npz")
    starts=raw["offsets"][:-1]
    x=raw["x"].astype(float)
    owner=np.repeat(np.arange(len(starts)),np.diff(raw["offsets"]))
    x-=x[starts][owner]
    scale=np.sqrt((x*x).mean(0)).clip(.1)
    x/=scale
    reference=json.loads((IM/"data/uniform.json").read_text())
    original=-np.array(reference["weights"][1:])*scale
    ids=np.concatenate([p["indices"] for p in paths])
    assert min(ids)>=0 and all(len(p["indices"])==p["length"]-1 for p in paths)
    route=np.repeat(np.arange(len(paths)),[len(p["indices"]) for p in paths])
    left,right,diff,w=map(np.array,zip(*pairs(paths)))
    w/=w.sum()
    y=(1+np.sign(diff))/2
    def logp(theta):
        z=x@theta
        z-=np.maximum.reduceat(z,starts)[owner]
        e=np.exp(z)
        norm=np.add.reduceat(e,starts)
        return z[ids]-np.log(norm[owner[ids]]),e/norm[owner]
    base,_=logp(original)
    def objective(delta,report=False):
        lp,prob=logp(original+delta)
        lift=np.bincount(route,weights=lp-base)
        margin=lift[left]-lift[right]
        loss=w@(np.logaddexp(0,margin)-y*margin)
        if report:
            active=diff!=0
            return dict(loss=float(loss),pairs=len(y),ties=int(sum(~active)),
                        accuracy=float(np.mean((margin[active]>0)==(diff[active]>0))),
                        mean_abs_margin=float(np.mean(abs(margin))))
        a=w*(expit(margin)-y)
        path_grad=np.bincount(left,weights=a,minlength=len(paths))-np.bincount(right,weights=a,minlength=len(paths))
        chosen=np.bincount(ids,weights=path_grad[route],minlength=len(x))
        gradient=(chosen-prob*np.add.reduceat(chosen,starts)[owner])@x
        return loss+.025*(delta@delta),gradient+.05*delta
    rng=np.random.default_rng(621)
    test=rng.normal(0,.04,len(original))
    direction=rng.normal(size=len(test))
    eps=1e-5
    numeric=(objective(test+eps*direction)[0]-objective(test-eps*direction)[0])/(2*eps)
    assert abs(numeric-objective(test)[1]@direction)<1e-6
    result=minimize(objective,np.zeros_like(original),method="L-BFGS-B",jac=True)
    assert result.success,result.message
    info=objective(result.x,True)
    info["iterations"]=result.nit
    print(info,flush=True)
    head=dict(reference,weights=[0.]+(-(original+result.x)/scale).tolist())
    ex.save(DATA/"preference.json",head)
    ex.save(DATA/"train.json",info)


if __name__=="__main__":
    fit(sys.argv[1])
