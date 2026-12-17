"""One CPU race per frozen model per new source."""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from validate import out,race

folder = out/"reg"
weights = dict(base=None,small=out/"multi/small.txt",selected=folder/"selected.txt")
n_test = 96


def key(i,test=True):
    assert test
    return str(int.from_bytes(hashlib.sha256(f"kiwi-reg-v4/test/{i}".encode()).digest()[:8],"big"))


def run(i):
    arms = list(weights)
    k = i%3
    for arm in arms[k:]+arms[:k]:
        race(folder/"test"/f"{i:03}-{arm}.gz",key(i),"base" if arm=="base" else "trained",weights[arm])


if __name__=="__main__":
    shard = int(sys.argv[2])
    assert 0<=shard<16
    meta = json.loads((folder/"cv.json").read_text())
    assert hashlib.sha256(weights["selected"].read_bytes()).hexdigest()==meta["selected"]["sha256"]
    (folder/"test").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(run,range(6*shard,6*shard+6)))
