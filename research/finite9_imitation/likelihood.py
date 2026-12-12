"""Post-hoc check of held-out BC-4 move likelihood, without fitting."""
from games import DATA, ex, json, mean, sys
import subprocess
import numpy as np


def main():
    rows=[g for g in ex.load(DATA/"games.jsonl.gz") if g["arm"]=="base" and g["finish"]=="finished"]
    moves=[(g,t,u) for g in rows for t,u in zip(g["turns"],g["turns"][1:])]
    packet=[dict(id=str(i),before=t["before"],remaining=t["before"]["garbage"]) for i,(_,t,_) in enumerate(moves)]
    cmd=["prlimit","--cpu=30:35","--",ex.BINARY,"--probe","imitate9","/dev/stdin"]
    res=subprocess.run(cmd,input=json.dumps(packet),cwd=ex.ROOT,text=True,capture_output=True,timeout=90,check=True)
    weights={k:np.array(json.loads((DATA/(k+".json")).read_text())["weights"])
             for k in ("uniform","elite")}
    scores={g["seed"]:[] for g in rows}
    for i,((g,t,u),line) in enumerate(zip(moves,res.stdout.splitlines(),strict=True)):
        label,candidates=json.loads(line)
        assert int(label)==i
        bits=[sum(1<<i for i,c in enumerate(row) if c!=".") for row in u["before"]["board_bottom_up"]]
        idx=[j for j,(h,b,x) in enumerate(candidates) if h==("Hold" in t["inputs"]) and b==bits]
        assert idx
        x=np.array([v[2] for v in candidates])
        score={}
        for arm,w in weights.items():
            logits=-x@w
            score[arm]=float(logits[idx[-1]]-np.logaddexp.reduce(logits))
        scores[g["seed"]].append(score)
    report={}
    for kind in (True,False):
        group=[g for g in rows if (len(g["turns"])<=14)==kind]
        if not group:
            continue
        stat={a:mean(mean(t[a] for t in scores[g["seed"]]) for g in group) for a in weights}
        report["short" if kind else "other"]=dict(n=len(group),**stat)
    print(report)
    if sys.argv[1]=="audit":
        assert report==json.loads((DATA/"likelihood.json").read_text())
    else:
        ex.save(DATA/"likelihood.json",report)


if __name__=="__main__":
    main()
