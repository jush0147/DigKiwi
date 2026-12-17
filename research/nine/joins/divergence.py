"""Offline diagnostic. Can the other first lock rejoin this actual two-lock path?"""
import gzip
import json
import subprocess
from mine_joins import here,train

def game(i,arm):
    with gzip.open(here/"games"/f"{i:02}-{arm}.gz") as f:
        h,*t,end=map(json.loads,f)
    assert end["status"]=="finish"
    return train.replay(h["args"][0],t)[1]


def rejoin(route,other,j):
    if j+2>=len(route):
        return None
    s=route[j]
    payload=json.dumps(dict(s,goal=route[j+2]["obs"])).encode()
    _,_,alts=json.loads(subprocess.check_output([train.binary,"--nine-joins"],input=payload))
    return dict(count=len(alts),other_matches=any(a["swap"]==other[j]["swap"] and
                a["rows"]==other[j]["after_rows"] for a in alts))


results=[]
for r in json.loads((here/"results.json").read_text()):
    if r["first_change"] is None:
        continue
    a,b=[game(r["i"],arm) for arm in ("original","joined")]
    j=r["first_change"]-1
    assert a[j]["obs"]==b[j]["obs"]
    same=next((k+1 for k in range(j+1,min(len(a),len(b))) if a[k]["obs"]==b[k]["obs"]),None)
    results.append(dict(i=r["i"],turn=j+1,delta=len(b)-len(a),same_before_turn=same,
                        to_original=rejoin(a,b,j),to_joined=rejoin(b,a,j)))
(here/"divergence.json").write_text(json.dumps(results,indent=2)+"\n")
for r in results:
    print(r)

# On game 14 the new opening of the pair could still follow the old route.
a,b=game(14,"original"),game(14,"joined")
j=5
with gzip.open(here/"games/14-original.gz") as f:
    seed=json.loads(next(f))["args"][0]
payload=json.dumps(dict(a[j],goal=a[j+2]["obs"])).encode()
_,_,alts=json.loads(subprocess.check_output([train.binary,"--nine-joins"],input=payload))
alt=next(x for x in alts if (x["swap"],x["rows"])==(b[j]["swap"],b[j]["after_rows"]))
route=dict(seed=seed,prefix=[s["keys"] for s in b[:j+1]],
           suffix=[alt["keys"][1]]+[s["keys"] for s in a[j+2:]],shorter=len(a))
assert len(b)==len(a)-1
subprocess.run([train.binary.parent/"astra_9l","--replay-finite-route"],
               input=json.dumps(route).encode(),check=True)
(here/"14-rejoin.json").write_text(json.dumps(route,indent=2)+"\n")
