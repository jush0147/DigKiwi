"""Test whether public opening cues identify the winning policy, out of fold."""
import argparse
import csv
import gzip
from itertools import combinations
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from corpus import ARMS
from diagnose import load


def features(row, proposals):
    o = row["observation"]
    queue = [o["current"], *o["next"]]
    holes = [1023 ^ r for r in reversed(o["rows"][:9])]
    assert len(set(queue)) == 6 and o["hold"] is None and all(m.bit_count() == 1 for m in holes)
    x = [m.bit_length()-1 for m in holes]
    dist = [abs(a-b) for a,b in zip(x,x[1:])]
    values = [int(piece == c) for c in queue for piece in "IOTSZJL"]
    values += [min(v,9-v) for v in x] + dist + [sum(dist), len(set(x))]
    values += [int(a == b) for a,b in zip(x, x[2:])]
    if proposals:
        choices = [row["choices"][name] for name in ARMS]
        for a in choices:
            values += [int(a["inputs"][0] == "Hold"), len(a["inputs"]),
                       a["row"], abs(a["column"]-x[0]), a["rotation"]]
        values += [int(a == b) for a,b in combinations(choices, 2)]
        values += row["work"]
    return values


def crossfit(x, y, kind):
    # 5 blocks of 1000 in the original random order. Hold out all arms together.
    y = y.astype(float)
    base, pred = np.zeros_like(y), np.zeros_like(y)
    idx = np.arange(len(y))
    for test in np.split(idx, 5):
        train = np.setdiff1d(idx, test)
        if kind == "trees":
            model = ExtraTreesRegressor(n_estimators=128, max_features=.45, min_samples_leaf=80,
                                        random_state=607, n_jobs=1)
        else:
            model = make_pipeline(StandardScaler(), Ridge(alpha=8000))
        base[test] = y[train].mean(0)
        pred[test] = model.fit(x[train], y[train]).predict(x[test])
    return pred, base


def skill(y, pred, base):
    def r2(transform):
        truth = transform(y)
        return float(1-((truth-transform(pred))**2).sum()/((truth-transform(base))**2).sum())

    return dict(common=r2(lambda m:m.mean(1)),
                relative=r2(lambda m:m-m.mean(1,keepdims=True)))


def describe(a, p, d):
    rows = np.arange(len(p))
    score = p[rows,a]
    return dict(selected=np.bincount(a,minlength=4).tolist(),
                topouts=int(sum(~np.isfinite(score))),
                mean_finish=float(score[np.isfinite(score)].mean()),
                D=float(d[rows,a].mean()), ge90=int(sum(d[rows,a]>=90)),
                le175=int(sum(score<=175)), le170=int(sum(score<=170)),
                gained175=int(sum((score<=175) & (p[:,3]>175))),
                lost175=int(sum((score>175) & (p[:,3]<=175))))


def run(folder):
    p, c, *_ = load()
    with gzip.open(folder/"openings.jsonl.gz") as f:
        data = list(map(json.loads, f))
    assert len(data) == len(p)
    out = {}
    ids = {"draw_index": np.arange(len(p))}
    for proposals in (False, True):
        x = np.array([features(r, proposals) for r in data])
        for kind in ("ridge","trees"):
            for target,y in [("digs",c[161]), ("finish175",p<=175)]:
                pred, base = crossfit(x,y,kind)
                choice = pred.argmax(1)
                name = f"{'proposals' if proposals else 'board'}_{kind}_{target}"
                ids[name] = np.array(ARMS)[choice]
                out[name] = dict(**describe(choice,p,c[161]), skill=skill(y,pred,base))
                if target == "finish175":
                    out[name]["auc"] = [float(roc_auc_score(y[:,i],pred[:,i])) for i in range(4)]
    out["progress_auc"] = {t:[float(roc_auc_score(p[:,i]<=175,c[t][:,i])) for i in range(4)]
                           for t in (100,140,161)}
    (folder/"choice.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    with (folder/"choices.csv").open("w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(ids)
        w.writerows(zip(*ids.values(),strict=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    run(**vars(parser.parse_args()))
