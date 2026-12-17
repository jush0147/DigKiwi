"""After play only. Give an optimistic solver even the future piece sequence."""
import gzip, json, sys, subprocess
from pathlib import Path
from statistics import mean
from collections import Counter
from run_scale import folder, binary, history, sources, sizes, arms

solver = binary.parent/"known_window"

cache = {}
def inspect(path, start, extended):
    raw = gzip.decompress(path.read_bytes())
    meta,*ts,end = map(json.loads,raw.splitlines())
    assert end["status"]=="finish"
    subprocess.run([binary,"--replay"],input=raw,check=True)
    stream = list(history(ts))[-1]
    for g in start:
        j = next(k for k,t in enumerate(ts) if t["g"]==g)
        t = ts[j]
        assert set(t["deadline"])=={" "} and t["remaining"]==g
        q = stream[t["draws"]-6:]
        assert q[:6]==t["cur"]+"".join(t["q"])
        query = dict(rows=t["rows"],g=g,hold=t["hold"],stream=list(q),witness=len(ts)-j,
                     disable_roof=True,limit=1000000 if extended or len(start)==1 else 24000)
        key = json.dumps(query).encode()
        if key in cache:
            result = dict(cache[key],cpu_us=0,reused=True)
        else:
            result = cache[key] = json.loads(subprocess.check_output([solver,"--offline-lower"],input=key))
        yield dict(file=path.name,turn=j,g=g,**result)

def collect(mode):
    natural = mode!="openings"
    extended = mode=="extended"
    levels = range(4,7) if extended else sizes
    engines = ("base","nine") if natural else arms
    filename = mode
    rows = []
    with gzip.GzipFile(folder/(filename+".jsonl.gz"),"wb",mtime=0) as f:
        for i in (range(120) if natural else sources):
            for a in engines:
                if natural:
                    data = inspect(folder.parent/"test"/f"{i:03}-{a}.gz",levels,extended)
                else:
                    data = (r for g in sizes for r in inspect(folder/"raw"/f"{i:02}-{g}-{a}.gz",[g],False))
                for r in data:
                    row = dict(i=i,arm=a,**r)
                    rows.append(row)
                    f.write(json.dumps(row).encode()+b"\n")
    for g in levels:
        for a in engines:
            p = [r for r in rows if r["g"]==g and r["arm"]==a]
            print(g,a,len(p),mean(r["witness"] for r in p),
                  Counter("certified" if r["lower"]==r["witness"] else r["tests"][-1][1] for r in p))
    print("solver cpu seconds",sum(r["cpu_us"] for r in rows)/1e6)

if __name__=="__main__":
    assert sys.argv[2] in ("entries","openings","extended")
    collect(sys.argv[2])
