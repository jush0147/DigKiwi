"""Fit one ridge head on paired whole-game outcomes. No tuning on validation."""
from landing import train_pairs,pairs,run,ex,check_pair,DATA,sys,json
import numpy as np

def event(base,alt):
    assert base["seed"]==alt["seed"]
    l=check_pair(base,alt)
    logs=[(j,t["placement"]) for j,t in enumerate(alt["turns"],1) if "placement" in t]
    if not l:
        assert not logs
        return None
    [(lock,d)]=logs
    assert lock==l and d["take"] and d["prediction"] is None
    a,b=[g["turns"][l-1] for g in (base,alt)]
    assert ("Hold" in a["inputs"])==("Hold" in b["inputs"])
    if min(len(g["turns"]) for g in (base,alt))>l:
        assert base["turns"][l]["before"]["board_bottom_up"]!=alt["turns"][l]["before"]["board_bottom_up"]
    return dict(seed=base["seed"],task=base["task"],lock=l,visible=a["before"]["garbage"],
                diff=d["diff"],columns=d["columns"],delta=[ex.objective(alt)-ex.objective(base)])

def samples(out):
    original=train_pairs("audit")
    events=[(i,r) for i,(x,y) in enumerate(original) if (r:=event(x,y))]
    print("eligible",len(events),flush=True)
    subset=events[:24]
    jobs=[(r["task"],r["seed"],a,1027115001+10*i+j,r["lock"])
          for i,r in subset for j in range(2) for a in ("base","once_plain160")]
    extra=run("labels",jobs,out)
    for k,(x,y) in enumerate(pairs(extra)):
        i,r=subset[k//2]
        l=r["lock"]
        assert check_pair(x,y)==l
        for g,ref in zip([x,y],original[i],strict=True):
            for t,u in zip(g["turns"][:l],ref["turns"][:l],strict=True):
                assert t["before"]==u["before"] and t["inputs"]==u["inputs"]
        r["delta"].append(ex.objective(y)-ex.objective(x))
    return [r for _,r in subset]

def fit(x,y):
    scale=np.sqrt((x*x).mean(axis=0))
    scale[scale==0]=1.
    z=x/scale
    return np.linalg.solve(z.T@z+len(y)*np.eye(z.shape[1]),z.T@y)/scale

def save(name,data,out):
    file=DATA/(name+".json")
    if out=="audit":
        assert json.loads(file.read_text())==json.loads(json.dumps(data))
    else:
        ex.save(file,data)

def train(out,rows=None):
    expanded=rows is not None
    name="expanded" if expanded else "weights"
    if not expanded:
        rows=samples(out)
    x=np.array([r["diff"] for r in rows])
    y=np.array([np.mean(r["delta"]) for r in rows])
    assert len(rows)>1 and all(len(r["delta"])==3 for r in rows)
    for i,r in enumerate(rows):
        keep=np.arange(len(rows))!=i
        r["loo"]=float(x[i]@fit(x[keep],y[keep]))
    w=fit(x,y)
    if out=="audit":
        np.testing.assert_allclose(w,json.loads((DATA/(name+".json")).read_text()),atol=1e-10)
    else:
        save(name,w.tolist(),out)
    predictions=np.array([r["loo"] for r in rows])
    summary=dict(n=len(rows),nonzero=int((y!=0).sum()),always=ex.paired_stats(y.tolist()),
                 learned=ex.paired_stats(np.where(predictions<0,y,0).tolist()),
                 accepted=int((predictions<0).sum()),
                 correct=int(((predictions<0)==(y<0))[y!=0].sum()),
                 mse=float(np.mean((y-predictions)**2)),zero_mse=float(np.mean(y**2)))
    print(summary,flush=True)
    save("expanded_fit" if expanded else "fit",dict(summary=summary,events=rows),out)

if __name__=="__main__":
    train(sys.argv[1])
