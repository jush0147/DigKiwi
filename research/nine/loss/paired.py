"""Frozen pilot: 16 matched full 9L starts, same weights and samples, no tuning."""
import gzip
import hashlib
import json
import os
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from collections import Counter

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/"route_fit"))
from validate import race

def play(i):
    seed = str(int.from_bytes(hashlib.sha256(f"nine-loss-mean-v1/{i}".encode()).digest()[:8],"big"))
    row = dict(index=i,seed=seed)
    os.environ.pop("NINE_TRACE_ROOTS",None)
    for arm in (["nine","mean"] if i%2==0 else ["mean","nine"]):
        os.environ.pop("NINE_DS_MEAN_ONLY",None)
        if arm == "mean":
            os.environ["NINE_DS_MEAN_ONLY"]="1"
        path = here/"games"/f"{i:02}-{arm}.gz"
        race(path,seed,"nine",here.parent/"nine.json")
        h,*turns,end = map(json.loads,gzip.open(path))
        assert h["args"][:5]==[seed,"9","0","formal","nine"]
        assert h["sha256"] == hashlib.sha256((here.parent/"nine.json").read_bytes()).hexdigest()
        row[arm]=dict(cpu_s=h["cpu_s"],nodes=sum(t["nodes"] for t in turns),**end)
        row[arm]["score"]=end["pieces"] if end["status"]=="finish" else 49
    print(i,row["nine"]["score"],row["mean"]["score"],flush=True)
    return row

if __name__ == "__main__":
    (here/"games").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(play,range(16)))
    (here/"paired.json").write_text(json.dumps(rows,indent=2)+"\n")
    for a in ("nine","mean"):
        print(a,Counter(r[a]["score"] for r in rows),sum(r[a]["cpu_s"] for r in rows),
              sum(r[a]["score"] for r in rows)/16)
