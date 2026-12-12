"""Screen archived whole-game improvements on paired unseen bag suffixes."""
import gzip
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
sys.path.insert(0, str(HERE.parent / "finite9_divergence"))
import experiment as ex
from run import audit_labels

ex.PLAN.update(order_seed=103875, budget={"pair": {"cpu": 44, "wall": 100}})
OFFSETS = {"screen": [2000], "confirm": [3000, 3010, 3020]}
N = 4


def cases():
    selected = {}
    for exp in ("value", "balance"):
        for phase in ("develop", "heldout"):
            folder = HERE.parent / ("finite9_" + exp) / "data"
            rows = ex.load(folder / (phase + ".jsonl.gz"))
            base = {r["seed"]:r for r in rows if r["arm"] == "base"}
            for row in rows:
                s = row["seed"]
                a, b = base[s]["turns"], row["turns"]
                if len(b) >= len(a) or row["finish"] != "finished":
                    continue
                i = next(i for i,(x,y) in enumerate(zip(a,b)) if x["inputs"] != y["inputs"])
                assert a[i]["before"] == b[i]["before"]
                if i >= 10 or a[i]["before"]["garbage"] < 5:
                    continue
                model = folder / (row["arm"]+".txt")
                assert hashlib.sha256(model.read_bytes()).hexdigest() == row["model_sha256"]
                c = dict(task=row["task"], seed=s, lock=i+1, model=str(model.relative_to(ex.ROOT)),
                         observation=a[i]["before"], prefix=[t["inputs"] for t in a[:i]],
                         actions=[a[i]["inputs"], b[i]["inputs"]], discovery=[len(a),len(b)])
                if s not in selected or (len(b),c["model"]) < (selected[s]["discovery"][1],selected[s]["model"]):
                    selected[s] = c
    return selected


def check(r,c,offset):
    assert all(r[k]==c[k] for k in ("seed","task","lock","observation"))
    assert [t["inputs"] for t in r["prefix"]] == c["prefix"]
    assert r["world_offset"] == offset
    audit_labels(r,N)
    if r["labels"]:
        assert [l["inputs"] for l in r["labels"]] == c["actions"]


def run(phase, sources, scratch):
    path = DATA / (phase+".jsonl.gz")
    jobs = [(s,o) for s in sorted(sources) for o in OFFSETS[phase]]
    if scratch != "audit":
        work = Path(scratch)
        work.mkdir(parents=True,exist_ok=True)
        def worker(job):
            s,o = job
            c = sources[s]
            dest = work / f"{s}_{o}.json"
            if not dest.exists():
                r = ex.call("pair",["--9l-route-pair",c["task"],s,"actual",c["lock"],N,c["model"],o])
                check(r,c,o)
                ex.save(dest,r)
        ex.execute(jobs,worker,4)
        with gzip.open(path,"wt") as f:
            for s,o in jobs:
                print(json.dumps(json.loads((work/f"{s}_{o}.json").read_text()),separators=(",",":")),file=f)
    rows = ex.load(path)
    result = {}
    for r,(s,o) in zip(rows,jobs,strict=True):
        check(r,sources[s],o)
        if not r["labels"]:
            continue
        a,b = r["labels"]
        d = result.setdefault(s,[])
        d.extend(y-x for x,y in zip(a["costs"],b["costs"],strict=True))
    print(phase, "cpu",sum(r["cpu_ticks"] for r in rows)/100, result,flush=True)
    return result, rows


if __name__ == "__main__":
    scratch = sys.argv[1]
    sources = cases()
    print(len(sources),flush=True)
    screen,rows = run("screen",sources,scratch)
    winners = sorted((s for s,d in screen.items() if mean(d)<=-0.5),key=lambda s:(mean(screen[s]),s))[:6]
    confirm,extra = run("confirm",{s:sources[s] for s in winners},scratch)
    assert set(confirm)==set(winners)
    tails = [f["suffix_seed"] for r in rows+extra if r["labels"] for f in r["labels"][0]["rollouts"]]
    assert None not in tails and len(tails)==len(set(tails))
    stable = [s for s in winners if mean(confirm[s])<=-0.5 and sum(v<0 for v in confirm[s])>sum(v>0 for v in confirm[s])]
    summary = dict(sources=sources,screen=screen,winners=winners,confirm=confirm,stable=stable)
    if scratch=="audit":
        assert json.loads((DATA/"selection.json").read_text())==json.loads(json.dumps(summary))
    else:
        ex.save(DATA/"selection.json",summary)
    print("stable",stable)
