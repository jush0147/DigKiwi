"""Frozen full-race comparison, with original and prior challenger as controls."""
import tempfile
from window import DATA, Counter, Checker, examine, ex, gzip, json, resource, sys
from certify import examine as prior_policy, run

JOBS=[(task,start+i,"base",0,0) for i in range(16)
      for task,start in (("fresh9",13618432001),("cap9",13662741001))]


def validate(mode):
    assert mode in ("write","audit")
    with tempfile.TemporaryDirectory() as tmp:
        games=run("base",JOBS,tmp if mode=="write" else "audit",data_dir=DATA)
    resource.setrlimit(resource.RLIMIT_CPU,(900,905))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    rows=[]
    checker=Checker()
    try:
        for g in games:
            old=prior_policy(g,checker,True)
            r=examine(g,old,checker)
            assert r["played"]<=r["previous"]<=r["baseline"]
            rows.append(dict(task=g["task"],prior=old,**r))
            if len(rows)==4:
                print("pilot",resource.getrusage(resource.RUSAGE_SELF),flush=True)
    finally:
        checker.close()
    path=DATA/"validation.jsonl.gz"
    if mode=="write":
        with gzip.open(path,"wt") as f:
            for r in rows:
                print(json.dumps(r,separators=(",",":")),file=f)
    else:
        assert ex.load(path)==json.loads(json.dumps(rows))
    for task in ("fresh9","cap9"):
        group=[r for r in rows if r["task"]==task]
        print(task,Counter(r.get("handoff") for r in group))
        for key in ("baseline","previous","played"):
            print(key,sum(r[key] for r in group),sorted(Counter(r[key] for r in group).items()))
        print([(r["seed"],r["baseline"],r["previous"],r["played"]) for r in group if r["played"]!=r["baseline"]])
    print(sum(g["cpu_ticks"] for g in games)/100)


if __name__=="__main__":
    validate(sys.argv[1])
