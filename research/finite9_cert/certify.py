"""Offline evaluation of legal checkpoint decisions on full nine-line races."""
import gzip
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from collections import Counter

from geometry import solve

HERE = Path(__file__).resolve().parent
DATA = HERE/"data"
sys.path.insert(0,str(HERE.parent/"finite9_landing"))
from landing import run, ex, audit_game

VALID = [(t,s+i,"base",0,0) for i in range(16)
         for t,s in (("fresh9",13518432001),("cap9",13562741001))]


class Checker:
    def __init__(self):
        self.proc = subprocess.Popen([ex.ROOT/"target/release/examples/cert_replay"],
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)

    def call(self,**kw):
        print(json.dumps(kw,separators=(",",":")), file=self.proc.stdin,flush=True)
        return json.loads(self.proc.stdout.readline())

    def realize(self,o,targets):
        visible = {k:o[k] for k in ("board_bottom_up","deadline","current_and_next_five","hold")}
        return self.call(visible=visible,targets=targets)

    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait()==0
        self.proc.stdout.close()


def replay_game(g):
    # Drop all engine results except the replay inputs and the observations to check.
    def strip(t):
        return {k:t[k] for k in ("before","after_empty_hold","inputs","dug","lines",
                                  "added","ordinary_cells_after")}
    return dict(seed=g["seed"],task=g["task"],roll_in=list(map(strip,g["roll_in"])),
                turns=list(map(strip,g["turns"])))


def examine(g,checker,dev):
    audit_game(g)
    assert g["finish"]=="finished"
    game = replay_game(g)
    assert checker.call(game=game)["finished"]
    turns = game["turns"]
    record = dict(task=g["task"],seed=g["seed"],baseline=len(turns),
                  played=len(turns),checks=[],handoff=None)
    seen = set()
    for i,t in enumerate(turns):
        o = t["before"]
        rem = o["garbage"]
        if rem>5 or rem in seen:
            continue
        seen.add(rem)
        cert = solve(o,checker.realize)
        # Only now look at the observed cost of the baseline.
        upper = len(turns)-i
        assert cert["lower"]<=upper
        cert.update(g=rem,prefix=i,observed=upper)
        if cert["status"]=="MATCH":
            assert checker.call(game=game,prefix=i,route=cert["route"])["finished"]
            if record["handoff"] is None:
                record.update(handoff=rem,played=i+len(cert["route"]))
        record["checks"].append(cert)
        if not dev and record["handoff"] is not None:
            break
    if dev:
        assert seen==set(range(1,6))
    return record


def execute(group,out):
    dev = group=="development"
    if dev:
        games = [g for g in ex.load(HERE.parent/"finite9_stack_test/data/stack.jsonl.gz")
                 if g["arm"]=="base"]
        assert len(games)==120
    else:
        assert group=="heldout"
        games = run("base",VALID,out,data_dir=DATA)
    path=DATA/(group+".jsonl.gz")
    old=ex.load(path) if out=="audit" else None
    if old is not None:
        assert len(old)==len(games)
    resource.setrlimit(resource.RLIMIT_CPU,(420,425))
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    start=time.process_time()
    checker=Checker()
    results=[]
    try:
        for i,g in enumerate(games):
            r=examine(g,checker,dev)
            if old is not None:
                assert old[i]==json.loads(json.dumps(r))
            results.append(r)
            if i==3:
                print("pilot",group,time.process_time()-start,flush=True)
            if (i+1)%20==0:
                print(group,i+1,flush=True)
    finally:
        checker.close()
    if old is None:
        with gzip.open(path,"wt") as f:
            for r in results:
                print(json.dumps(r,separators=(",",":")),file=f)
    print(group,Counter(r["handoff"] for r in results),sum(r["played"]-r["baseline"] for r in results))


if __name__=="__main__":
    execute(*sys.argv[1:])
