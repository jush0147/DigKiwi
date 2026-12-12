"""Recover legal before-action choice sets for full archived routes."""
from pathlib import Path
import json, sys, subprocess
from collections import Counter
import numpy as np

HERE=Path(__file__).resolve().parent
DATA=HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_frontier"))
from probe import history, ex


def routes():
    sources=list(history())+ex.load(HERE.parent/"finite9_frontier/data/merge-first.jsonl.gz")
    assert len(sources)==len({r["seed"] for r in sources})==284
    states={}
    paths=[]
    for r in sources:
        n=len(r["labels"][0]["rollouts"])
        ex.audit_labels(r,n)
        for j in range(n):
            forks=[l["rollouts"][j] for l in r["labels"]]
            costs=[len(f["turns"])+len(r["prefix"]) for f in forks]
            for i,f in enumerate(forks):
                assert f["suffix_seed"] is not None and f["finish"]=="finished"
                turns=r["prefix"]+f["turns"]
                assert turns[0]["before"]["garbage"]==9 and sum(t["dug"] for t in turns)==9
                steps=[]
                for t,u in zip(turns,turns[1:]):
                    obs=t["before"]
                    assert len(obs["current_and_next_five"])==6 and not t["added"]
                    bits=tuple(sum(1<<i for i,c in enumerate(row) if c!=".")
                               for row in u["before"]["board_bottom_up"])
                    key=json.dumps(obs,sort_keys=True)
                    idx=states.setdefault(key,len(states))
                    steps.append((idx,"Hold" in t["inputs"],bits))
                paths.append(dict(seed=r["seed"],task=r["task"],world=j,rank=i,
                                  worlds=n,length=costs[i],elite=costs[i]<=14 and costs[i]==min(costs),
                                  steps=steps))
    return [json.loads(k) for k in states],paths


def dump(scratch):
    folder=Path(scratch)
    folder.mkdir(exist_ok=True,parents=True)
    states,paths=routes()
    print(len(states),len(paths),Counter(p["length"] for p in paths),flush=True)
    required=[set() for _ in states]
    for p in paths:
        for i,h,b in p["steps"]:
            required[i].add((h,b))
    offsets=[0]
    matches={}
    features=[]
    for start in range(0,len(states),1000):
        path=folder/"batch.json"
        ex.save(path,[dict(id=str(i),before=states[i],remaining=states[i]["garbage"])
                      for i in range(start,min(start+1000,len(states)))])
        cmd=["prlimit","--cpu=25:30","--",ex.BINARY,"--probe","imitate9",path]
        res=subprocess.run(cmd,cwd=ex.ROOT,capture_output=True,text=True,timeout=90,check=True)
        chunk=[]
        for line in res.stdout.splitlines():
            label,choices=json.loads(line)
            i=int(label)
            assert i==len(offsets)-1 and len(choices)>1
            for j,(h,b,x) in enumerate(choices):
                if (h,tuple(b)) in required[i]:
                    matches[i,h,tuple(b)]=offsets[-1]+j
                chunk.append(x[1:])
            offsets.append(offsets[-1]+len(choices))
        features.append(np.asarray(chunk,dtype=np.float32))
    assert len(offsets)==len(states)+1
    missed=Counter()
    for p in paths:
        sequence=p.pop("steps")
        p["indices"]=[matches.get(k,-1) for k in sequence]
        for k in sequence:
            if k not in matches:
                obs=states[k[0]]
                missed[str((k[1],obs["hold"]==obs["current_and_next_five"][0]))]+=1
    print("missed",missed,"choices",offsets[-1],flush=True)
    ex.save(folder/"routes.json",paths)
    np.savez(folder/"x.npz",offsets=offsets,x=np.concatenate(features))


if __name__=="__main__":
    dump(sys.argv[1])
