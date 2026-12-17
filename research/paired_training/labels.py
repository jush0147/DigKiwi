import gzip, json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out=Path(__file__).resolve().parent
dest=out/"labels"
dest.mkdir(exist_ok=True)
binary=Path(sys.argv[1]).resolve()/"known_window"
states=[]
seen=set()
for p in sorted(out.glob("pool-*.jsonl.gz"),key=lambda p:int(p.name.split("-")[1])):
    for row in map(json.loads,gzip.open(p)):
        k=json.dumps([row[v] for v in ("rows","deadline","hold","cur","q","mask","g")])
        if k not in seen: states.append(row);seen.add(k)

def valid(r):
    y=r["label"]
    if not y:return False
    costs=y["paired"]
    return all(max(pair)<49 for pair in costs) and sum(a<=b for a,b in costs)>=3 and sum(b-a for a,b in costs)>0

def block(i):
    file=dest/f"{i:05}.gz"
    if file.exists():return list(map(json.loads,gzip.open(file)))
    rows=states[16*i:16*i+16]
    raw=subprocess.check_output([binary,"--train-pairs"],input=b"\n".join(json.dumps(r).encode() for r in rows))
    records=list(map(json.loads,raw.splitlines()))
    assert len(records)==len(rows)
    # Incomplete final blocks may be extended by the next pool.
    if len(rows)==16: file.write_bytes(gzip.compress(raw,mtime=0))
    return records

def audit(rows):
    for r in rows:
        y=r["label"];p=y["public"]
        args=dict(p, action=y["keys"][0], draws=[], budget=y["budget"],replay=y["keys"][1:])
        res=json.loads(subprocess.check_output([binary,"--finish-branch"],input=json.dumps(args).encode()))
        assert res["remaining"][-1]==0 and len(res["remaining"])==y["budget"]
        assert all(len(y[k]["dense"])==90 for k in ("good","bad"))
        assert y["keys"][0]!=y["alternative"]

accepted=[]
# Ordered batches prevent a completion-speed bias.
with ThreadPoolExecutor(3) as pool:
    for i in range(0,(len(states)+15)//16,3):
        for rows in pool.map(block,range(i,min(i+3,(len(states)+15)//16))):
            for r in rows:
                if valid(r) and len(accepted)<1000:
                    accepted.append(r)
                    n=len(accepted)
                    if n in (100,300,1000):
                        if n==100:audit(accepted)
                        (out/f"pairs-{n}.jsonl.gz").write_bytes(gzip.compress(b"\n".join(
                            json.dumps(x,separators=(",",":")).encode() for x in accepted)+b"\n",mtime=0))
                        print("accepted",n,"source",r["source"],flush=True)
        if len(accepted)==1000:break
print("qualified",len(accepted),"available states",len(states),flush=True)
