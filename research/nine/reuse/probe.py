"""Fixed trajectories. Six blocks of three adjacent decision points per source."""
import gzip,hashlib,itertools,json,subprocess,sys
from pathlib import Path

folder=Path(__file__).resolve().parent
binary=Path(sys.argv[1]).resolve()/"zero_local"
modes=("base","clear","carry","sets")
turns=[t for t in range(144) if t%24<3]

def reference(i):
    return gzip.decompress((folder.parent/"six/raw"/f"{i:02}-R6.gz").read_bytes())

def check(i,runs):
    ref=list(map(json.loads,reference(i).splitlines()))
    for mode,events in runs.items():
        m,*ts,end=events
        assert m["probe"] and m["args"]==ref[0]["args"] and end["status"]=="finish"
        assert [t["turn"] for t in ts]==turns
        for t in ts:
            old=ref[t["turn"]+1]
            assert all(t[k]==old[k] for k in ("rows","g","hold","cur","q","draws","mask","path"))
            assert t["profile"]["six"]==old["profile"]["six"] and t["proposal"]==old["path"]
            assert t["draw"].get("cache",[0,0,0])[2]==0 or (mode in ("carry","sets") and t["turn"]%24)
    for batch in zip(*(runs[m][1:-1] for m in modes),strict=True):
        x=batch[0]
        for t in batch[1:]:
            assert x["nodes"]==t["nodes"]
            assert x["draw"]=={k:v for k,v in t["draw"].items() if k!="cache"}
        d=x["draw"]
        assert len(d.get("next",[]))==x["profile"]["six"][1]
        assert all(k>0 for _,_,k in d.get("next",[]))
        assert len(set(d["roots"]))==len(d["roots"])

if __name__=="__main__":
    i=int(sys.argv[2])
    assert 0<=i<12
    assert hashlib.sha256((folder.parent/"nine.json").read_bytes()).hexdigest()==json.loads((folder.parent/"fit.json").read_text())["sha256"]
    src=reference(i)
    seed=json.loads(src.splitlines()[0])["args"][0]
    (folder/"raw").mkdir(exist_ok=True)
    runs={}
    order=list(itertools.permutations(modes[:3]))[i%6]
    for name in (*order,"sets"):
        mode=dict(base=1,clear=2,carry=3,sets=5)[name]
        raw=subprocess.check_output(["prlimit","--cpu=150:150","--as=1073741824:1073741824","--",binary,seed,
             "R6","probe","batch=0","skip-discarded",f"reuse={mode}"],input=src)
        runs[name]=list(map(json.loads,raw.splitlines()))
        print(name,runs[name][-1],flush=True)
        with (folder/"raw"/f"{i:02}-{name}.gz").open("xb") as f:
            f.write(gzip.compress(raw,mtime=0))
    check(i,runs)
