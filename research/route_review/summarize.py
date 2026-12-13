from collections import Counter
import csv
from statistics import mean
from project import DATA, HERE, load, jobs, json, sys


def cost(row,extra):
    if extra==0:
        return len(row["keys"])
    total=0
    for i,t in enumerate(row["turns"],1):
        total+=t["dug"]
        if total==extra:
            return len(row["keys"])+i
    raise AssertionError


def series(a,b):
    if not a["extra"]:
        assert a["keys"]==b["keys"] and a["exit"]==b["exit"]
        return [0]*3
    return [cost(b,x)-cost(a,x) for x in (0,3,10)]


def summarize():
    rows=load(DATA/"projection.jsonl.gz")
    for j,r in zip(jobs(),rows,strict=True):
        assert all(v==r[k] for k,v in j.items())
        assert sum(r["additions"])==r["exit"]["garbage"]
        assert len(r["keys"])==len(r["additions"])
        assert sum(t["dug"] for t in r["turns"])==r["extra"]
        if r["turns"]:
            assert r["turns"][0]["before"]==r["exit"]
        for t in r["turns"]:
            b=t["performance"]["searches"][0]["branches"]
            assert b["actual_remaining"]==b["planned_remaining"]==b["branch_remaining"]>9
    pairs=list(zip(rows[:-2:2],rows[1:-2:2],strict=True))
    deltas={a["seed"]:series(a,b) for a,b in pairs if a["extra"]}
    all_d=[series(a,b) for a,b in pairs]
    first=Counter(next(i for i,x in enumerate(a["additions"],1) if x) for a,b in pairs)
    groups={}
    for sign in (-1,0,1):
        group=[v for v in deltas.values() if (v[0]>0)-(v[0]<0)==sign]
        groups[sign]=dict(n=len(group),totals=list(map(sum,zip(*group))),
                          after10=Counter(v[-1] for v in group))
    with open(HERE.parent/"wp_stage1_reachability/stage1_180_64g.csv") as f:
        hist=list(csv.DictReader(f))
    assert len(hist)==64
    budget={}
    for k in ("cp80_nono_z","cp60_nono_z","cp40_nono_z","cp20_nono_z","nono_z_locks"):
        v=[int(g[k]) for g in hist]
        budget[k]=dict(mean=mean(v),min=min(v),max=max(v),over39=sum(x>39 for x in v))
    return dict(first_refill=first,projected_locks=sum(len(r["keys"]) for r in rows[:-2]),
                after_refill=sum(len(a["keys"]) for a,b in pairs)-sum(i*n for i,n in first.items()),
                total_base=sum(len(a["keys"]) for a,b in pairs),deltas=deltas,groups=groups,
                distribution=[Counter(v) for v in zip(*all_d)],totals=list(map(sum,zip(*all_d))),
                witness=series(*rows[-2:]),witness_costs=[[cost(r,k) for k in (0,3,10)] for r in rows[-2:]],
                hist=budget,extra_locks=sum(len(r["turns"]) for r in rows),
                cpu=sum(r['ticks'] for r in rows)/100,peak_kib=max(r['rss'] for r in rows))


if __name__=="__main__":
    s=json.dumps(summarize(),indent=2)+"\n"
    f=DATA/"summary.json"
    if sys.argv[1]=="write":
        f.write_text(s)
    else:
        assert f.read_text()==s
    print(s)
