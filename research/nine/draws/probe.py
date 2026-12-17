"""Replay logged Nine observations with fresh PIMC batches after root filtering."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import subprocess
import sys
import gzip
import json

folder = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"zero_local"


def replay(i):
    return gzip.decompress((folder.parent/"width/raw"/f"{i:02}-R.gz").read_bytes())


def run(b):
    data = subprocess.check_output(["prlimit","--cpu=120:120","--",binary,seed,"R","probe",f"batch={b}"],input=raw)
    meta,*rows,end = map(json.loads,data.splitlines())
    assert meta["probe"] and end["status"]=="finish"
    assert [t["turn"] for t in rows]==list(range(0,144,12))
    if b==0:
        assert all(t["path"]==t["proposal"] for t in rows)
    path = folder/"raw"/f"{i:02}-{b:02}.gz"
    path.write_bytes(gzip.compress(data,mtime=0))


if __name__=="__main__":
    i = int(sys.argv[2])
    assert 0<=i<20
    assert hashlib.sha256((folder.parent/"nine.json").read_bytes()).hexdigest()==json.loads((folder.parent/"fit.json").read_text())["sha256"]
    (folder/"raw").mkdir(exist_ok=True)
    raw = replay(i)
    seed = json.loads(raw.splitlines()[0])["args"][0]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(run,range(13)))
