"""Test one piece shorter on unresolved realized streams, never feed back to play."""
import gzip,json,subprocess
from collections import Counter
from bounds import folder,solver,binary,history

def call(program,mode,obj):
    return subprocess.check_output([program,mode],input=json.dumps(obj).encode())

counts = Counter()
saved = {}
with gzip.GzipFile(folder/"physical.jsonl.gz","wb",mtime=0) as f:
    for r in map(json.loads,gzip.open(folder/"extended.jsonl.gz")):
        if r["witness"]==r["lower"]:
            counts[r["g"],r["arm"],"optimal"]+=1
            continue
        header,*ts,end = map(json.loads,gzip.open(folder.parent/"test"/r["file"]))
        j = r["turn"]
        t = ts[j]
        q = list(history(ts))[-1][t["draws"]-6:]
        cap = r["witness"]-1
        assert len(ts)-j==cap+1 and t["g"]==r["g"]
        query = dict(try_witness=True,disable_roof=True,rows=t["rows"],g=t["g"],
                     stream=list(q),hold=t["hold"],cap=cap,limit=1000000)
        key = json.dumps(query)
        if key in saved:
            answer = dict(saved[key],cpu_us=0,reused=True)
        else:
            answer = saved[key] = json.loads(call(solver,"--offline-physical",query))
        route = answer["route"]
        status = answer["tests"][0][1]
        if route:
            assert status=="FOUND" and len(route)<=cap
            call(binary,"--replay-finite-route",dict(seed=header["args"][0],
                 prefix=[u["path"] for u in ts[:j]],suffix=route,shorter=j+len(route)))
        else:
            assert status in ("PROVED-UNSAT","UNKNOWN")
        counts[r["g"],r["arm"],"optimal" if status=="PROVED-UNSAT" else status]+=1
        f.write(json.dumps(dict(file=r["file"],turn=j,g=t["g"],**answer)).encode()+b"\n")
print(counts)
