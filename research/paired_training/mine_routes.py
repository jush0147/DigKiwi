"""Attach certified known-piece suffixes to the original legal 9L game."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import subprocess
import sys
from splits import seed

out = Path(__file__).resolve().parent
binpath = Path(sys.argv[1]).resolve() / "astra_9l"
by_source = defaultdict(list)
for line in gzip.open(out / "pairs-1000.jsonl.gz"):
    row = json.loads(line)
    by_source[row["source"]].append(row["label"])

def run(item):
    i, labels = item
    source = str(seed("train", i))
    raw = subprocess.check_output([binpath, source, "9", "0", "quick", "base"])
    _, *turns, end = map(json.loads, raw.splitlines())
    wins = []
    for y in labels:
        t = y["public"]["turn"]
        assert all(turns[t][k]==v for k,v in y["public"].items() if k!="source")
        shorter = t + y["budget"]
        if end["status"] == "finish" and shorter < end["pieces"]:
            record = dict(source=i,seed=source,turn=t,original=end["pieces"],shorter=shorter,
                prefix=[r["path"] for r in turns[:t]], suffix=y["keys"])
            subprocess.run([binpath,"--replay-finite-route"],input=json.dumps(record).encode(),check=True)
            wins.append(record)
    return wins

with ThreadPoolExecutor(2) as pool, gzip.open(out / "shorter-train.jsonl.gz","wt") as dest:
    for group in pool.map(run,by_source.items()):
        for r in group:
            dest.write(json.dumps(r,separators=(",",":"))+"\n")
