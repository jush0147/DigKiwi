"""One extra 7-bag reveal. A scenario witness alone is never a policy."""
import gzip
import json
from pathlib import Path
import resource
import sys
import time
from collections import Counter

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"finite9_cert"))
from certify import Checker, ex, replay_game, audit_game
from geometry import solve

DATA = HERE/"data"
COLORS = "IOTSZJL"


def tails(o):
    m = o["bag_mask"]
    phase = o["revealed"] % 7
    # At most six pieces from the incomplete bag, all in public view.
    known = o["current_and_next_five"][6-phase:]
    assert len(set(known)) == phase
    assert m == 127-sum(1<<COLORS.index(c) for c in known)
    return "".join(c for i,c in enumerate(COLORS) if m & (1<<i))


def prefix(route,empty):
    if empty and route[0][0]=="Hold":
        return ("Hold",)
    return tuple(route[0])


def extend(o,checker):
    g = o["garbage"]
    budget = g+ (2 if g==5 else 3)
    assert g in (4,5)
    budget = min(budget,7-int(o["hold"] is None))
    visible = {k:o[k] for k in ("board_bottom_up","deadline","current_and_next_five","hold")}
    worlds = {}
    for p in tails(o):
        def realize(_,targets):
            return checker.call(visible=visible,targets=targets,scenario=p)
        worlds[p] = solve(o,realize,scenario=p,max_prep=budget-g)
    lower = min(c["lower"] for c in worlds.values())
    outcome = dict(worlds=worlds,lower=lower,budget=budget,
                   possible=sum(c["lower"]<=budget for c in worlds.values()))
    if any(c["status"]!="MATCH" for c in worlds.values()):
        return dict(outcome,status="excluded" if outcome["possible"]<len(worlds) else "unknown")
    routes = {p:c["route"] for p,c in worlds.items()}
    if len({prefix(r,o["hold"] is None) for r in routes.values()})>1:
        return dict(outcome,status="disagree")
    return dict(outcome,status="shared",branches=routes)


def examine(g,old,checker):
    audit_game(g)
    assert old["seed"]==g["seed"] and old["baseline"]==len(g["turns"])
    game = replay_game(g)
    assert checker.call(game=game)["finished"]
    record = dict(seed=g["seed"],baseline=old["baseline"],played=old["played"],
                  previous=old["played"],checks=[])
    for c in old["checks"]:
        if c["g"] not in (4,5) or c.get("reason") not in ("preview","prep_limit"):
            continue
        i = c["prefix"]
        o = game["turns"][i]["before"]
        r = extend(o,checker)
        assert c["lower"]<=r["lower"]<=c["observed"]
        r.update(g=c["g"],prefix=i,observed=c["observed"],prior=c["lower"])
        if r["status"]=="shared":
            assert checker.call(game=game,prefix=i,branches=r["branches"])["finished"]
            assert all(len(route)==r["lower"] for route in r["branches"].values())
            if "handoff" not in record and (old["handoff"] or 0)<c["g"]:
                record.update(handoff=c["g"],played=i+r["lower"])
        record["checks"].append(r)
    return record


def execute(mode):
    assert mode in ("pilot","write","audit")
    games=[g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
           if g["arm"]=="base"]
    prior=ex.load(HERE.parent/"finite9_cert/data/development.jsonl.gz")
    assert len(prior)==len(games)==120
    resource.setrlimit(resource.RLIMIT_CPU,(900,905))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    checker=Checker()
    records=[]
    try:
        for i,(g,old) in enumerate(zip(games,prior)):
            records.append(examine(g,old,checker))
            if (i+1)%10==0 or i==3:
                print(i+1,time.process_time(),Counter((c["g"],c["status"]) for r in records for c in r["checks"]),flush=True)
            if mode=="pilot" and i==3:
                return
    finally:
        checker.close()
    path=DATA/"window.jsonl.gz"
    if mode=="write":
        with gzip.open(path,"wt") as f:
            for r in records:
                print(json.dumps(r,separators=(",",":")),file=f)
    else:
        assert ex.load(path)==json.loads(json.dumps(records))
    print("delta",sum(r["played"]-r["previous"] for r in records))


if __name__=="__main__":
    execute(sys.argv[1])
