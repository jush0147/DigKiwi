"""Nested clean finite tasks. Run from repo root with examples directory."""
import csv, gzip, hashlib, json, os, resource, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean

folder = Path(__file__).resolve().parent
sys.path.insert(0,str(folder.parents[1]/"actual_moves"))
from audit import history
binary = Path(sys.argv[1]).resolve()/"astra_9l"
model = "research/nine/nine.json"
arms = ("base","deep")
sizes = range(4,10)
sources = range(8)

def seed(i):
    return str(int.from_bytes(hashlib.sha256(f"DigKiwi/nine-scale/v1/{i}".encode()).digest()[:8],"big"))

def cpu():
    t = resource.getrusage(resource.RUSAGE_CHILDREN)
    return t.ru_utime+t.ru_stime

def play(job):
    i,g,arm = job
    path = folder/"raw"/f"{i:02}-{g}-{arm}.gz"
    args = [seed(i),str(g),"0","formal",arm]+([model] if arm=="deep" else [])
    if not path.exists():
        start = cpu()
        raw = subprocess.check_output(["prlimit","--cpu=480:480","--",binary,*args])
        meta,body = raw.split(b"\n",1)
        raw = json.dumps(dict(json.loads(meta),cpu_s=cpu()-start)).encode()+b"\n"+body
    else:
        raw = gzip.decompress(path.read_bytes())
    meta,*turns,end = map(json.loads,raw.splitlines())
    assert meta["args"]==args and len(turns)==end["pieces"]
    assert end["status"] in ("finish","cap")
    subprocess.run([binary,"--replay" if end["status"]=="finish" else "--replay-cap"],input=raw,check=True)
    assert all(t["spawned"]==g and t["g"]==t["remaining"] for t in turns)
    seq = list(history(turns))[-1]
    holes = list(reversed(turns[0]["rows"][:g]))
    if not path.exists():
        path.write_bytes(gzip.compress(raw,mtime=0))
    row = dict(i=i,seed=seed(i),g=g,arm=arm,**end,cpu_s=round(meta["cpu_s"],6),
               nodes=sum(t["nodes"] for t in turns))
    print(i,g,arm,end["pieces"],row["cpu_s"],flush=True)
    return row,seq,holes

if __name__=="__main__":
    assert not any(k.startswith("NINE_") for k in os.environ)
    assert hashlib.sha256(Path(model).read_bytes()).hexdigest()=="e698810a5b8f988ce70d4ef00378dc7a09d5d16ad6660797c0c89a4d3a8f6025"
    assert hashlib.sha256(Path("models/spatial_bc4.txt").read_bytes()).hexdigest()=="d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412"
    (folder/"raw").mkdir(exist_ok=True)
    rows = []
    with ProcessPoolExecutor(2) as pool:
        for i in sources:
            data = list(pool.map(play,[(i,g,a) for g in sizes for a in arms[::1 if i%2==0 else -1]]))
            for column in (1,2):
                longest = max((x[column] for x in data),key=len)
                assert all(longest[:len(x[column])]==x[column] for x in data)
            rows.extend(x[0] for x in data)
    with (folder/"games.csv").open("w") as f:
        w = csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for g in sizes:
        pairs = [[r for r in rows if r["arm"]==a and r["g"]==g] for a in arms]
        cost = lambda r:r["pieces"] if r["status"]=="finish" else 49
        d = [cost(y)-cost(x) for x,y in zip(*pairs)]
        print(g,[(mean(map(cost,p)),mean(r["cpu_s"] for r in p)) for p in pairs],d)
