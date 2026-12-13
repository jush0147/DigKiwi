"""Replay all tied choices. Subsequent decisions use the original Deep policy."""
import csv,gzip,json,os,sys,subprocess,hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/"layers"))
from play import folder,binary,model,digest,cpu
from score import history,audit,check_bags
sys.path.insert(0,str(here.parent/"conditional"))
from experiment import complete

state=("rows","deadline","cur","q","hold","mask","draws","g","remaining","spawned")
def same(x,y):
    return all(x[k]==y[k] for k in state)

def cases(near=False):
    for file in [*sorted((folder/"raw").glob("*-M.gz")),folder/"rescue/19-M.gz"]:
        h,*ts,end=map(json.loads,gzip.open(file))
        for n,t in enumerate(ts):
            if file.parent.name=="rescue" and n!=5:continue
            l=t.get("layer",{})
            if "rank" not in l:continue
            ids=[i for i,s in l["rank"] if s==l["rank"][0][1]]
            if near:
                if file.parent.name=="rescue" or len(l["rank"])<2:continue
                if not 0<l["rank"][1][1]-l["rank"][0][1]<=100:continue
                ids=[i for i,_ in l["rank"][:2]]
            elif len(ids)<2:continue
            assert ids[0]==l["pick"]
            locks=json.loads(subprocess.check_output([binary,"--opening-locks"],input=json.dumps(dict(t,ids=True)).encode()))
            paths={v["id"]:v["path"] for v in locks}
            paths[ids[0]]=t["path"]
            tag=f"{file.stem[:2]}-{n+1:02}"
            if file.parent.name=="rescue":tag="extra"
            yield tag,h["args"][0],ts,n,{i:paths[i] for i in ids}

def run(job):
    (tag,seed,ts,n,paths),pick,j=job
    base=next(iter(paths))
    path=here/"raw"/f"{tag}-{pick}-{j}.gz"
    prefix=[t["path"] for t in ts[:n]]+[paths[pick]]
    args=[seed,"9","0","formal","deep",str(model)]
    if j<0:
        args+=["observed"]
        req=prefix
    else:
        args+=["conditional"]
        stream=complete(list(history(ts[:n+1]))[-1],f"tie-v1/{tag}/{j}")
        check_bags(stream)
        req=dict(stream=stream,prefix=prefix)
    if not path.exists():
        start=cpu()
        r=subprocess.run(["prlimit","--cpu=150:150","--as=536870912:536870912","--",binary,*args],
            input=json.dumps(req).encode(),capture_output=True,env=dict(os.environ,NINE_LAYER="M"))
        if r.returncode:raise RuntimeError(r.stderr[-400:])
        h,*moves,end=map(json.loads,r.stdout.splitlines())
        h.update(cpu_s=cpu()-start,sha256=digest)
        moves[n]["layer"]={"pick":pick}
        for t,line in zip(moves[n+1:],r.stderr.splitlines(),strict=True):
            assert line.startswith(b"LAYER ")
            t["layer"]=json.loads(line[6:])
        raw=b"".join(json.dumps(x,separators=(",",":")).encode()+b"\n" for x in [h,*moves,end])
    else:raw=gzip.decompress(path.read_bytes())
    h,*moves,end=map(json.loads,raw.splitlines())
    assert h["sha256"]==digest and h["args"]==args and end["status"]=="finish"
    assert [t["path"] for t in moves[:n+1]]==prefix
    assert all(same(x,y) for x,y in zip(moves[:n+1],ts[:n+1],strict=True))
    seen=audit("M",moves,n+1)
    if j>=0:assert h["stream"]==stream and stream.startswith(seen)
    else:
        old=list(history(ts))[-1]
        assert old.startswith(seen) or seen.startswith(old)
    hits=list(map(json.loads,subprocess.check_output([binary,"--replay"],input=raw).splitlines()))
    assert hits[0]==dict(lock=n+1,actual=pick)
    assert all(x["actual"]==moves[x["lock"]-1]["layer"]["pick"] for x in hits)
    if not path.exists():path.write_bytes(gzip.compress(raw,mtime=0))
    if j<0 and pick==base:assert moves[n+1:]==ts[n+1:]
    join=next((k-n for k in range(n+1,min(len(ts),len(moves))) if same(ts[k],moves[k])),None) if j<0 else None
    if join:assert moves[n+join:]==ts[n+join:]
    row=dict(tag=tag,base=base,pick=pick,j=j,original=len(ts),pieces=len(moves),join=join,cpu=h["cpu_s"])
    print(row,flush=True)
    return row

if __name__=="__main__":
    assert not any(k.startswith("NINE_") for k in os.environ)
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    (here/"raw").mkdir(exist_ok=True)
    near="--near" in sys.argv
    jobs=[(c,i,-1) for c in cases(near) for i in c[-1] if i!=next(iter(c[-1]))]
    print(len(jobs),flush=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(run,jobs))
    with (here/("near.csv" if near else "observed.csv")).open("w") as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
