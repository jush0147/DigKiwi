"""Can order alone invalidate a replayed first lock's finishing budget?"""
import gzip
import json
import subprocess
from collections import Counter
from statistics import mean
from swap import cases, solver
from races import here, weights, game
from experiment import complete, history


def solve(obs):
    raw=subprocess.check_output([solver,"--bounded-finish"],input=json.dumps(dict(obs,disable_roof=True)).encode())
    return json.loads(raw)


def check(i,t,j,a,b,remain):
    obs=b["obs"]
    if obs["hold"] is None or not 1<=remain<=4:
        return
    assert a["obs"]["cur"]==obs["cur"] and a["obs"]["hold"]==obs["hold"]
    limit=remain+1
    forced=solve(dict(obs,force_first=obs["path"],budget=limit))
    row=dict(i=i,turn=t+1,swap_index=j,limit=limit,forced=forced)
    if forced["route"]:
        row["status"]="FOUND"
    elif any(x[1]=="UNKNOWN" for x in forced["tests"]):
        row["status"]="UNKNOWN"
    else:
        assert forced["tests"][-1][0]==limit and all(x[1]=="PROVED-UNSAT" for x in forced["tests"])
        row["status"]="PROVED-UNSAT"
        free=solve(obs)
        row["free"]=free
        row["recoverable"]=bool(free["route"] and len(free["route"])<=limit)
        if row["recoverable"]:
            with gzip.open(here.parent/"test"/f"{i:03}-base.gz") as f:
                h,*steps,end=map(json.loads,f)
            stream=list(list(history(steps))[-1])
            pos=obs["draws"]-5+j
            assert pos>=6
            stream[pos],stream[pos+1]=stream[pos+1],stream[pos]
            src=complete("".join(stream),f"order-proof/{i}/{t}")
            prefix=[r["path"] for r in steps[:t]]+free["route"]
            replay=subprocess.check_output([game,h["args"][0],"9","0","formal","nine",weights["original"],"conditional"],
                input=json.dumps(dict(stream=src,prefix=prefix)).encode())
            _,*actual,finish=map(json.loads,replay.splitlines())
            assert finish["status"]=="finish" and finish["pieces"]==len(prefix)
            assert actual[t]["q"]==obs["q"] and actual[t]["rows"]==obs["rows"]
            assert all(r["nodes"]==0 for r in actual)
            subprocess.run([game,"--replay"],input=replay,check=True)
            row["replay"]=dict(seed=h["args"][0],stream=src,prefix=prefix)
            # Does the new witness lose the budget in the original order?
            row["reverse"]=solve(dict(a["obs"],force_first=free["route"][0],budget=limit))
            after=subprocess.check_output([game,"--training-replay"],input=replay)
            child=json.loads(after.splitlines()[t])
            alt={k:child[k] for k in ("swap","after_rows","after_g")}
            pairs=[a,dict(obs=a["obs"],**alt),b,dict(obs=b["obs"],**alt)]
            for arm,path in weights.items():
                vals=subprocess.check_output([solver,"--nine-features",path],
                    input=b"\n".join(json.dumps(s).encode() for s in pairs))
                scores=[opts[k][2] for k,opts in map(json.loads,vals.splitlines())]
                row[arm]=[scores[0]-scores[1],scores[2]-scores[3]]
                if arm!="ordered":
                    assert row[arm][0]==row[arm][1]
        raw=subprocess.check_output([solver,"--nine-features",weights["ordered"]],
            input=b"\n".join(json.dumps(s).encode() for s in (a,b)))
        (k,x),(l,y)=map(json.loads,raw.splitlines())
        assert k==l
        row["estimate_delta"]=y[k][2]-x[k][2]
        row["top_changed"]=min(range(len(x)),key=lambda v:x[v][2])!=min(range(len(y)),key=lambda v:y[v][2])
    return row


if __name__=="__main__":
    rows=[r for c in cases() if (r:=check(*c)) is not None]
    print(Counter(r["status"] for r in rows))
    for group in (False,True):
        s=[r for r in rows if "estimate_delta" in r and (not group or r["recoverable"])]
        if s:
            print(group,len(s),sum(r["estimate_delta"]>0 for r in s),mean(r["estimate_delta"] for r in s),sum(r["top_changed"] for r in s))
    (here/"proof.jsonl.gz").write_bytes(gzip.compress(b"".join(json.dumps(r).encode()+b"\n" for r in rows),mtime=0))
