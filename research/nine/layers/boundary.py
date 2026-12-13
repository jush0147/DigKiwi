"""Offline only. When did the longer run lose the shorter replay's budget?"""
import gzip,json,subprocess,sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from play import folder,binary,count
from score import history,first,save

cache={}

def solve(i,pair,source="raw"):
    games={}
    for a in pair:
        h,*ts,end=map(json.loads,gzip.open(folder/source/f"{i:02}-{a}.gz"))
        if end["status"]!="finish":return
        games[a]=ts
    a,b=sorted(pair,key=lambda a:len(games[a]))
    fast,slow=games[a],games[b]
    goal=len(fast)
    if goal==len(slow): return
    start=first(fast,slow)
    # Feasibility of tying goal is monotone under fixing more of slow's prefix.
    # The shorter replay proves feasible through start-1, not necessarily start.
    seq=list(history(slow))[-1]
    lo,hi=start-1,goal
    assert slow[hi]["g"]>0
    def replay(path):
        req=dict(seed=h["args"][0],prefix=[],suffix=path,shorter=len(path),ids=True)
        return list(map(json.loads,subprocess.check_output([binary,"--replay-finite-route"],
                            input=json.dumps(req).encode()).splitlines()))
    # Two deterministic passes. Keep the strongest certificate from either.
    union={}
    for tie,limit,unknown_limit in [(1,6,1),(-1,7,3)]:
        lo,hi=start-1,goal
        tests=[]
        while hi-lo>1 and len(tests)<limit and sum(t["status"]=="UNKNOWN" for t in tests)<unknown_limit:
            untested=set(range(lo+1,hi))-{r["prefix"] for r in tests}
            if not untested: break
            j=start if not tests else min(untested,key=lambda v:(abs(2*v-lo-hi),tie*v))
            t=slow[j]
            assert set(t["deadline"])=={" "}
            cap=goal-j
            stream=seq[t["draws"]-6:]
            assert stream[:6]==t["cur"]+"".join(t["q"]) and len(stream)>=cap+2
            q=dict(rows=t["rows"],g=t["g"],hold=t["hold"],stream=list(stream),
                   cap=cap,try_witness=cap>8,disable_roof=True,limit=1000000)
            if (i,pair,j) in cache:
                entry=cache[i,pair,j]
            else:
                r=subprocess.run(["prlimit","--cpu=15:15","--as=1073741824:1073741824","--",
                                  binary.parent/"known_window","--offline-physical"],
                                 input=json.dumps(q).encode(),capture_output=True)
                if r.returncode==-9:
                    entry=dict(prefix=j,status="UNKNOWN",reason="resource limit")
                else:
                    r.check_returncode()
                    result=json.loads(r.stdout)
                    entry=dict(prefix=j,status=result["tests"][0][1],**result)
            cache[i,pair,j]=entry
            tests.append(entry)
            status=entry["status"]
            if status=="UNKNOWN":continue
            if status=="FOUND":
                lo=j
                witness=[t["path"] for t in slow[:lo]]+entry["route"]
                assert len(witness)<=goal
                replay(witness)
            else:
                assert status=="PROVED-UNSAT"
                hi=j
        union.update((r["prefix"],r) for r in tests)
    tests=list(union.values())
    elapsed=sum(r.get("cpu_us",15000000) for r in tests)
    lo=max([start-1]+[r["prefix"] for r in tests if r["status"]=="FOUND"])
    hi=min([goal]+[r["prefix"] for r in tests if r["status"]=="PROVED-UNSAT"])
    assert lo<hi
    witness=([t["path"] for t in fast] if lo==start-1 else
             [t["path"] for t in slow[:lo]]+union[lo]["route"])
    ids=replay(witness)
    assert ids[:lo]==[t["layer"]["pick"] for t in slow[:lo]]
    assert len(ids)>lo
    item=dict(index=i,pair=pair,short=a,long=b,target=goal,actual=len(slow),
              first=start,first_status=tests[0]["status"] if tests else "PROVED-UNSAT",
              earliest=lo+1,latest=hi,at_loss=None,rank=None,alternative=None,cpu_us=elapsed)
    if lo+1==hi:
        layer=slow[lo]["layer"]
        alt=ids[lo]
        assert alt!=layer["pick"]
        item["alternative"]=alt
        if "roots" not in layer:
            item["at_loss"]="known"
        elif alt is None:
            item["at_loss"]="not_generated"
        elif alt not in [r["id"] for r in layer["roots"]]:
            item["at_loss"]="outside"
        else:
            item["at_loss"]="inside"
            order=[x for x,y in layer["rank"]] if "rank" in layer else [r["id"] for r in layer["roots"]]
            item["rank"]=order.index(alt)+1
    print(i,pair,lo+1,hi,elapsed,flush=True)
    return item,dict(**item,tests=tests,witness=witness,ids=ids)

def work(task):
    return solve(*task)

if __name__=="__main__":
    if "--reuse" in sys.argv:
        with gzip.open(folder/"boundary.jsonl.gz") as f:
            for row in map(json.loads,f):
                for t in row["tests"]:
                    cache[row["index"],row["pair"],t["prefix"]]=t
    jobs=[(i,p) for i in range(count) for p in ("ME","KM")]
    with ThreadPoolExecutor(3) as pool:
        data=[r for r in pool.map(work,jobs) if r]
    save(folder,"boundary.csv",[t for t,r in data])
    with gzip.GzipFile(folder/"boundary.jsonl.gz","wb",mtime=0) as f:
        for t,r in data:
            f.write(json.dumps(r).encode()+b"\n")
    print(Counter((t["pair"],t["first_status"],t["at_loss"]) for t,r in data))
