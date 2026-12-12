"""Independent legal CPU strategies, one common game source per host."""
import gzip
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

refill = sys.argv[-1]=="refill"
wide = sys.argv[-1]=="width"
folder = Path(__file__).resolve().parent
if refill or wide:
    folder = folder.parent/sys.argv[-1]
binary = Path(sys.argv[1]).resolve()/"zero_local"
n = 20 if wide else 12
arms = ("A","R","W") if wide else ("A","D","F","R") if refill else ("A","N","D")
models = {"models/spatial_bc4.txt":"d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
          "research/nine/nine.json":"e698810a5b8f988ce70d4ef00378dc7a09d5d16ad6660797c0c89a4d3a8f6025"}


def key(i):
    domain = "width-v1" if wide else "refill-v1" if refill else "transfer-v1"
    return str(int.from_bytes(hashlib.sha256(f"DigKiwi/nine-full/{domain}/{i}".encode()).digest()[:8],"big"))


def audit(events):
    raw = subprocess.check_output([binary,"audit"],input=json.dumps(dict(game=events)).encode())
    return list(map(json.loads,raw.splitlines()))


def play(arm):
    path = folder/"raw"/f"{index:02}-{arm}.gz"
    if path.exists():
        raise FileExistsError(path)
    raw = subprocess.check_output(["prlimit","--cpu=2100:2100","--",binary,key(index),arm])
    events = list(map(json.loads,raw.splitlines()))
    audit(events)
    path.write_bytes(gzip.compress(raw,mtime=0))
    print(index,arm,events[-1],flush=True)


if __name__=="__main__":
    index = int(sys.argv[2])
    assert 0<=index<n
    for path,h in models.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
    (folder/"raw").mkdir(exist_ok=True)
    with ThreadPoolExecutor(len(arms)) as pool:
        list(pool.map(play,arms))
