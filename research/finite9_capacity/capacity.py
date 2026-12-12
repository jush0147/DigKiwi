"""Can the original features separate the labels? What survives source holdout?"""
import json
from statistics import mean
import numpy as np
from scipy.optimize import linprog
from sklearn.model_selection import StratifiedKFold, LeaveOneGroupOut
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import average_precision_score, roc_auc_score
from repeat import TRAIN, HERE, DATA, mine, ex

SEEDS = list(TRAIN)
P = list(TRAIN.values())
X = np.array([p["delta_features"] for p in P])
Y = np.array([1 if p["positive"] else -1 for p in P])
W = np.array([2. if p["positive"] else (0.25 if not p["confirm"] and mean(p["screen"])<0 else 1.) for p in P])
HEAD = json.loads((mine.DATA/"head.json").read_text())
RNG = 72419


def encode(obs):
    # Occupancy and garbage masks, visible deadline, ordered current+5,
    # hold (incl. empty) and the seven unobserved-bag bits. No future data.
    rows=obs["board_bottom_up"]
    assert len(rows)<=20 and all(len(row)==10 for row in rows)
    board="".join(rows).ljust(200,".")
    bits=[c!="." for c in board]+[c=="G" for c in board]+[c!=" " for c in obs["deadline"]]
    letters="IOTSZJL"
    bits.extend(c==v for c in obs["current_and_next_five"] for v in letters)
    bits.extend(obs["hold"]==v for v in [*letters,None])
    bits.extend(bool(obs["bag_mask"] & (1<<j)) for j in range(7))
    assert len(bits)==467
    return bits


def observations():
    obs={}
    for path in [HERE.parent/"finite9_stability/data/validation.jsonl.gz",mine.DATA/"features.jsonl.gz",mine.DATA/"screen.jsonl.gz"]:
        for r in ex.load(path):
            s=str(r["seed"])
            if s not in TRAIN:
                continue
            assert TRAIN[s]["actions"]==[l["inputs"] for l in r["labels"][:2]]
            assert obs.setdefault(s,r["observation"])==r["observation"]
    return np.array([encode(obs[s]) for s in SEEDS],dtype=float)


def metrics(y,s):
    tp=int(sum((s>0)&(y>0)))
    fp=int(sum((s>0)&(y<0)))
    return dict(tp=tp,fp=fp,fn=int(sum(y>0))-tp,tn=int(sum(y<0))-fp,
                ap=float(average_precision_score(y,s)),auc=float(roc_auc_score(y,s)))


def fit(tr,te,context,export=False):
    size=X.shape[1]
    scale=np.maximum(np.sqrt(np.mean(X[tr]**2,axis=0)),0.5)
    z=X/scale
    x,y,w=z[tr],Y[tr],W[tr]
    gram=(x.T*w)@x
    rhs=(x.T*w)@y
    ridge=np.linalg.solve(gram+0.22*w.sum()*np.eye(size),rhs)
    ols=np.linalg.lstsq(x*np.sqrt(w[:,None]),np.sqrt(w)*y,rcond=None)[0]
    # No intercept, same 28 coordinates as the portable engine head.
    lp=linprog(np.ones(size*2),A_ub=-y[:,None]*np.c_[x,-x],b_ub=-np.ones(len(x)),
               bounds=(0,None),method="highs")
    assert lp.success
    coef=lp.x[:size]-lp.x[size:]
    assert np.min((x@coef)*y)>0.99999
    scores=dict(original=z[te]@ridge-0.35,threshold0=z[te]@ridge,
                ols=z[te]@ols-0.35,ols0=z[te]@ols,linear=z[te]@coef-0.35)
    if export:
        assert np.allclose(-ridge/scale,HEAD["weights"]+HEAD["future_weights"])
        weights=(-coef/scale).tolist()
        head=dict(HEAD,weights=weights[:24],future_weights=weights[24:],max_switches=1)
        ex.save(DATA/"linear.json",head)
    for name,design in [("mlp",z),("mlp_context",np.c_[z,context])]:
        net=MLPClassifier(hidden_layer_sizes=(32,),solver="lbfgs",activation="tanh",
                          alpha=1e-4,random_state=RNG,tol=1e-8,max_iter=600)
        net.fit(design[tr],y,sample_weight=w)
        scores[name]=net.predict_proba(design[te])[:,1]-0.5
    return scores


if __name__=="__main__":
    context=observations()
    groups=np.array([len(p["screen"]) for p in P])
    # Both historical pools used 12-world screens. Separate by provenance.
    for i,r in enumerate(P):
        if len(r["confirm"])==16:
            groups[i]=16
    assert sorted(np.unique(groups,return_counts=True)[1])==[16,16,18]
    ids=np.arange(len(P))
    full=fit(ids,ids,context,True)
    summary={}
    raw={}
    for phase,splits in [
        ("memorize",[(ids,ids)]),
        ("source7",StratifiedKFold(7,shuffle=True,random_state=RNG).split(X,Y)),
        ("provenance",LeaveOneGroupOut().split(X,Y,groups))]:
        preds={k:np.full(len(Y),np.nan) for k in full}
        folds=np.zeros(len(Y),dtype=int)
        for i,(train,test) in enumerate(splits,1):
            if phase!="memorize":
                assert not set(train)&set(test)
            folds[test]=i
            scores=full if phase=="memorize" else fit(train,test,context)
            for k,v in scores.items():
                preds[k][test]=v
        assert all(folds)
        summary[phase]={k:metrics(Y,v) for k,v in preds.items()}
        raw[phase]={s:dict(fold=int(folds[i]),positive=bool(Y[i]>0),
                           scores={k:float(v[i]) for k,v in preds.items()}) for i,s in enumerate(SEEDS)}
        print(phase,[(k,v["tp"],v["fp"],round(v["ap"],3)) for k,v in summary[phase].items()])
    assert summary["memorize"]["original"]["tp"]==2
    assert summary["memorize"]["linear"]["tp"]==7 and summary["memorize"]["linear"]["fp"]==0
    ex.save(DATA/"scores.json",raw)
    ex.save(DATA/"metrics.json",summary)
