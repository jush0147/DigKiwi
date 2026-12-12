"""Separate retrospective route ordering from first-divergence preference."""
from play import DATA, IM, FILE, MODELS, ex, json, sys
import subprocess
import numpy as np


def lifts(rows):
    moves=[(g,t,u) for g in rows for t,u in zip(g["turns"],g["turns"][1:])]
    cmd=["prlimit","--cpu=30:35","--",ex.BINARY,"--probe","imitate9","/dev/stdin"]
    weights=np.array([json.loads(MODELS[k].read_text())["weights"] for k in ("uniform","preference")])
    out={(g["seed"],g["arm"]):[] for g in rows}
    for start in range(0,len(moves),500):
        batch=moves[start:start+500]
        packet=[dict(id=str(i),before=t["before"],remaining=t["before"]["garbage"]) for i,(_,t,_) in enumerate(batch)]
        res=subprocess.run(cmd,input=json.dumps(packet),cwd=ex.ROOT,text=True,capture_output=True,timeout=90,check=True)
        for i,((g,t,u),line) in enumerate(zip(batch,res.stdout.splitlines(),strict=True)):
            label,candidates=json.loads(line)
            assert int(label)==i
            bits=[sum(1<<i for i,c in enumerate(row) if c!=".") for row in u["before"]["board_bottom_up"]]
            idx=[j for j,(h,b,x) in enumerate(candidates) if h==("Hold" in t["inputs"]) and b==bits]
            assert idx
            logits=-np.array([v[2] for v in candidates])@weights.T
            lp=logits[idx[-1]]-np.logaddexp.reduce(logits,axis=0)
            out[g["seed"],g["arm"]].append(float(lp[1]-lp[0]))
    return out


def compare(paths):
    rows=[g for path in paths for g in ex.load(path) if g["arm"] in ("base","uniform")]
    assert len(rows)==2*len({g["seed"] for g in rows})
    assert all(g["finish"]=="finished" for g in rows)
    scores=lifts(rows)
    records=[]
    base={g["seed"]:g for g in rows if g["arm"]=="base"}
    for g in rows:
        if g["arm"]!="uniform":
            continue
        s=g["seed"]
        a,b=g["turns"],base[s]["turns"]
        i=next((i for i,(u,v) in enumerate(zip(a,b)) if u["inputs"]!=v["inputs"]),None)
        if i is None:
            assert len(a)==len(b)
            continue
        assert a[i]["before"]==b[i]["before"]
        u,v=scores[s,"uniform"],scores[s,"base"]
        records.append(dict(seed=s,lock=i+1,saved=len(b)-len(a),full=sum(u)-sum(v),
                            first=u[i]-v[i] if i<min(len(u),len(v)) else None))
    def count(field):
        sample=[r for r in records if r["saved"] and r[field] is not None]
        return dict(n=len(sample),correct=sum(r[field]*r["saved"]>1e-9 for r in sample),
                    neutral=sum(abs(r[field])<=1e-9 for r in sample),
                    prefer_uniform=sum(r[field]>1e-9 for r in sample),
                    uniform_wins=sum(r["saved"]>0 for r in sample))
    result=dict(n=len(base),distinct=len(records),full=count("full"),first=count("first"))
    print(result)
    return dict(stats=result,records=records)


if __name__=="__main__":
    old=[IM/"data/games.jsonl.gz",IM/"data/pure.jsonl.gz"]
    if sys.argv[1]=="old":
        compare(old)
    else:
        report=dict(previous=compare(old),fresh=compare([FILE]))
        if sys.argv[1]=="audit":
            assert json.loads((DATA/"diagnostic.json").read_text())==report
        else:
            ex.save(DATA/"diagnostic.json",report)
