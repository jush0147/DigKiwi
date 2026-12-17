"""Fit a convex pairwise correction to BC-4's dense linear skip weights."""
import gzip
import json
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import minimize

out=Path(__file__).resolve().parent
n=int(sys.argv[1])
pairs=[r["label"] for r in map(json.loads,gzip.open(out/f"pairs-{n}.jsonl.gz"))]
assert len(pairs)==n and n in (300,1000)
lines=(out.parents[1]/"models/spatial_bc4.txt").read_text().splitlines(keepends=True)
scale=np.fromstring(lines[2],sep=" ")
initial=np.fromstring(lines[5],sep=" ")
x=np.asarray([np.subtract(p["bad"]["dense"],p["good"]["dense"]) for p in pairs])*scale
base=np.asarray([(p["bad"]["score"]-p["good"]["score"])/100 for p in pairs])
def objective(w):
    shortfall=np.maximum(0.,1-base-x@w)
    return (shortfall@shortfall/n+w@w,(-2/n)*(shortfall@x)+2*w)
res=minimize(objective,np.zeros_like(initial),jac=True,method="L-BFGS-B",
             options={"maxiter":1000,"ftol":1e-13,"gtol":1e-7})
assert res.success,res.message
lines[5]=" ".join(f"{v:.9g}" for v in initial+res.x)+"\n"
(out/f"model-{n}.txt").write_text("".join(lines))
(out/f"fit-{n}.json").write_text(json.dumps(dict(n=n,pre=float(np.mean(base>0)),
    post=float(np.mean(base+x@res.x>0)),l2=float(np.linalg.norm(res.x)),loss=float(res.fun)),indent=2)+"\n")
