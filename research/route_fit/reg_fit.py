"""Grouped out-of-fold comparison of L2 strengths on the same multi-route corpus."""
import csv
import hashlib
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from fit import features, out, lines, dense, b3, w3
from multi_fit import corpus

folder = out/"reg"
strengths = (1.,.1,.01)


def fold(i):
    return int.from_bytes(hashlib.sha256(f"kiwi-reg-fold/{i}".encode()).digest(),"big")%5


def sat(v):
    return v/(1+abs(v)/5)


def prepare():
    global z,h,base,starts,y,target,group,weight,ids,offset,raw,counts
    games = corpus()
    counts = Counter(g["index"] for g in games)
    z,h,base,starts,y,target,_ = features(Path(sys.argv[1]).resolve()/"known_window",games)
    ids = np.concatenate([np.full(r["pieces"]-1,r["index"]) for r in games])
    weight = np.concatenate([np.full(g["pieces"]-1,1/(g["pieces"]-1)/counts[g["index"]]) for g in games])
    np.testing.assert_allclose(np.bincount(ids,weights=weight)[sorted(counts)],1.)
    group = np.repeat(np.arange(len(y)),np.diff(np.r_[starts,len(base)]))
    raw = h@w3+b3
    offset = base-sat(raw)


def evaluate(d,wt=None,lam=0,imitation=1,value_loss=1):
    value = raw+h@d[90:]
    cost = offset+z@d[:90]+sat(value)
    peak = np.maximum.reduceat(-cost,starts)
    ex = np.exp(-cost-peak[group])
    norm = np.add.reduceat(ex,starts)
    ce = peak+np.log(norm)+cost[y]
    err = cost[y]-target
    huber = np.where(abs(err)<1,.5*err**2,abs(err)-.5)
    if wt is None:
        return dict(loss=ce+huber,ce=ce,huber=huber,mae=abs(err),top=-cost[y]==peak),-cost==peak[group]
    grad = -ex/norm[group]*wt[group]
    grad *= imitation
    grad[y] += wt*(imitation+value_loss*err.clip(-1,1))
    jac = np.r_[grad@z,(grad/(1+abs(value)/5)**2)@h]
    return wt@(imitation*ce+value_loss*huber)+.5*lam*(d@d),jac+lam*d


def fit(mask,lam,imitation=1,value_loss=1):
    wt = weight*mask
    wt /= wt.sum()
    assert not np.any(wt[~mask])
    res = minimize(evaluate,np.zeros(122),args=(wt,lam,imitation,value_loss),jac=True,method="L-BFGS-B",
                   options=dict(maxiter=400,ftol=1e-10))
    assert res.success,res.message
    return res.x,res.nit


def run(f):
    held = np.array([fold(i)==f for i in ids])
    assert set(ids[held]).isdisjoint(ids[~held])
    results = []
    for lam in strengths:
        d,n = fit(~held,lam)
        metrics,top = evaluate(d)
        if lam==1:
            reference = top
        changed = ~np.logical_or.reduceat(reference & top,starts)
        metrics["changed"] = changed
        train = np.average(metrics["loss"][~held],weights=weight[~held])
        for i in sorted(set(ids[held])):
            m = ids==i
            results.append(dict(index=int(i),fold=f,lam=lam,norm=float(np.linalg.norm(d)),
                                iterations=n,train_loss=float(train),changes=int(sum(changed[m])),
                                **{k:float(weight[m]@v[m]) for k,v in metrics.items()}))
        print(f,lam,n,flush=True)
    return results


def save_model(lam):
    d,n = fit(np.ones(len(y),dtype=bool),lam)
    params = lines.copy()
    for j,arr in [(5,dense+d[:90]),(-1,w3+d[90:])]:
        params[j] = " ".join(f"{x:.9g}" for x in arr)
    model = ("\n".join(params)+"\n").encode()
    if lam==1:
        for j in [5,-1]:
            orig = (out/"multi/small.txt").read_text().splitlines()[j]
            np.testing.assert_allclose(np.fromstring(params[j],sep=" "),np.fromstring(orig,sep=" "),
                                       atol=1e-6,rtol=0)
    else:
        (folder/"selected.txt").write_bytes(model)
    return dict(lam=lam,iterations=n,norm=float(np.linalg.norm(d)),sha256=hashlib.sha256(model).hexdigest())


if __name__=="__main__":
    prepare()
    with ProcessPoolExecutor(3,mp_context=mp.get_context("fork")) as pool:
        rows = sum(pool.map(run,range(5)),[])
    assert len(set((r["index"],r["lam"]) for r in rows))==len(rows)==523*3
    with (folder/"held.csv").open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = {}
    for lam in strengths:
        sub = [r for r in rows if r["lam"]==lam]
        means = {k:float(np.mean([r[k] for r in sub])) for k in
                 ("loss","ce","huber","mae","top","changed","train_loss","norm")}
        means["folds"] = [float(np.mean([r["loss"] for r in sub if r["fold"]==j])) for j in range(5)]
        means["changes"] = sum(r["changes"] for r in sub)
        summary[lam] = means
    candidates = [l for l in strengths[1:] if summary[l]["loss"]<summary[1]["loss"] and
                  sum(a<b for a,b in zip(summary[l]["folds"],summary[1]["folds"]))>=4]
    print(summary,candidates,flush=True)
    report = dict(summary=summary,control=save_model(1.),decisions=len(ids))
    if candidates:
        report["selected"] = save_model(min(candidates,key=lambda l:summary[l]["loss"]))
    (folder/"cv.json").write_text(json.dumps(report,indent=2)+"\n")
