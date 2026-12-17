"""Independent legal CPU strategies, one common game source per host."""
import gzip
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

panels = {
    "span": (8, ("R","P","C2","C3"), "span-v1"),
    "guard": (8, ("R","R6","P","G"), "guard-v1"),
    "staged": (8, ("R","R6","P"), "pilot4-v1"),
    "handover": (8, ("R","R6","U"), "handover-v1"),
    "six": (12, ("R","R6"), "six-fresh-v1"),
    "rolling": (8, ("L4","L6","R"), "horizon-v1"),
    "hunt16": (16, ("A","D"), "horizon-v1"),
    "hunt": (2, ("A","D"), "hunt-v1"),
    "full": (12, ("A","N","D"), "transfer-v1"),
    "refill": (12, ("A","D","F","R"), "refill-v1"),
    "width": (20, ("A","R","W"), "width-v1"),
    "sample64": (20, ("A","R","S"), "sample64-v1"),
}
panel = sys.argv[-1] if sys.argv[-1] in panels else "full"
folder = Path(__file__).resolve().parent.parent/panel
binary = Path(sys.argv[1]).resolve()/"zero_local"
n,arms,domain = panels[panel]
models = {"models/spatial_bc4.txt":"d99ae1f07e629e95e115f30fb3e46fecee20eb3d14c5b9e2a94dc52da1238412",
          "research/nine/nine.json":"e698810a5b8f988ce70d4ef00378dc7a09d5d16ad6660797c0c89a4d3a8f6025"}


def key(i):
    source = "horizon-v1" if panel=="six" and i<8 else domain
    return str(int.from_bytes(hashlib.sha256(f"DigKiwi/nine-full/{source}/{i}".encode()).digest()[:8],"big"))


def audit(events):
    raw = subprocess.check_output([binary,"audit"],input=json.dumps(dict(game=events)).encode())
    return list(map(json.loads,raw.splitlines()))


def play(arm):
    path = folder/"raw"/f"{index:02}-{arm}.gz"
    if path.exists():
        raise FileExistsError(path)
    opts = []
    if panel=="span":
        opts.append("lock-clock")
        if arm!="R":
            opts.extend(["skip-discarded","staged"])
        if arm in ("C2","C3"):
            opts.append("span="+arm[1])
    if panel in ("staged","guard") and arm in ("R6","P","G"):
        opts.append("skip-discarded")
        if arm in ("P","G"):
            opts.append("staged")
        if arm=="G":
            opts.append("protect-first")
    if panel=="handover" and arm in ("R6","U"):
        opts.append("skip-discarded")
        if arm=="U":
            opts.append("contest")
    raw = subprocess.check_output(["prlimit","--cpu=2100:2100","--",binary,key(index),
                                   "R6" if arm in ("U","P","G","C2","C3") else arm,*opts])
    events = list(map(json.loads,raw.splitlines()))
    audit(events)
    path.write_bytes(gzip.compress(raw,mtime=0))
    print(index,arm,events[-1],flush=True)


if __name__=="__main__":
    index = int(sys.argv[2])
    assert 0<=index<n
    for path,h in models.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h
    (folder/"raw").mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(len(arms)) as pool:
        list(pool.map(play,arms))
