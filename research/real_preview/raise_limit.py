"""Offline only. Retry the first 12 geometry timeouts by index."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"known_window"
rows = list(map(json.loads,(out.parent/"full_bounds"/"bounds.jsonl").read_text().splitlines()))
jobs = [r for r in rows if r["tests"][-1][1]=="UNKNOWN"][:12]

def run(row):
    query = dict(row["query"],limit=8_000_000)
    reply = json.loads(subprocess.check_output([binary,"--offline-lower"],input=json.dumps(query).encode()))
    assert reply["lower"]>=row["lower"]
    return dict(index=row["index"],old=row["tests"][-1],old_us=row["cpu_us"],**reply)

with ThreadPoolExecutor(2) as pool, (out/"raised.jsonl").open("w") as f:
    for row in pool.map(run,jobs):
        print(json.dumps(row),file=f,flush=True)
