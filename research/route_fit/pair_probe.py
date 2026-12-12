"""Training-only diagnostic. Can a linear score on frozen features rank the two locks?"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from fit import features
from forks import routes, action
from pair_run import folder


def feature_pairs():
    demo, old = routes("routes"), routes("originals")
    batch, ids = [], []
    for i, steps in old.items():
        t = next(j for j,(a,b) in enumerate(zip(steps,demo[i])) if action(a)!=action(b))
        a,b = steps[t],demo[i][t]
        assert a["obs"]==b["obs"]
        ids.append(i)
        batch.append(dict(pieces=3,steps=[a,b,None]))
    z,h,_,_,y,_,_ = features(Path(sys.argv[1])/"known_window",batch)
    x = np.column_stack([z[y],h[y]])
    return ids,x[::2]-x[1::2]


def solve(x):
    # Constant features cancel. Use only the fit split for scaling.
    scale = np.maximum(np.sqrt((x*x).mean(axis=0)),0.1)
    x = x/scale
    def objective(w):
        gap = -(x@w)
        loss = np.logaddexp(0,gap).sum() + 0.5*(w@w)
        grad = w - np.exp(-np.logaddexp(0,-gap))@x
        return loss,grad
    result = minimize(objective,np.zeros(x.shape[1]),jac=True,method="L-BFGS-B",
                      options=dict(maxiter=500,ftol=1e-10))
    assert result.success
    return result.x/scale


def main():
    ids,x = feature_pairs()
    assert x.shape==(348,122)
    folds = np.array([int(hashlib.sha256(f"fork-probe/{i}".encode()).hexdigest(),16)%5 for i in ids])
    full = x@solve(x)
    held = np.zeros(len(x))
    for k in range(5):
        mask = folds==k
        held[mask] = x[mask]@solve(x[~mask])
    records = [dict(index=i,fold=int(k),fit=float(a),held=float(b))
               for i,k,a,b in zip(ids,folds,full,held)]
    (folder/"probe.json").write_text(json.dumps(records,indent=2)+"\n")
    for name,y in (("fit",full),("held",held)):
        print(name,sum(y>0),sum(y==0),np.logaddexp(0,-y).mean())


if __name__=="__main__":
    main()
