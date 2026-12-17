"""Full closed-loop parity and CPU check on every third archived R6 source."""
from pathlib import Path
import gzip,hashlib,json,subprocess,sys
from concurrent.futures import ThreadPoolExecutor

folder=Path(__file__).resolve().parent
binary=Path(sys.argv[1]).resolve()/"zero_local"
def verify(raw,ref):
    m,*ts,e=map(json.loads,raw.splitlines())
    header,*turns,end=map(json.loads,ref.splitlines())
    assert m==header and e["status"]==end["status"]=="finish" and e["pieces"]==end["pieces"]
    for a,b in zip(ts,turns,strict=True):
        assert all(a[k]==v for k,v in b.items() if k not in ("profile","nodes"))
        assert a["profile"]["six"]==b["profile"]["six"] and a["nodes"]<=b["nodes"]
    subprocess.run([binary,"audit"],input=json.dumps(dict(game=[m,*ts,e])).encode(),
                   stdout=subprocess.DEVNULL,check=True)
    return e

def play(arm):
    raw=subprocess.check_output(["prlimit","--cpu=900:900","--",binary,seed,"R6",
                                 *(["skip-discarded"] if arm=="fast" else [])])
    with (folder/"full"/f"{i:02}-{arm}.gz").open("xb") as f:
        f.write(gzip.compress(raw,mtime=0))
    print(arm,verify(raw,ref),flush=True)

if __name__=="__main__":
    assert hashlib.sha256((folder.parent/"nine.json").read_bytes()).hexdigest()==json.loads((folder.parent/"fit.json").read_text())["sha256"]
    i=int(sys.argv[2])
    assert i in range(0,12,3)
    ref=gzip.decompress((folder.parent/"six/raw"/f"{i:02}-R6.gz").read_bytes())
    seed=json.loads(ref.splitlines()[0])["args"][0]
    (folder/"full").mkdir(exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(play,["fast","base"] if i%2 else ["base","fast"]))
