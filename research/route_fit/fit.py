"""Route-level behavior cloning and cost-to-go calibration with frozen BC-4 features."""
import gzip
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.sparse import csr_matrix

out = Path(__file__).resolve().parent
bank = out.parent/"route_bank"
lines = (out.parents[1]/"models/spatial_bc4.txt").read_text().splitlines()
assert lines[0] == "SPATIAL_VAL_V5 374 90 64 32"
params = [np.fromstring(line,sep=" ") for line in lines[1:]]
mean, inv, bias, sparse, dense, b1 = params[:6]
w1 = np.stack(params[6:470])
b2 = params[470]
w2 = np.stack(params[471:535])
b3, w3 = params[535:]
assert w2.shape==(64,32) and len(params)==537

def features(binary, routes, first_layer=None):
    # Omit only the last lock: terminal states have a fixed score in BC-4.
    targets, steps, weights = [], [], []
    for route in routes:
        for i,step in enumerate(route["steps"][:-1]):
            steps.append({k:step[k] for k in ("obs","swap","after_rows","after_g")})
            targets.append(route["pieces"]-i-1)
            weights.append(1/(route["pieces"]-1))
    chunks, starts, labels, scores, hidden = [], [], [], [], []
    count = 0
    for start in range(0,len(steps),128):
        payload = b"\n".join(json.dumps(s).encode() for s in steps[start:start+128])
        raw = subprocess.check_output([binary,"--route-features"],input=payload)
        rows, cols, values = [], [], []
        for chosen,candidates in map(json.loads,raw.splitlines()):
            starts.append(count)
            labels.append(count+chosen)
            count += len(candidates)
            for bits,features,score in candidates:
                active = [j for j in bits if j<len(sparse)]
                rows.extend([len(values)]*len(active))
                cols.extend(active)
                values.append(features)
                scores.append(score)
        bits = csr_matrix((np.ones(len(rows)),(rows,cols)),shape=(len(values),len(sparse)))
        z = (np.array(values)-mean)*inv
        layer1 = (bits@w1[:374]+z.clip(-3,3)@w1[374:]+b1).clip(0,6)
        if first_layer is not None:
            first_layer.append(layer1)
        layer2 = (layer1@w2+b2).clip(0,6)
        hidden.append(layer2)
        predicted = bits@sparse + z@dense + bias
        raw_mlp = layer2@w3+b3
        predicted += raw_mlp/(1+abs(raw_mlp)/5)
        np.testing.assert_allclose(predicted, scores[-len(values):], atol=0.001, rtol=0)
        chunks.append(z)
    assert len(labels)==len(steps)
    return (np.vstack(chunks),np.vstack(hidden),np.array(scores),np.array(starts),
            np.array(labels),np.array(targets),np.array(weights)/len(routes))

def train(binary,routes,contrast=None):
    z,h,base,starts,labels,targets,weight = features(binary,routes)
    if contrast is not None:
        original, demo = contrast(binary, routes, starts, labels, base)
    # Cache original engine scores. Recompute only the change in the last layer.
    raw = h@w3+b3
    lengths = np.diff(np.r_[starts,len(base)])
    group = np.repeat(np.arange(len(starts)),lengths)
    def sat(x):
        return x/(1+abs(x)/5)
    def evaluate(delta,metrics=False):
        value = raw + h@delta[90:]
        cost = base + z@delta[:90] + sat(value)-sat(raw)
        logits = -cost
        maximum = np.maximum.reduceat(logits,starts)
        exps = np.exp(logits-maximum[group])
        norm = np.add.reduceat(exps,starts)
        loss = weight@(maximum+np.log(norm)-logits[labels])
        error = cost[labels]-targets
        if metrics:
            return dict(cross_entropy=float(loss),mae=float(weight@abs(error)),
                        first=float(weight@(logits[labels]==maximum)))
        grad = -(exps/norm[group])*weight[group]
        grad[labels] += weight
        # Huber loss on demonstrated remaining locks. Regularize toward BC-4.
        loss += weight@np.where(abs(error)<1,0.5*error**2,abs(error)-0.5)
        grad[labels] += weight*error.clip(-1,1)
        if contrast is not None:
            gap = cost[demo] - cost[original]
            loss += np.logaddexp(0, gap).mean()
            deriv = np.exp(-np.logaddexp(0, -gap)) / len(gap)
            np.add.at(grad, demo, deriv)
            np.add.at(grad, original, -deriv)
        gradient = np.r_[grad@z,(grad/(1+abs(value)/5)**2)@h]
        return loss+0.5*(delta@delta),gradient+delta
    zero = np.zeros(122)
    if contrast is not None:
        direction = np.random.default_rng(123).normal(size=122)
        direction /= np.linalg.norm(direction)
        eps = 1e-5
        numeric = (evaluate(eps*direction)[0]-evaluate(-eps*direction)[0])/(2*eps)
        np.testing.assert_allclose(numeric, evaluate(zero)[1]@direction, atol=1e-6)
    result = minimize(evaluate,zero,jac=True,method="L-BFGS-B",options={"maxiter":200,"ftol":1e-10})
    assert result.success,result.message
    delta = result.x
    stats = dict(routes=len(routes),decisions=len(targets),candidates=len(base),
                 before=evaluate(zero,True),after=evaluate(delta,True),norm=float(np.linalg.norm(delta)))
    for i,array in [(5,dense+delta[:90]),(-1,w3+delta[90:])]:
        lines[i] = " ".join(f"{v:.9g}" for v in array)
    return stats

if __name__=="__main__":
    routes = list(map(json.loads,gzip.open(bank/"routes.jsonl.gz")))
    stats = train(Path(sys.argv[1]).resolve()/"known_window", routes)
    print(stats)
    dest = Path(sys.argv[2]) if len(sys.argv)>2 else out
    (dest/"route-v1.txt").write_text("\n".join(lines)+"\n")
    (dest/"fit.json").write_text(json.dumps(stats,indent=2)+"\n")
