"""Frozen multi-route experiment: 96 fresh games and 120 training checks."""
import gzip
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from recall import panel
from validate import race, out

folder = out/"multi"
weights = dict(base=None,v1=out/"route-v1.txt",small=folder/"small.txt",wide=folder/"wide.txt")
n_test = 96


def key(i,test):
    prefix = "digkiwi/routes-multi-v3/test/" if test else "digkiwi/train-full-v1/"
    return str(int.from_bytes(hashlib.sha256((prefix+str(i)).encode()).digest()[:8],"big"))


def groups():
    ties = sorted(r["index"] for r in map(json.loads,gzip.open(out.parent/"fork_audit/ties.jsonl.gz")))
    data = panel()
    clean = [i for i,r in data.items() if r["saved"]=="0"]
    assert len(set(ties))==80 and len(clean)==175 and set(ties).isdisjoint(clean)
    controls = sorted(clean,key=lambda i:hashlib.sha256(f"multi-control/{i}".encode()).digest())[:40]
    return ties,controls


def play(task):
    i,test = task
    arms = list(weights) if test else ["small","wide"]
    k = i%len(arms)
    for arm in arms[k:]+arms[:k]:
        target = folder/("test" if test else "recall")/f"{i:03}-{arm}.gz"
        race(target,key(i,test),"base" if arm=="base" else "trained",weights[arm])


if __name__=="__main__":
    for sub in ("test","recall"):
        (folder/sub).mkdir(exist_ok=True)
    shard = int(sys.argv[2])
    assert 0<=shard<20
    ties,controls = groups()
    tasks = [(i,True) for i in range(shard,n_test,20)]
    tasks += [(i,False) for i in (ties+controls)[shard::20]]
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,tasks))
