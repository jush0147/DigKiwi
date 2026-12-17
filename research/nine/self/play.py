"""Standalone Nine self-play. No selection within a test game."""
import hashlib
import json
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parent))
from races import race,weights as v1
n_train,n_test = 320,80
train = dict.fromkeys(("nine","resample","double"),v1["nine"])
weights = dict(base=None,nine=v1["nine"],student=folder/"student.json",prior_deep=v1["nine"],deep=folder/"student.json")
stage = sys.argv[2] if len(sys.argv)>2 else None


def key(i,test=True):
    tag = "test" if test else "train"
    return str(int.from_bytes(hashlib.sha256(f"digkiwi/nine-self-v2/{tag}/{i}".encode()).digest()[:8],"big"))


def play(i):
    arms = weights if stage=="test" else train
    order = list(arms)
    k = i%len(order)
    for arm in order[k:]+order[:k]:
        race(folder/stage/f"{i:03}-{arm}.gz",key(i,stage=="test"),
             {"student":"nine","prior_deep":"deep"}.get(arm,arm),arms[arm])


if __name__=="__main__":
    shard = int(sys.argv[3])
    assert stage in ("train","test") and 0<=shard<20
    for path in set((weights if stage=="test" else train).values())-{None}:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==json.loads((path.parent/"fit.json").read_text())["sha256"]
    (folder/stage).mkdir(exist_ok=True)
    n = (n_test if stage=="test" else n_train)//20
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,range(shard*n,(shard+1)*n)))
