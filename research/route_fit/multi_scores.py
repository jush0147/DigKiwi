"""Compare serialized scorers on the same public boards from the fresh baseline."""
import gzip
import json
import sys
from pathlib import Path
import numpy as np

from multi_run import n_test,folder,weights,key
from fit import features,b3,w3,dense
from multi_eval import replay


comparisons = (("small","v1"),("wide","small"),("wide","base"),("small","base"))


def run(n_test=n_test,folder=folder,weights=weights,key=key,pairs=comparisons):
    games = []
    for i in range(n_test):
        meta,*turns,end = map(json.loads,gzip.open(folder/"test"/f"{i:03}-base.gz"))
        assert meta["args"][:5]==[key(i,True),"9","0","formal","base"]
        if end["status"]=="finish":
            _,steps = replay(key(i,True),turns)
            games.append(dict(steps=steps,pieces=len(steps)))
    first = []
    z,h,original,starts,_,_,_ = features(Path(sys.argv[1]).resolve()/"known_window",games,first)
    x = np.vstack(first)
    first.clear()
    def sat(x):
        return x/(1+abs(x)/5)
    def predict(file):
        params = [np.fromstring(r,sep=" ") for r in file.read_text().splitlines()[1:]]
        layer = (x@np.stack(params[471:535])+params[470]).clip(0,6)
        return original+z@(params[4]-dense)+sat(layer@params[-1]+params[-2])-sat(h@w3+b3)
    scores = {k:predict(v) if v else original for k,v in weights.items()}
    report = dict(games=len(games),decisions=len(starts),candidates=len(original))
    end = np.r_[starts[1:],len(original)]
    for a,b in pairs:
        changes = []
        spread = []
        for i,j in zip(starts,end):
            left,right = scores[a][i:j],scores[b][i:j]
            changes.append(not np.any((left==left.min()) & (right==right.min())))
            spread.append(np.ptp(left-right))
        report[a+"_vs_"+b] = dict(disjoint_top=int(sum(changes)),median_span=float(np.median(spread)),
                                    p95_span=float(np.quantile(spread,.95)))
    print(report)
    (folder/"ranking.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    run()
