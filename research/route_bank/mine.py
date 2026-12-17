"""Training only. All candidates are generated separately from offline certification."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent/"incumbent"))
from search import run, read, game, solver, cpu, public

def source(i):
    return str(int.from_bytes(hashlib.sha256(f"digkiwi/train-full-v1/{i}".encode()).digest()[:8],"big"))

def complete(seed, mode, prefix=None):
    args = [game,seed,"9",str(len(prefix or [])),mode,"base"]
    if prefix is not None:
        args.append("fork9")
    raw = run(["prlimit","--cpu=360:360","--",*args],prefix)
    header,*turns,end = map(json.loads,raw.splitlines())
    if end["status"]!="finish":
        assert mode!="formal"
        return None
    assert header["args"]==list(map(str,args[1:])) and len(turns)==end["pieces"]
    return turns

def certify(turns, budget):
    stream = []
    for row in turns:
        q = [row["cur"],*row["q"]]
        extra = row["draws"]-len(stream)
        stream.extend(q[-extra:])
        assert stream[-6:]==q
    query = dict(rows=turns[0]["rows"],stream=stream,hold=None,witness=budget,limit=8_000_000)
    return json.loads(run([solver,"--offline-lower"],query))

def mine(i):
    path = out/"raw"/f"{i:04}.gz"
    if path.exists():
        return
    start = cpu()
    seed = source(i)
    baseline = complete(seed,"formal")
    base_s = cpu()-start
    best = baseline
    changes, attempts = [], []
    def offer(turns,method):
        nonlocal best
        if turns is None:
            attempts.append([method,None])
            return
        attempts.append([method,len(turns)])
        if len(turns)>=len(best):
            return
        assert all(turns[0][k]==baseline[0][k] for k in public)
        paths = [row["path"] for row in turns]
        run([game,"--replay-finite-route"],dict(seed=seed,prefix=[],suffix=paths,shorter=len(paths)))
        best = turns
        changes.append(dict(method=method,paths=paths))

    offer(complete(seed,"preview512"),["preview512"])
    for t in (0,1):
        obs = {k:baseline[t][k] for k in public}
        options = json.loads(run([game,"--opening-locks"],obs))
        for j,lock in enumerate(options):
            prefix = [r["path"] for r in baseline[:t]]+[lock["path"]]
            turns = complete(seed,"visible",prefix)
            if turns:
                assert all(turns[t][k]==baseline[t][k] for k in public)
            offer(turns,["visible",t,j])
    search_s = cpu()-start-base_s
    proof = certify(baseline,len(best))
    assert proof["lower"]<=len(best)
    record = dict(index=i,seed=seed,original=baseline,improved=best if changes else None,
                  attempts=attempts,changes=changes,proof=proof,base_s=base_s,search_s=search_s,
                  total_s=cpu()-start)
    path.parent.mkdir(exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(record,separators=(",",":")).encode(),mtime=0))
    os.replace(tmp,path)
    print(i,len(baseline),len(best),proof["lower"],len(attempts),round(cpu()-start,1),flush=True)

if __name__=="__main__":
    first,stop = map(int,sys.argv[2:4])
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(mine,range(first,stop)))
