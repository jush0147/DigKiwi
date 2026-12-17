import csv
import gzip
import json
import sys
from collections import Counter
from run import out, check

writer = csv.writer(sys.stdout,lineterminator="\n")
writer.writerow(["case","baseline","one_route","status","old","bc4","search","policy_cpu_s"])
for case in ("a","b","c","d","new1"):
    src = out/"new1-base.jsonl.gz" if case=="new1" else out.parent/"bc4_challenge"/f"{case}-base.jsonl.gz"
    base=gzip.decompress(src.read_bytes())
    data=gzip.decompress((out/f"{case}.jsonl.gz").read_bytes())
    from contextlib import redirect_stdout
    with redirect_stdout(sys.stderr):
        check(case,base,data)
    _,*turns,end=map(json.loads,data.splitlines())
    winners=Counter(r["winner"] for t in turns for r in t["routes"])
    writer.writerow([case,json.loads(base.splitlines()[-1])["pieces"],end["pieces"],end["status"],
                     winners["old"],winners["bc4"],winners["search"],end["policy_cpu_us"]/1e6])
