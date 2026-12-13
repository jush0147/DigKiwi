"""Exhaust the two remaining bag orders and seven new bag heads on the rescue board."""
from run import here,binary,gzip,json,subprocess,history,complete,check_bags
from itertools import product
import sys

def read(p):
    return list(map(json.loads,gzip.open(here/"raw"/p)))

def query(flag,req):
    r=subprocess.run(["prlimit","--cpu=20:20","--as=1073741824:1073741824","--",
        binary.parent/"known_window",flag],input=json.dumps(req).encode(),capture_output=True)
    if r.returncode==-9:return dict(tests=[[None,"UNKNOWN"]],route=None)
    if r.returncode:raise RuntimeError(r.stderr)
    return json.loads(r.stdout)

def generate():
    for pick in (40,28):
        for order in ("SI","IS"):
            h,*ts,end=read(f"extra-{pick}-{int(order=='IS')}.gz")
            assert ts[5]["draws"]==12 and ts[5]["mask"]==9 and ts[5]["hold"]
            assert h["stream"][12:14]==order
            assert ts[6]["q"][-1]==order[0] and ts[8]["draws"]==15
            for head in "IOTSZJL":
                t=ts[8]
                req={k:t[k] for k in ("rows","g","hold","deadline","cur","q")}
                req.update(q=t["q"][:-1]+[head],disable_roof=True)
                result=query("--bounded-finish",req)
                print(pick,order,head,result["tests"],flush=True)
                yield dict(pick=pick,order=order,head=head,req=req,result=result)

def verify(rows):
    assert len(rows)==28
    decisions={}
    for row in rows:
        pick,order,head=row["pick"],row["order"],row["head"]
        h,*ts,end=read(f"extra-{pick}-{int(order=='IS')}.gz")
        prefix=list(history(ts[:6]))[-1]
        stream=complete(prefix+order+head,"tree-audit")
        check_bags(stream)
        plan=[t["path"] for t in ts[:8]]
        for t in range(5,8):
            key=(pick,t,stream[:ts[t]["draws"]])
            assert decisions.setdefault(key,plan[t])==plan[t]
        route=row["result"]["route"]
        if route is None:continue
        assert 1<=len(route)<=6
        req=row["req"]
        assert req["cur"]+"".join(req["q"])==stream[9:15]
        # Supply only the recorded actions, independently replay on conditional_game.
        args=h["args"]
        for spawn in "IOTSZJL":
            if spawn==head:continue
            stream=complete(prefix+order+head+spawn,"tree-audit")
            raw=subprocess.check_output([binary,*args],input=json.dumps(dict(stream=stream,prefix=plan+route)).encode())
            meta,*moves,last=map(json.loads,raw.splitlines())
            assert last["status"]=="finish" and len(moves)==8+len(route)
            assert all(t["nodes"]==0 for t in moves)
            assert all(moves[8][k]==req[k] for k in req if k!="disable_roof")
            assert all(t["hold"] is not None for t in moves[5:])
            assert stream.startswith(list(history(moves))[-1])
            subprocess.run([binary,"--replay"],input=raw,check=True)
    for pick in (40,28):
        paths=[r for r in rows if r["pick"]==pick]
        assert {(r["order"],r["head"]) for r in paths}==set(product(("SI","IS"),"IOTSZJL"))
        print(pick,sum(bool(r["result"]["route"]) for r in paths))

if __name__=="__main__":
    file=here/"tree.json"
    if "--generate" in sys.argv:
        rows=list(generate())
        file.write_text(json.dumps(rows,indent=2)+"\n")
    rows=json.loads(file.read_text())
    verify(rows)
    # Check the exact sampled worlds used by Deep, with their original weights.
    import csv
    layer=json.loads(gzip.open(here.parent/"layers/rescue/19-M.gz").readlines()[6])["layer"]
    scores={r["id"]:r["scores"] for r in layer["roots"]}
    assert scores[28]==scores[40] and len(layer["queues"])==18
    found={(r["pick"],r["order"]+r["head"]) for r in rows if r["result"]["route"]}
    with (here/"worlds.csv").open("w") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(["world","order_head","score28","score40","feasible28","feasible40"])
        for j,q in enumerate(layer["queues"]):
            key="".join("IOTSZJL"[x] for x in q[6:9])
            assert (scores[28][j]<10000)==((28,key) in found)
            writer.writerow([j,key,scores[28][j],scores[40][j],int((28,key) in found),int((40,key) in found)])
