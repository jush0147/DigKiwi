"""Three independent legal CPU strategies, one common game source per host."""
import gzip
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

folder = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"zero_local"
n = 12
arms = ("A","N","D")
models = {"models/spatial_bc4.txt":"d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
          "research/nine/nine.json":"e698810a5b8f988ce70d4ef00378dc7a09d5d16ad6660797c0c89a4d3a8f6025"}


def key(i):
    return str(int.from_bytes(hashlib.sha256(f"DigKiwi/nine-full/transfer-v1/{i}".encode()).digest()[:8],"big"))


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
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(play,arms))
