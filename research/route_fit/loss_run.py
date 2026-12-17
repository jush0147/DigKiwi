"""Four frozen models. Each arm plays once per source in balanced order."""
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from validate import out,race

folder = out/"loss"
weights = dict(base=None,joint=out/"multi/small.txt",imitate=folder/"imitate.txt",cost=folder/"cost.txt")
n_test = 120


def key(i,test=True):
    assert test
    return str(int.from_bytes(hashlib.sha256(f"kiwi-objectives-v5/test/{i}".encode()).digest()[:8],"big"))


def run(i):
    for j in (0,1,3,2):
        arm = list(weights)[(j+i)%4]
        race(folder/"test"/f"{i:03}-{arm}.gz",key(i),"base" if arm=="base" else "trained",weights[arm])


if __name__=="__main__":
    shard = int(sys.argv[2])
    assert 0<=shard<20
    meta = json.loads((folder/"fit.json").read_text())
    for name,path in weights.items():
        if path:
            assert hashlib.sha256(path.read_bytes()).hexdigest()==meta[name]["sha256"]
    (folder/"test").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(run,range(6*shard,6*shard+6)))
