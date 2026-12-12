"""Repeat the deployed alternatives, blind to win/loss when selecting cases."""
import gzip
import hashlib
from statistics import mean
from extract import DATA,ex,sys,Path,json

OFFSET=5700
N=6
ex.PLAN["budget"]["retest"]={"cpu":70,"wall":180}


def anchors(rows):
    baseline={g["seed"]:g for g in rows if g["arm"]=="base"}
    offers={}
    for g in rows:
        for j,t in enumerate(g["turns"]):
            d=t.get("rerank")
            if d and d["chosen_rank"]:
                s=g["seed"]
                a=baseline[s]
                assert a["turns"][j]["before"]==t["before"]
                key=(s,j+1,d["chosen_rank"])
                c=offers.setdefault(key,dict(task=g["task"],seed=s,lock=j+1,rank=d["chosen_rank"],
                    observation=t["before"],prefix=[u["inputs"] for u in g["turns"][:j]],
                    actions=[a["turns"][j]["inputs"],t["inputs"]],arms=[]))
                assert c["actions"][1]==t["inputs"]
                c["arms"].append(g["arm"])
    return [offers[k] for k in sorted(offers,key=lambda k:hashlib.sha256(str(k).encode()).digest())]


def run(scratch):
    offers=anchors(ex.load(DATA/"games.jsonl.gz"))
    cases=offers[:8]
    path=DATA/"repeat.jsonl.gz"
    print("Changed contexts",len(offers),"testing",len(cases),flush=True)
    if scratch!="audit":
        folder=Path(scratch)
        folder.mkdir(exist_ok=True,parents=True)
        def work(i):
            c=cases[i]
            file=folder/f"{i}.json"
            if not file.exists():
                row=ex.call("retest",["--9l-label-context",c["task"],c["seed"],"actual",c["lock"],N,c["rank"],OFFSET])
                ex.audit_labels(row,N)
                ex.save(file,row)
        ex.execute(range(len(cases)),work,4)
        with gzip.open(path,"wt") as f:
            for i in range(len(cases)):
                print(json.dumps(json.loads((folder/f"{i}.json").read_text()),separators=(",",":")),file=f)
    rows=ex.load(path)
    results=[]
    for r,c in zip(rows,cases,strict=True):
        ex.audit_labels(r,N)
        assert all(r[k]==c[k] for k in ("task","seed","lock","observation"))
        assert r["world_offset"]==OFFSET and r["validation_rank"]==c["rank"]
        assert [t["inputs"] for t in r["prefix"]]==c["prefix"]
        a,b=r["labels"]
        assert [a["inputs"],b["inputs"]]==c["actions"]
        assert all(f["suffix_seed"] is not None for f in a["rollouts"])
        d=[y-x for x,y in zip(a["costs"],b["costs"],strict=True)]
        results.append(dict(seed=c["seed"],lock=c["lock"],rank=c["rank"],arms=c["arms"],delta=d,average=mean(d)))
    report=dict(n=len(offers),cpu=sum(r["cpu_ticks"] for r in rows)/100,results=results)
    print(report)
    if scratch=="audit":
        assert json.loads((DATA/"repeat_summary.json").read_text())==report
    else:
        ex.save(DATA/"repeat_summary.json",report)


if __name__=="__main__":
    run(sys.argv[1])
