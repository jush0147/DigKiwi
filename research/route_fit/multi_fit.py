"""Compare trainable layers with the same complete demos and per-opening weights."""
import gzip
import json
import hashlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from fit import features, bank, out, dense, w2, b2, w3, b3, lines

sys.path.insert(0,str(bank))
from export import replay, source


def corpus():
    games = list(map(json.loads,gzip.open(bank/"routes.jsonl.gz")))
    original = {r["index"]:r for r in games}
    assert len(original)==len(games)==523
    for row in map(json.loads,gzip.open(bank.parent/"fork_audit/ties.jsonl.gz")):
        i = row["index"]
        assert row["method"][:2]==["visible",1]
        _,steps = replay(source(i),row["turns"])
        other = original[i]
        assert len(steps)==other["pieces"] and steps[0]["obs"]==other["steps"][0]["obs"]
        def action(s):
            return s["swap"],s["after_rows"]
        assert action(steps[0])!=action(other["steps"][0])
        games.append(dict(other,steps=steps))
    assert Counter(Counter(r["index"] for r in games).values())=={1:443,2:80}
    return games


def train(dest):
    games = corpus()
    counts = Counter(g["index"] for g in games)
    first = []
    z,h,base,starts,y,target,_ = features(Path(sys.argv[1]).resolve()/"known_window",games,first)
    x = np.vstack(first)
    first.clear()
    wt = np.concatenate([np.full(g["pieces"]-1,1/(g["pieces"]-1)/counts[g["index"]]/len(counts))
                         for g in games])
    np.testing.assert_allclose(wt.sum(),1)
    group = np.repeat(np.arange(len(y)),np.diff(np.r_[starts,len(base)]))
    def sat(v):
        return v/(1+abs(v)/5)
    offset = base-sat(h@w3+b3)
    def objective(d,metrics=False):
        wide = len(d)>122
        last = w3+d[90:122]
        layer = (x@(w2+d[122:-32].reshape(w2.shape))+b2+d[-32:]).clip(0,6) if wide else h
        raw = layer@last+b3
        cost = offset+z@d[:90]+sat(raw)
        peak = np.maximum.reduceat(-cost,starts)
        ex = np.exp(-cost-peak[group])
        norm = np.add.reduceat(ex,starts)
        ce = wt@(peak+np.log(norm)+cost[y])
        err = cost[y]-target
        if metrics:
            return dict(ce=float(ce),mae=float(wt@abs(err)),top=float(wt@(-cost[y]==peak)))
        loss = ce+wt@np.where(abs(err)<1,.5*err**2,abs(err)-.5)+.5*(d@d)
        grad = -ex/norm[group]*wt[group]
        grad[y] += wt*(1+err.clip(-1,1))
        back = grad/(1+abs(raw)/5)**2
        g = np.r_[grad@z,back@layer]
        if wide:
            deeper = back[:,None]*last*((layer>0)&(layer<6))
            g = np.r_[g,(x.T@deeper).ravel(),deeper.sum(axis=0)]
        return loss,g+d

    stats = dict(games=len(counts),routes=len(games),steps=len(y),candidates=len(base),
                 before=objective(np.zeros(122),True))
    wide = 122+w2.size+b2.size
    np.testing.assert_allclose(objective(np.zeros(122))[1],objective(np.zeros(wide))[1][:122],atol=1e-10)
    for name,n in [("small",122),("wide",wide)]:
        rng = np.random.default_rng(573)
        v = rng.normal(size=n)
        v /= np.linalg.norm(v)
        point = rng.normal(size=n)*0.001
        eps = 1e-6
        numeric = (objective(point+eps*v)[0]-objective(point-eps*v)[0])/(2*eps)
        np.testing.assert_allclose(numeric,objective(point)[1]@v,atol=1e-5)
        result = minimize(objective,np.zeros(n),jac=True,method="L-BFGS-B",
                          options=dict(maxiter=200,ftol=1e-10))
        assert result.success,result.message
        d = result.x
        weights = lines.copy()
        def put(j,array):
            weights[j] = " ".join(f"{v:.9g}" for v in array)
        put(5,dense+d[:90])
        put(-1,w3+d[90:122])
        if n==wide:
            put(471,b2+d[-32:])
            for j,row in enumerate(w2+d[122:-32].reshape(w2.shape)):
                put(472+j,row)
        model = ("\n".join(weights)+"\n").encode()
        stats[name] = dict(**objective(d,True),n=n,iterations=result.nit,norm=float(np.linalg.norm(d)),
                           sha256=hashlib.sha256(model).hexdigest())
        print(name,stats[name],flush=True)
        (dest/(name+".txt")).write_bytes(model)
    (dest/"fit.json").write_text(json.dumps(stats,indent=2)+"\n")


if __name__=="__main__":
    dest = Path(sys.argv[2]) if len(sys.argv)>2 else out/"multi"
    dest.mkdir(exist_ok=True)
    train(dest)
