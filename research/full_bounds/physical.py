"""Replay physically reachable offline witnesses separately from legal policies."""
from bounds import out, binary, panel
import gzip
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

def solve(r):
    cap = r["lower"]
    with gzip.open(panel/f'{r["index"]:03}-base.gz') as f:
        seed = json.loads(next(f))["args"][0]
    request = dict(r["query"],g=9,cap=cap)
    answer = json.loads(subprocess.check_output([binary,"--offline-physical"],
                                                input=json.dumps(request).encode()))
    if answer["route"]:
        assert len(answer["route"]) == cap
        replay = dict(seed=seed, prefix=[],suffix=answer["route"],shorter=cap)
        subprocess.run([binary.parent/"astra_9l","--replay-finite-route"],
                       input=json.dumps(replay).encode(),check=True)
    return dict(index=r["index"],seed=seed,base=r["witness"],**answer)

records = list(map(json.loads,(out/"bounds.jsonl").read_text().splitlines()))
# A relaxed positive must be checked against movement constraints.
jobs = [r for r in records if r["tests"][-1][1]=="RELAXED-POSSIBLE"]
target = out/"physical.jsonl"
existing = set()
if target.exists():
    existing = {json.loads(line)["index"] for line in target.read_text().splitlines()}
jobs = [r for r in jobs if r["index"] not in existing]
with ThreadPoolExecutor(3) as pool, target.open("a") as f:
    for r in pool.map(solve,jobs):
        print(json.dumps(r),file=f,flush=True)
