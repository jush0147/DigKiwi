"""Off-training diagnostic on previously recorded BC-4 routes. No policy selection."""
import gzip
import json
import subprocess
from statistics import mean
import sys
from pathlib import Path

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"joins"))
from mine_joins import train,verify


def query(args,steps):
    payload=b"\n".join(json.dumps(s).encode() for s in steps)
    raw=subprocess.check_output([train.binary,*args],input=payload)
    return list(map(json.loads,raw.splitlines()))


def main():
    paths=sorted((here.parent/"test").glob("*-base.gz"))
    assert len(paths)==120
    games,entries,refs=[],[],[]
    used={train.source(g["index"]) for g in train.routes()}
    seen=set()
    for i,path in enumerate(paths):
        with gzip.open(path) as f:
            h,*base,end=map(json.loads,f)
        seed=h["args"][0]
        assert h["args"][1:]==["9","0","formal","base"] and end["status"]=="finish"
        assert seed not in used and seed not in seen
        seen.add(seed)
        stream,steps=train.replay(seed,base)
        games.append((seed,base,stream,steps))
        for t,s in enumerate(steps[:-2]):
            entries.append(dict(s,goal=steps[t+2]["obs"]))
            refs.append((i,t))
    joins=query(["--nine-joins"],entries)
    selected=[]
    rows=[]
    for (i,t),(chosen,count,alts),entry in zip(refs,joins,entries,strict=True):
        if not alts:
            continue
        seed,base,stream,steps=games[i]
        for a in alts:
            verify(dict(steps=steps),t,a,base,stream,seed)
        selected.append(entry)
        rows.append(dict(i=i,t=t,seed=seed,target=len(steps)-1-t,chosen=chosen,count=count,alts=alts))
    models=dict(original=here.parent/"nine.json",joined=here.parent/"joins/joined.json",set=here/"set.json")
    summary=dict(routes=len(games),eligible=len(entries),matched=len(rows),sources=len({r["i"] for r in rows}))
    for name,model in models.items():
        answers=query(["--nine-features",model],selected)
        for row,(chosen,opts) in zip(rows,answers,strict=True):
            assert chosen==row["chosen"] and len(opts)==row["count"]
            s=train.np.array([o[2] for o in opts])
            ids=[chosen]+[a["id"] for a in row["alts"]]
            p=train.np.exp(s.min()-s)
            row[name]=dict(mass=float(p[ids].sum()/p.sum()),hit=int(s[ids].min()==s.min()),
                          mae=float(abs(s[chosen]-row["target"])),scores=s[ids].tolist())
        summary[name]=dict(mass=mean(r[name]["mass"] for r in rows),hit=sum(r[name]["hit"] for r in rows),
                           demo_mae=mean(r[name]["mae"] for r in rows))
    print(summary)
    (here/"diagnostic.json").write_text(json.dumps(summary,indent=2)+"\n")
    (here/"diagnostic.jsonl.gz").write_bytes(gzip.compress(b"".join(json.dumps(r).encode()+b"\n" for r in rows),mtime=0))


if __name__=="__main__":
    main()
