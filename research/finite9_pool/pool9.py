"""Source-disjoint native shortlist data for full finite 9L."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
from statistics import mean, stdev

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.path.insert(0,str(HERE.parent/"finite9_divergence"))
import experiment as ex

ex.PLAN.update(order_seed=571839,budget={"collect":{"cpu":55,"wall":130},"game":{"cpu":25,"wall":75}})
BASE = {"fresh9":10621789211,"cap9":10652678109}
# The existing collector chooses prefix length by bits 14..15. Balance all four.
CASES = [(t,BASE[t]+i*16384) for i in range(8) for t in BASE]
ARCHIVES = ("rank/data/fit","rank/data/diagnostic","rank/data/diverse",
            "divergence/data/fit","divergence/data/diagnostic")


def collect(scratch):
    file=DATA/"external.jsonl.gz"
    if scratch!="audit":
        folder=Path(scratch)
        folder.mkdir(parents=True,exist_ok=True)
        def worker(case):
            t,s=case
            dest=folder/f"{s}.json"
            if not dest.exists():
                r=ex.call("collect",["--rank-collect",t,s,4])
                assert (r["task"],r["seed"])==case and len(r["labels"])==3
                ex.audit_labels(r,4)
                ex.save(dest,r)
        ex.execute(CASES[:4],worker,4)
        elapsed=sum(json.loads((folder/f"{s}.json").read_text())["cpu_ticks"] for _,s in CASES[:4])/100
        print("pilot CPU",elapsed,flush=True)
        assert elapsed<=145
        ex.execute(CASES[4:],worker,4)
        with gzip.open(file,"wt") as f:
            for _,s in CASES:
                print(json.dumps(json.loads((folder/f"{s}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(file)
    assert [(r["task"],r["seed"]) for r in rows]==CASES
    return rows


def compact(r,tag):
    labels=r["labels"][:3]
    assert len(labels)==3 and [l["features"][0] for l in labels]==[0,1,2]
    n=len(labels[0]["costs"])
    ex.audit_labels(dict(r,labels=labels),n)
    assert all(l["rollouts"][0]["suffix_seed"] is not None for l in labels)
    assert all(f["turns"][0]["before"]==r["observation"] for l in labels for f in l["rollouts"])
    result=dict(origin=tag,seed=r["seed"],task=r["task"],lock=len(r["prefix"])+1,
                observation=r["observation"],worlds=[f["suffix_seed"] for f in labels[0]["rollouts"]],
                candidates=[])
    for l in labels:
        d=[x-y for x,y in zip(l["costs"],labels[0]["costs"],strict=True)]
        result["candidates"].append(dict(inputs=l["inputs"],features=l["features"],rating=l["forecast_rating"],
            costs=l["costs"],delta=d,average=mean(d),se=stdev(d)/n**0.5,
            outcomes=[f["finish"] for f in l["rollouts"]]))
    return result


def history():
    rows=[]
    for tag in ARCHIVES:
        path=HERE.parent/("finite9_"+tag+".jsonl.gz")
        for r in ex.load(path):
            if r.get("kind","control")=="control":
                rows.append(compact(r,tag))
    assert len(rows)==len({r["seed"] for r in rows})==200
    assert not {r["seed"] for r in rows}&{s for _,s in CASES}
    return rows


if __name__=="__main__":
    if sys.argv[1]=="history":
        ex.save(DATA/"train.json",history())
    else:
        raw=collect(sys.argv[1])
        external=[compact(r,"external") for r in raw]
        ex.save(DATA/"external.json",external)
        print("CPU",sum(r["cpu_ticks"] for r in raw)/100)
