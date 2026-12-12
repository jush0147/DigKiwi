"""Post-hoc cost calibration on common BC-4 trajectories, never used for fitting."""
import csv
import gzip
import json
from pathlib import Path
import sys
import numpy as np

from reg_run import folder,n_test,weights,key
from fit import features,w3,dense,b3,lines
from multi_eval import replay


def main(folder=folder,n_test=n_test,weights=weights,key=key,pair=("small","selected")):
    games,rows = [],[]
    for i in range(n_test):
        meta,*turns,end = map(json.loads,gzip.open(folder/"test"/f"{i:03}-base.gz"))
        assert meta["args"][:5]==[key(i),"9","0","formal","base"]
        if end["status"]!="finish":
            continue
        _,steps = replay(key(i),turns)
        games.append(dict(steps=steps,pieces=len(steps)))
        rows.extend(dict(index=i,turn=t+1,g=step["obs"]["g"],remaining=len(steps)-1-t)
                    for t,step in enumerate(steps[:-1]))
    z,h,base,starts,y,target,_ = features(Path(sys.argv[1]).resolve()/"known_window",games)
    assert [r["remaining"] for r in rows]==list(target)
    def sat(v):
        return v/(1+abs(v)/5)
    scores = {"base":base}
    for arm in weights:
        if arm=="base":
            continue
        txt = weights[arm].read_text().splitlines()
        assert len(txt)==len(lines)
        assert all(a==b for j,(a,b) in enumerate(zip(lines,txt)) if j not in (5,len(lines)-1))
        d,w = (np.fromstring(txt[j],sep=" ") for j in (5,-1))
        scores[arm] = base+z@(d-dense)+sat(h@w+b3)-sat(h@w3+b3)
    for row,j,a,b in zip(rows,y,starts,np.r_[starts[1:],len(base)],strict=True):
        for name,s in scores.items():
            row[name] = float(s[j])
        row["changed"] = int(not np.any((scores[pair[0]][a:b]==min(scores[pair[0]][a:b])) &
                                          (scores[pair[1]][a:b]==min(scores[pair[1]][a:b]))))
    with (folder/"stages.csv").open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = {}
    for lo,hi in [(7,9),(4,6),(1,3),(1,9)]:
        subset = [r for r in rows if lo<=r["g"]<=hi]
        data = dict(decisions=len(subset),changed=sum(r["changed"] for r in subset))
        for arm in scores:
            err = np.array([r[arm]-r["remaining"] for r in subset])
            data[arm] = dict(mae=float(np.mean(abs(err))),bias=float(err.mean()))
        report[f"{lo}-{hi}"] = data
    print(report)
    (folder/"stages.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
