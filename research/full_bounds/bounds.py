"""Full 9L fixed-source lower bounds. Never used to choose game actions."""
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
panel = out.parent/"paired_training"/"final"
binary = Path(sys.argv[1]).resolve()/"known_window"
pairs = json.loads((out.parent/"actual_moves"/"original-pairs.json").read_text())

def solve(pair):
    i = pair["index"]
    with gzip.open(panel/f"{i:03}-base.gz") as f:
        header, first, *rest, end = map(json.loads,f)
    assert first["hold"] is None and first["g"]==9 and pair["base"]==end["pieces"]
    query = dict(rows=first["rows"], hold=None, stream=list(pair["source"]),
                 witness=pair["base"], limit=2_000_000)
    result = json.loads(subprocess.check_output([binary,"--offline-lower"],input=json.dumps(query).encode()))
    return dict(index=i,query=query,trained=pair["trained"],**result)

if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool, (out/"bounds.jsonl").open("w") as f:
        for r in pool.map(solve,pairs):
            print(json.dumps(r),file=f,flush=True)
