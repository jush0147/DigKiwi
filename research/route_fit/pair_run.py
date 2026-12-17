"""Frozen 523 training races and 64 new matched three-way races."""
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from recall import panel
from validate import race, out

folder = out/"v2"
model = folder/"route-v2.txt"


def source_key(i, test):
    prefix = "kiwi-route-pair-v2/test/" if test else "digkiwi/train-full-v1/"
    return str(int.from_bytes(hashlib.sha256((prefix+str(i)).encode()).digest()[:8],"big"))


def run(task):
    i,test = task
    seed = source_key(i,test)
    if not test:
        race(folder/"recall"/f"{i:04}.gz",seed,"trained",model)
        return
    arms = [("base",None),("v1",out/"route-v1.txt"),("v2",model)]
    k = i%3
    for arm,weight in arms[k:]+arms[:k]:
        race(folder/"test"/f"{i:03}-{arm}.gz",seed,"base" if weight is None else "trained",weight)


if __name__=="__main__":
    for sub in ("test","recall"):
        (folder/sub).mkdir(exist_ok=True)
    shard = int(sys.argv[2])
    assert 0<=shard<20
    tasks = [(i,True) for i in range(shard,64,20)]
    tasks += [(i,False) for i in sorted(panel())[shard::20]]
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(run,tasks))
