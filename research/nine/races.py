"""One formal attempt each. Stagger order within every CPU worker group."""
import hashlib
import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent/"route_fit"))
from validate import race

weights = dict(base=None,nine=folder/"nine.json")
n_test = 120


def key(i,test=True):
    assert test
    return str(int.from_bytes(hashlib.sha256(f"digkiwi/nine-v1/test/{i}".encode()).digest()[:8],"big"))


def play(i):
    for arm in (("base","nine") if i%2==0 else ("nine","base")):
        race(folder/"test"/f"{i:03}-{arm}.gz",key(i),arm,weights[arm])


if __name__=="__main__":
    shard = int(sys.argv[2])
    assert 0<=shard<20
    assert hashlib.sha256(weights["nine"].read_bytes()).hexdigest()==json.loads((folder/"fit.json").read_text())["sha256"]
    (folder/"test").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,range(6*shard,6*shard+6)))
