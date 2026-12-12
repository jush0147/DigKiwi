"""Reconstruct only the visible snapshot for each BC-4 shortlist."""
from collect import DATA, HERE, JOBS, Path, sys, json, batch, ex
from pool9 import ARCHIVES
import subprocess


def history():
    for tag in ARCHIVES:
        for r in ex.load(HERE.parent/("finite9_"+tag+".jsonl.gz")):
            if r.get("kind","control")=="control":
                r["labels"]=r["labels"][:3]
                yield r
    for path in ["pool/data/external","pool/data/blind-first","merge/data/merge-first","budget/data/merge-first"]:
        yield from ex.load(HERE.parent/("finite9_"+path+".jsonl.gz"))


def load(tag):
    if tag=="test":
        return batch("merge-first","audit")
    rows=list(history())
    assert len(rows)==len({r["seed"] for r in rows})==260
    assert not {s for _,s in JOBS}&{r["seed"] for r in rows}
    return rows


def probe(rows,tag,scratch):
    file=DATA/(tag+"_geometry.json")
    if scratch not in ("audit","reuse"):
        path=Path(scratch)/(tag+"_obs.json")
        path.parent.mkdir(parents=True,exist_ok=True)
        ex.save(path,[dict(id=str(i),before=r["observation"],remaining=r["remaining"]) for i,r in enumerate(rows)])
        cmd=["prlimit","--cpu=200:205","--",ex.BINARY,"--probe","worlds9",path]
        p=subprocess.run(cmd,cwd=ex.ROOT,capture_output=True,text=True,timeout=420)
        if p.returncode:
            raise RuntimeError(p.stderr)
        geometry=[json.loads(line) for line in p.stdout.splitlines()]
        ex.save(file,geometry)
    else:
        geometry=json.loads(file.read_text())
    for i,(q,r) in enumerate(zip(geometry,rows,strict=True)):
        assert int(q["id"])==i
        for a,b in zip(q["candidates"],r["labels"],strict=True):
            assert a["rating"]==b["forecast_rating"] and a["inputs"]==b["inputs"]
    return geometry


if __name__=="__main__":
    tag,scratch=sys.argv[1:]
    geom=probe(load(tag),tag,scratch)
    print(len(geom),sum(q["frontier_and_overlap_cpu_ns"] for q in geom)/1e9)
