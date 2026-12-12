"""Reconstruct PIMC score vectors from legal snapshots, without outcome data."""
from pathlib import Path
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
POOL = HERE.parent/"finite9_pool"
sys.path.insert(0,str(POOL))
from pool9 import ex
TRAIN, CHECK = [json.loads((POOL/"data"/(tag+".json")).read_text()) for tag in ("train","external")]


def extract(folder):
    rows=TRAIN+CHECK
    assert len({r["seed"] for r in rows})==len(rows)==216
    file=DATA/"scores.json"
    if folder!="audit":
        out=Path(folder)
        out.mkdir(exist_ok=True,parents=True)
        def worker(i):
            path=out/f"{i}.json"
            obs=[dict(id=str(j),before=r["observation"],remaining=r["observation"]["garbage"])
                 for j,r in enumerate(rows) if j%4==i]
            ex.save(path,obs)
            cmd=["prlimit","--cpu=90:95","--",ex.BINARY,"--probe","worlds9",path]
            run=subprocess.run(cmd,cwd=ex.ROOT,capture_output=True,text=True,timeout=170)
            if run.returncode:
                raise RuntimeError(run.stderr)
            return [json.loads(line) for line in run.stdout.splitlines()]
        with ThreadPoolExecutor(max_workers=4) as pool:
            scores=sorted(sum(pool.map(worker,range(4)),[]),key=lambda q:int(q["id"]))
        ex.save(file,scores)
    else:
        scores=json.loads(file.read_text())
    for j,(r,q) in enumerate(zip(rows,scores,strict=True)):
        assert q["id"]==str(j)
        for a,b in zip(r["candidates"],q["candidates"],strict=True):
            assert a["inputs"]==b["inputs"] and a["rating"]==b["rating"],(j,a["inputs"],b)
            if b["sampled"]:
                assert len(b["sampled"][1])==4
    return scores


if __name__=="__main__":
    scores=extract(sys.argv[1])
    from collections import Counter
    print(Counter(sum(c["sampled"] is not None for c in q["candidates"]) for q in scores))
