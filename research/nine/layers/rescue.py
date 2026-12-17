"""Run unmodified Deep after replaying K's public actions up to the identified decision."""
import csv,gzip,hashlib,json,os,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from play import binary,folder,seed,model,digest,cpu
from score import audit,common

def run(row):
    i=int(row["index"])
    j=int(row["earliest"])-1
    assert row["earliest"]==row["latest"] and row["long"]=="K"
    h,*ts,end=map(json.loads,gzip.open(folder/"raw"/f"{i:02}-K.gz"))
    args=[seed(i),"9","0","formal","deep",str(model),"observed"]
    prefix=[t["path"] for t in ts[:j]]
    file=folder/"rescue"/f"{i:02}-M.gz"
    if "--generate" in sys.argv:
        start=cpu()
        result=subprocess.run(["prlimit","--cpu=180:180","--as=536870912:536870912","--",binary,*args],
            capture_output=True,input=json.dumps(prefix).encode(),env=dict(os.environ,NINE_LAYER="M"))
        if result.returncode: raise RuntimeError(result.stderr[-500:])
        meta,*moves,last=map(json.loads,result.stdout.splitlines())
        meta.update(cpu_s=cpu()-start,forced=j,sha256=digest)
        for t,line in zip(moves[j:],result.stderr.splitlines(),strict=True):
            assert line.startswith(b"LAYER ")
            t["layer"]=json.loads(line[6:])
        with file.open("xb") as out:
            out.write(gzip.compress(b"".join(json.dumps(t).encode()+b"\n" for t in [meta,*moves,last]),mtime=0))
    raw=gzip.decompress(file.read_bytes())
    meta,*moves,last=map(json.loads,raw.splitlines())
    assert meta["args"]==args and meta["forced"]==j and meta["sha256"]==digest
    assert [t["path"] for t in moves[:j]]==prefix and last["status"]=="finish"
    audit("M",moves,j)
    common(ts[j],moves[j])
    hits=list(map(json.loads,subprocess.check_output([binary,"--replay"],input=raw).splitlines()))
    assert len(hits)==sum("pick" in t.get("layer",{}) for t in moves)
    assert all(x["actual"]==moves[x["lock"]-1]["layer"]["pick"] for x in hits)
    if not j:
        _,*original,_=map(json.loads,gzip.open(folder/"raw"/f"{i:02}-M.gz"))
        assert [t["path"] for t in moves]==[t["path"] for t in original]
    return dict(index=i,lock=j+1,target=row["target"],K=end["pieces"],pickK=ts[j]["layer"]["pick"],
        witness=row["alternative"],pickM=moves[j]["layer"]["pick"],pieces=len(moves),hit=len(moves)<=int(row["target"]))

if __name__=="__main__":
    assert not any(k.startswith("NINE_") for k in os.environ)
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    (folder/"rescue").mkdir(exist_ok=True)
    with (folder/"boundary.csv").open() as f:
        cases=[r for r in csv.DictReader(f) if r["rank"]]
    with ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(run,cases))
    with (folder/"rescues.csv").open("w") as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(rows)
