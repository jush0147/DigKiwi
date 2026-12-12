"""Matched full 9L continuation trials. No outcome-dependent substitutions."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import random
import resource
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1]/"actual_moves"))
from audit import history

game = Path(sys.argv[1]).resolve()/"astra_9l"
model = here.parent/"nine.json"
cases = [188,254,25,161]
ranking = {r["index"]:r for r in json.loads((here.parent/"loss/ranking.json").read_text())}
pieces = "IOTSZJL"


def complete(prefix, tag):
    rng = random.Random(int.from_bytes(hashlib.sha256(tag.encode()).digest(),"big"))
    while len(prefix)<56:
        tail = prefix[len(prefix)//7*7:]
        bag = [p for p in pieces if p not in tail]
        rng.shuffle(bag)
        prefix += "".join(bag)
    return prefix


def plan(i,j):
    with gzip.open(here.parent/"self/train"/f"{i:03}-nine.gz") as f:
        header,*base,end = map(json.loads,f)
    assert header["sha256"]==hashlib.sha256(model.read_bytes()).hexdigest()
    n = ranking[i]["audited_turn"]
    seen = list(history(base))
    tag = f"nine-conditional-v1/{i}/{j}"
    q = complete(seen[-1] if j==-1 else seen[n-1],tag)
    common = [s["path"] for s in base[:n-1]]
    return header["args"][0],base,n,q,common


def run(job):
    i,j,arm = job
    seed,base,n,q,common = plan(i,j)
    path = here/"raw"/f"{i}-{j}-{arm}.gz"
    if arm=="second":
        assert i==161
        candidate = json.loads((here/"shortlist.json").read_text())[1]
        assert candidate["rank"]==2 and candidate["route"]
        action = candidate["path"]
    else:
        assert arm in ("original","alternative")
        action = base[n-1]["path"] if arm=="original" else ranking[i]["action"]
    prefix = common + [action]
    if not path.exists():
        args = [game,seed,"9","0","formal","nine",model,"conditional"]
        start = resource.getrusage(resource.RUSAGE_CHILDREN)
        raw = subprocess.check_output(["prlimit","--cpu=90:90","--",*args],
            input=json.dumps(dict(stream=q,prefix=prefix)).encode())
        stop = resource.getrusage(resource.RUSAGE_CHILDREN)
        first,body = raw.split(b"\n",1)
        head = dict(json.loads(first),cpu_s=stop.ru_utime+stop.ru_stime-start.ru_utime-start.ru_stime,
                    forced=prefix,sha256=hashlib.sha256(model.read_bytes()).hexdigest())
        raw = json.dumps(head).encode()+b"\n"+body
    else:
        raw = gzip.decompress(path.read_bytes())
    h,*turns,end = map(json.loads,raw.splitlines())
    assert h["args"][:5]==[seed,"9","0","formal","nine"] and h["stream"]==q
    assert h["forced"]==prefix and h["sha256"]==hashlib.sha256(model.read_bytes()).hexdigest()
    assert [s["path"] for s in turns[:n]]==prefix
    for s,t in zip(turns[:n],base[:n]):
        assert all(s[k]==t[k] for k in t if k not in ("nodes","path"))
    assert q.startswith(list(history(turns))[-1])
    assert all((s["nodes"]==0)==(s["turn"]<n) for s in turns)
    if j==-1:
        assert turns[n:]==base[n:]
    assert end["status"] in ("finish","cap")
    subprocess.run([game,"--replay" if end["status"]=="finish" else "--replay-cap"],input=raw,check=True)
    if not path.exists():
        path.write_bytes(gzip.compress(raw,mtime=0))
    return dict(i=i,j=j,arm=arm,cpu_s=h["cpu_s"],nodes=sum(s["nodes"] for s in turns),
                score=end["pieces"] if end["status"]=="finish" else 49,**end)


if __name__=="__main__":
    for k in ("NINE_TRACE_ROOTS","NINE_DS_MEAN_ONLY"):
        os.environ.pop(k,None)
    (here/"raw").mkdir(exist_ok=True)
    if sys.argv[2:]==["second"]:
        with ProcessPoolExecutor(2) as pool:
            rows = list(pool.map(run,[(161,j,"second") for j in range(12)]))
        (here/"second.json").write_text(json.dumps(rows,indent=2)+"\n")
        sys.exit(0)
    with ProcessPoolExecutor(4) as pool:
        for phase,indices in [("control",[-1]),("pilot",range(4)),("validation",range(4,12))]:
            jobs = []
            for j in indices:
                for k,i in enumerate(cases):
                    arms = ["original"] if j<0 else ["original","alternative"][::(-1)**(k+j)]
                    jobs.extend((i,j,a) for a in arms)
            rows = list(pool.map(run,jobs))
            print(phase,len(rows),sum(r["cpu_s"] for r in rows),flush=True)
            (here/f"{phase}.json").write_text(json.dumps(rows,indent=2)+"\n")
