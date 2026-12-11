"""Offline mining. Only completed, replayed strict improvements replace an incumbent."""
import gzip
import json
from pathlib import Path
import resource
import subprocess
import sys

out = Path(__file__).resolve().parent
panel = out.parent/"real_preview"/"fresh"
bin_dir = Path(sys.argv[1]).resolve()
game = bin_dir/"astra_9l"
solver = bin_dir/"known_window"
public = ("rows","g","deadline","cur","q","hold")

def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime

def run(args, obj):
    return subprocess.check_output(args,input=json.dumps(obj).encode())

def read(raw):
    header, *turns, end = map(json.loads,raw.splitlines())
    assert end["status"]=="finish" and end["pieces"]==len(turns)
    subprocess.run([game,"--replay"],input=raw,check=True)
    return header["args"][0],turns

def solve(i):
    started = cpu()
    seed,base = read(gzip.open(panel/f"{i:03}-formal.gz").read())
    first = {k:base[0][k] for k in public}
    locks = json.loads(run([game,"--opening-locks"],first))
    best = [t["path"] for t in base]
    changes, attempts, checks = [], [], {}
    def offer(paths, method):
        nonlocal best
        if len(paths)>=len(best):
            return
        run([game,"--replay-finite-route"],dict(seed=seed,prefix=[],suffix=paths,shorter=len(paths)))
        changes.append(dict(method=method,previous=len(best),pieces=len(paths),paths=paths))
        best = paths

    def inspect(turns,method):
        paths = [t["path"] for t in turns]
        offer(paths,method)
        for t,row in enumerate(turns):
            # Even a dig on every remaining lock could only tie the incumbent.
            if t+row["g"]>=len(best):
                break
            if not row["hold"] or row["g"]>6 or set(row["deadline"])!={" "}:
                continue
            obs = {k:row[k] for k in public}
            key = json.dumps(obs,sort_keys=True)
            if key not in checks:
                reply = json.loads(run([solver,"--bounded-finish"],obs))
                checks[key] = dict(observation=obs,**reply)
            answer = checks[key]
            if answer["route"]:
                offer(paths[:t]+answer["route"],dict(**method,exact_from=t))
    for arm in ("formal","preview512"):
        source,turns = read(gzip.open(panel/f"{i:03}-{arm}.gz").read())
        assert source==seed and all(turns[0][k]==first[k] for k in public)
        inspect(turns,dict(arm=arm))

    # Also branch after each of the first three actual baseline placements.
    # A branch enumerates only the state observable at its own lock.
    branches = []
    for t in range(4):
        obs = {k:base[t][k] for k in public}
        options = locks if t==0 else json.loads(run([game,"--opening-locks"],obs))
        branches.append(options)
    for t,options in enumerate(branches):
        for n,lock in enumerate(options):
            start = cpu()
            prefix = [r["path"] for r in base[:t]] + [lock["path"]]
            raw = run([game,seed,"9",str(len(prefix)),"visible","base","fork9"],prefix)
            source,turns = read(raw)
            assert source==seed and turns[t]["path"]==lock["path"]
            assert all(turns[t][k]==base[t][k] for k in public)
            inspect(turns,dict(arm="visible",branch=t,opening=n))
            attempts.append(dict(branch=t,opening=n,seconds=cpu()-start,paths=[r["path"] for r in turns]))
    record = dict(index=i,seed=seed,original=[r["path"] for r in base],best=best,
                  changes=changes,locks=branches,attempts=attempts,checks=list(checks.values()),
                  cpu_seconds=cpu()-started)
    dest = out/"raw"
    dest.mkdir(exist_ok=True)
    (dest/f"{i:03}.gz").write_bytes(gzip.compress(json.dumps(record).encode(),mtime=0))
    print(i,len(base),len(best),len(locks),len(checks),record["cpu_seconds"],flush=True)

if __name__=="__main__":
    for index in map(int,sys.argv[2:]):
        solve(index)
