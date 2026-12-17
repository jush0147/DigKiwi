"""Check a known Deep trajectory, reject malformed rollout logs, replay certificates."""
import json,gzip,copy,subprocess
from score import audit,common
from play import folder,binary,seed,count

def read(path):
    return list(map(json.loads,gzip.open(path)))

def reject(fn,*args):
    try:fn(*args)
    except AssertionError:return
    raise RuntimeError("invalid sample accepted")

old=read(folder.parent/"scale/raw/00-9-deep.gz")
sample=read(folder/"pilot/00-M.gz")
assert sample[-1]==old[-1]
assert all({k:v for k,v in t.items() if k!="layer"}==r
           for t,r in zip(sample[1:-1],old[1:-1],strict=True))
for a in "DKME":
    game=read(folder/"pilot"/f"00-{a}.gz")
    audit(a,game[1:-1])
    replay=subprocess.check_output([binary,"--replay"],input=gzip.decompress(
        (folder/"pilot"/f"00-{a}.gz").read_bytes()))
    for r in map(json.loads,replay.splitlines()):
        assert r["actual"]==game[r["lock"]]["layer"]["pick"]
bad=copy.deepcopy(sample[1])
bad["layer"]["queues"][0][7:9]=[0,0]
reject(audit,"M",[bad])
bad=copy.deepcopy(sample[1])
bad["layer"]["pick"]=bad["layer"]["rank"][1][0]
reject(audit,"M",[bad])
bad=copy.deepcopy(sample[1])
bad["layer"]["queues"][0][9:11]=reversed(bad["layer"]["queues"][0][9:11])
reject(common,sample[1],bad)
seeds={seed(i) for i in range(count)}
for directory in ("test","scale/raw","once/games","self/raw","order/raw","joins/raw","setloss/raw"):
    for p in (folder.parent/directory).glob("*.gz"):
        with gzip.open(p) as f:
            h=json.loads(next(f))
            if isinstance(h,dict) and "args" in h:assert h["args"][0] not in seeds
for j,r in enumerate([json.loads((folder/"pilot/diagnostic.json").read_text()),*read(folder/"boundary.jsonl.gz")]):
    i=r["index"]
    src=folder/("pilot" if j==0 else "raw")
    h,*ts,end=read(src/f'{i:02}-{r["long"]}.gz')
    assert len(r["witness"])<=r["target"]
    req=dict(seed=h["args"][0],prefix=[],suffix=r["witness"],ids=True,shorter=len(r["witness"]))
    ids=list(map(json.loads,subprocess.check_output([binary,"--replay-finite-route"],
        input=json.dumps(req).encode()).splitlines()))
    assert ids==r["ids"]
    n=r["earliest"]-1
    assert r["witness"][:n]==[t["path"] for t in ts[:n]]
    assert r["latest"]==r["target"] or any(t["prefix"]==r["latest"] and t["status"]=="PROVED-UNSAT" for t in r["tests"])
print("Pilot, negative controls and witness replays passed")
