"""One optional exchange of a live first attempt for a fresh second start."""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def features(o):
    t = o["locked"]
    g = o["garbage_rows"]
    cap = o["rows"][g:]
    shadow = gaps = 0
    for r in reversed(cap):
        shadow |= r
        gaps += (shadow ^ r).bit_count()
    holes = [r ^ 1023 for r in reversed(o["rows"][:g])]
    pace = 100-o["remaining"]-.535*t
    age = (t-100)/20
    return [pace,age,pace*age,gaps,sum(r.bit_count() for r in cap),
            sum(r.bit_count() for r in cap[2:]),cap[0].bit_count(),g,
            *(int(bool(shadow & h)) for h in (holes+[0,0])[:3]),
            int(o["hold"]=="I"),int(o["hold"]=="O"),
            int("I" in [o["current"]]+o["next"]),int("O" in [o["current"]]+o["next"])]


def train():
    # Only archived observations and D90 labels from before this branch.
    import csv
    from zipfile import ZipFile
    from sklearn.linear_model import LogisticRegression
    from history import HISTORY, load
    with (HISTORY/"paired.csv").open() as f:
        rows=[r for r in csv.DictReader(f) if r["arm"] in ("kite","wide","surge")]
    x,y=[],[]
    with ZipFile(HISTORY/"games.zip") as z:
        for r in rows:
            trace=load(z,int(r["i"]),r["arm"])
            for t in range(80,125,5):
                x.append(features(trace[t]["observation"]))
                y.append(int(r["digs"])>=90)
    model=LogisticRegression(C=.05,solver="lbfgs",max_iter=1000,tol=1e-10).fit(x,y)
    prior=sum(y)/len(y)
    out=dict(n=len(x),prior=prior,intercept=model.intercept_[0],coef=model.coef_[0].tolist())
    (HERE/"exchange.json").write_text(json.dumps(out,indent=2)+"\n")


def log_odds(o, model):
    # Relative to drawing a new start from the historical mixture.
    p=model["prior"]
    return model["intercept"]+sum(a*b for a,b in zip(
        features(o),model["coef"],strict=True))-math.log(p/(1-p))


def consider(o, ms_left, setup, horizon, model):
    # Called before requesting the next move. None = wait. False = keep
    # this game for good. True = commit to spending the other start.
    if not 80<=o["locked"]<=120:
        return None
    reserve=96000 if horizon==161 else 105000
    margin=ms_left-setup-reserve
    if margin>1000:
        return None
    if margin<0:
        return False
    return log_odds(o,model)<0


if __name__=="__main__":
    train()
