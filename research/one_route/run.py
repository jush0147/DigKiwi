"""Compare retained-route play to frozen BC-4 from five clean finite 9L starts."""
import gzip
import hashlib
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent

def compare(case):
    if case == "new1":
        seed = int.from_bytes(hashlib.sha256(b"digkiwi/one-route/new1").digest()[:8], "big")
        base = subprocess.check_output(["prlimit", "--cpu=600:600", "--", bins / "astra_9l",
            str(seed), "9", "0", "formal", "base"])
        (out / "new1-base.jsonl.gz").write_bytes(gzip.compress(base,mtime=0))
    else:
        base = gzip.decompress((out.parent / "bc4_challenge" / f"{case}-base.jsonl.gz").read_bytes())
    data = subprocess.check_output(["prlimit","--cpu=600:600","--",bins / "known_window",
                                   "0","1024","single-route","retain-setup"],input=base)
    for trace in (base,data):
        end = json.loads(trace.splitlines()[-1])
        subprocess.run([bins / "astra_9l",{"finish":"--replay","cap":"--replay-cap"}[end["status"]]],
                       input=trace,check=True)
    (out / f"{case}.jsonl.gz").write_bytes(gzip.compress(data,mtime=0))
    check(case,base,data)

def check(case,base,data):
    _,*turns,end = map(json.loads,data.splitlines())
    old = []
    for turn in turns:
        for i,r in enumerate(turn["routes"]):
            options = r["choices"]
            if old:
                assert options[0]["source"]=="old" and options[0]["route"]==old
            else:
                assert options[0]["source"]=="bc4"
            assert all(len(o["costs"])==4 for o in options)
            best = min(options,key=lambda o:sum(o["costs"]))
            assert best["source"]==r["winner"]
            old = best["route"].copy()
            if i+1<len(turn["routes"]):
                assert old[0].startswith("[Hold")
                old[0] = "["+old[0][7:] if old[0]!="[Hold]" else "[]"
        path = old.pop(0)
        if len(turn["routes"])==2:
            path = "[Hold, "+path[1:] if path!="[]" else "[Hold]"
        assert path==turn["path"]
    print(case,json.loads(base.splitlines()[-1])["pieces"],end,flush=True)

if __name__=="__main__":
    bins = Path(sys.argv[1]).resolve()
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(compare,sys.argv[2:] or ["a","b","c","d","new1"]))
