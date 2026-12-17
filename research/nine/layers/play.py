"""Identical physical sources, independent closed-loop finite 9L runs."""
import gzip,hashlib,json,os,resource,subprocess,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

folder=Path(__file__).resolve().parent
binary=Path(sys.argv[1]).resolve()/"astra_9l"
model=Path("research/nine/nine.json")
digest="e698810a5b8f988ce70d4ef00378dc7a09d5d16ad6660797c0c89a4d3a8f6025"
arms="DKME"
count=32

def seed(i):
    return str(int.from_bytes(hashlib.sha256(f"digkiwi/layers-9-v1/{i}".encode()).digest()[:8],"big"))

def cpu():
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    return u.ru_utime+u.ru_stime

def play(i):
    order=arms if i%2==0 else arms[::-1]
    for a in order:
        args=[seed(i),"9","0","formal","deep",str(model)]
        start=cpu()
        r=subprocess.run(["prlimit","--cpu=240:240","--as=536870912:536870912","--",binary,*args],capture_output=True,
                         env=dict(os.environ,NINE_LAYER=a))
        if r.returncode: raise RuntimeError(r.stderr[-500:])
        elapsed=cpu()-start
        meta,*ts,end=map(json.loads,r.stdout.splitlines())
        assert meta["args"]==args and end["status"] in ("finish","cap","topout","no_move")
        logs=r.stderr.splitlines()
        for t,line in zip(ts,logs,strict=True):
            assert line.startswith(b"LAYER ")
            t["layer"]=json.loads(line[6:])
        subprocess.run([binary,{"finish":"--replay","cap":"--replay-cap"}.get(end["status"],"--replay-failed")],
                       input=r.stdout,check=True)
        data=[dict(meta,arm=a,sha256=digest,cpu_s=elapsed),*ts,end]
        with (folder/"raw"/f"{i:02}-{a}.gz").open("xb") as f:
            f.write(gzip.compress(b"".join(json.dumps(t,separators=(",",":")).encode()+b"\n" for t in data),mtime=0))
        print(i,a,end["pieces"],elapsed,flush=True)

if __name__=="__main__":
    assert not any(k.startswith("NINE_") for k in os.environ)
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    (folder/"raw").mkdir(exist_ok=True)
    start=int(sys.argv[2])*4
    assert 0<=start<count
    with ProcessPoolExecutor(4) as pool:
        list(pool.map(play,range(start,start+4)))
