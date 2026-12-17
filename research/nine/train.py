"""Randomly initialized full-route training. No teacher weights or teacher scores."""
from collections import Counter
from pathlib import Path
import gzip
import json
import hashlib
import subprocess
import sys
import time

import numpy as np
from scipy.sparse import csr_matrix

out = Path(__file__).resolve().parent
bank = out.parent/"route_bank"
sys.path.insert(0,str(bank))
from export import replay,source

binary = Path(sys.argv[1]).resolve()/"known_window"
seed = 913007


def routes():
    games = list(map(json.loads,gzip.open(bank/"routes.jsonl.gz")))
    for row in map(json.loads,gzip.open(out.parent/"fork_audit/ties.jsonl.gz")):
        i = row["index"]
        _,steps = replay(source(i),row["turns"])
        games.append(dict(index=i,steps=steps,pieces=len(steps)))
    return games


def data(games,expected=(523,603),feature_args=()):
    counts = Counter(g["index"] for g in games)
    assert (len(counts),len(games))==expected
    payload,idx,weight,target = [],[],[],[]
    for r in games:
        i = r["index"]
        for t,s in enumerate(r["steps"][:-1]):
            payload.append(json.dumps({k:s[k] for k in ("obs","swap","after_rows","after_g")}).encode())
            idx.append(i)
            weight.append(1/(counts[i]*(r["pieces"]-1)))
            target.append(r["pieces"]-t-1)
    x,g,y,ptr,starts = [],[],[],[0],[0]
    for t in range(0,len(payload),128):
        raw = subprocess.check_output([binary,"--nine-features",*feature_args],input=b"\n".join(payload[t:t+128]))
        for j,options in map(json.loads,raw.splitlines()):
            y.append(len(g)+j)
            for garbage,ids,score in options:
                assert score is None and 1<=garbage<=9
                x.extend(ids)
                ptr.append(len(x))
                g.append(garbage)
            starts.append(len(g))
    assert len(idx)==len(y)
    np.testing.assert_allclose(np.bincount(idx,weights=weight)[sorted(counts)],1)
    mat = csr_matrix((np.ones(len(x),np.float32),np.array(x,np.int32),np.array(ptr,np.int32)),
                     shape=(len(g),2048))
    mat.sum_duplicates()
    return (mat,np.asarray(g,np.float32),np.asarray(starts),np.asarray(y),np.asarray(target),
            np.asarray(weight),np.asarray(idx),payload)


def batch(data,selected):
    mat,g,starts,y,target,w,idx,_ = data
    sizes = np.diff(starts)[selected]
    ends = sizes.cumsum()
    a = ends-sizes
    group = np.repeat(np.arange(len(a)),sizes)
    rows = np.arange(ends[-1])+(starts[selected]-a)[group]
    return mat[rows],g[rows],a,group,y[selected]-starts[selected]+a,target[selected],w[selected]


def output(x,g,params):
    h = x@params[:-1]
    r = h[:,1:]/(1+abs(h[:,1:]))
    return g+h[:,0]+r@params[-1,1:],h,r


def objective(b,p,train=True):
    x,g,start,group,y,target,w = b
    score,h,r = output(x,g,p)
    peak = np.maximum.reduceat(-score,start)
    ex = np.exp(-score-peak[group])
    norm = np.add.reduceat(ex,start)
    ce = peak+np.log(norm)+score[y]
    err = score[y]-target
    loss = ce+np.where(abs(err)<1,.5*err**2,abs(err)-.5)
    if not train:
        return np.array([loss,ce,abs(err),-score[y]==peak])
    wt = w/w.sum()
    grad = -ex/norm[group]*wt[group]
    grad[y] += wt*(1+err.clip(-1,1))
    dh = np.empty_like(h)
    dh[:,0] = grad
    dh[:,1:] = grad[:,None]*p[-1,1:]/(1+abs(h[:,1:]))**2
    dp = np.zeros_like(p)
    dp[:-1] = x.T@dh
    dp[-1,1:] = grad@r
    return dp


def fit(data,train,valid,epochs,training_batch=batch,gradient=objective):
    rng = np.random.default_rng(seed)
    p = rng.normal(0,.025,(2049,16)).astype(np.float32)
    p[-1] = rng.normal(0,.2,16)
    p[-1,0] = 0
    m,v = np.zeros_like(p),np.zeros_like(p)
    k = 0
    check = [batch(data,valid[t:t+256]) for t in range(0,len(valid),256)]
    points = []
    for epoch in range(epochs+1):
        if epoch:
            order = rng.permutation(train)
            for t in range(0,len(order),128):
                b = training_batch(data,order[t:t+128])
                dp = gradient(b,p)
                k += 1
                m = .9*m+.1*dp
                v = .999*v+.001*dp**2
                p -= .005/(1+epoch/15)*(m/(1-.9**k)/(np.sqrt(v/(1-.999**k))+1e-8)+.001*p)
        if check:
            values = np.concatenate([objective(b,p,False) for b in check],axis=1)
            row = dict(zip(("loss","ce","mae","first"),np.average(values,axis=1,weights=data[5][valid]).tolist()))
            points.append(row)
            print(epoch,row,flush=True)
    return p,points


def main(extra=None,dest=out):
    start = time.process_time()
    games = routes()
    if extra is None:
        data_set = data(games)
    else:
        assert len(games)==603 and len({r["index"] for r in games})==523
        data_set = data(games+extra,(843,603+len(extra)))
    ids = data_set[6]
    keys = sorted(set(ids),key=lambda i:hashlib.sha256(f"nine-v1/dev/{i}".encode()).digest())
    keys = keys[:105] if extra is None else sorted(set(r["index"] for r in extra),
        key=lambda i:hashlib.sha256(f"nine-self/dev/{i}".encode()).digest())[:64]
    mask = np.isin(ids,keys)
    train,valid = np.where(~mask)[0],np.where(mask)[0]
    assert set(ids[train]).isdisjoint(ids[valid])
    _,curve = fit(data_set,train,valid,30)
    epoch = min(range(1,len(curve)),key=lambda j:curve[j]["loss"])
    p,_ = fit(data_set,np.arange(len(ids)),[],epoch)
    assert np.isfinite(p).all()
    path = dest/("nine.json" if extra is None else "student.json")
    path.write_text(json.dumps(dict(embeddings=p[:-1].tolist(),head=p[-1].tolist()),separators=(",",":"))+"\n")
    sample = np.arange(0,len(ids),47)
    raw = subprocess.check_output([binary,"--nine-features",path],input=b"\n".join(data_set[-1][i] for i in sample))
    rust = [s for _,options in map(json.loads,raw.splitlines()) for _,_,s in options]
    expected = output(*batch(data_set,sample)[:2],p)[0]
    np.testing.assert_allclose(expected,rust,atol=.0001,rtol=0)
    info = dict(seed=seed,curve=curve,epoch=epoch,held=list(map(int,keys)),steps=len(ids),
                candidates=len(data_set[1]),parity=len(rust),python_cpu_s=time.process_time()-start,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (dest/"fit.json").write_text(json.dumps(info,indent=2)+"\n")
    print("selected",epoch,info["sha256"])


if __name__=="__main__":
    main()
