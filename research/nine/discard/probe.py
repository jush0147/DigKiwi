"""Replay fixed R6 states. Alternate the timing order and run the diagnostic last."""
from pathlib import Path
import gzip, hashlib, json, subprocess, sys

folder = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"zero_local"
options = dict(base=[],skip=["skip-discarded"],wide=["skip-discarded","extra-setup"])

def reference(i):
    return gzip.decompress((folder.parent/"six/raw"/f"{i:02}-R6.gz").read_bytes())

def check(i,raw):
    game = list(map(json.loads,reference(i).splitlines()))
    runs = {}
    for a,data in raw.items():
        m,*ts,e = map(json.loads,data.splitlines())
        assert m["probe"] and m["args"]==game[0]["args"] and e["status"]=="finish"
        assert [t["turn"] for t in ts]==list(range(0,144,12))
        for t in ts:
            r=game[t["turn"]+1]
            assert all(t[k]==r[k] for k in ("rows","g","remaining","cur","hold","q","mask","path","draws","deadline"))
            if a!="wide":
                assert t["proposal"]==r["path"] and t["profile"]["six"]==r["profile"]["six"]
            if a=="base":
                assert t["nodes"]==r["nodes"]
        runs[a]=ts
    for b,s,w in zip(*[runs[a] for a in options],strict=True):
        assert b["draw"]==s["draw"] and b["nodes"]>=s["nodes"]
        assert [k for k,v in s["draw"]["scores"]]==[k for k,v in w["draw"]["scores"]]
        for k in ("seed","holes","queues"):
            assert s["draw"].get(k)==w["draw"].get(k)
    return runs

if __name__=="__main__":
    i=int(sys.argv[2])
    assert 0<=i<12
    assert hashlib.sha256((folder.parent/"nine.json").read_bytes()).hexdigest()==json.loads((folder.parent/"fit.json").read_text())["sha256"]
    src=reference(i)
    seed=json.loads(src.splitlines()[0])["args"][0]
    (folder/"raw").mkdir(exist_ok=True)
    raw={}
    for a in (["base","skip"] if i%2==0 else ["skip","base"])+["wide"]:
        data=subprocess.check_output(["prlimit","--cpu=120:120","--",binary,seed,"R6","probe","batch=0",*options[a]],input=src)
        raw[a]=data
        print(a,len(data),flush=True)
        with (folder/"raw"/f"{i:02}-{a}.gz").open("xb") as f:
            f.write(gzip.compress(data,mtime=0))
    check(i,raw)
