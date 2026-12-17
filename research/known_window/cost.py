"""Measure whole-process CPU on the four fresh challenger games and check determinism."""
from pathlib import Path
import csv
import gzip
import json
import resource
import subprocess
import sys

out=Path(__file__).resolve().parent
binary=Path(sys.argv[1]).resolve()
results=[]
for i in range(4):
    data=gzip.decompress((out/f"baseline/{i}.jsonl.gz").read_bytes())
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    output=subprocess.check_output(["prlimit","--cpu=45:45","--",binary,str(i),"96"],input=data)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime
    actual=list(map(json.loads,output.splitlines()))
    reference=list(map(json.loads,gzip.open(out/f"raw/fresh-{i}.jsonl.gz")))
    assert actual[:-1]==reference[:-1]
    assert all(actual[-1][k]==reference[-1][k] for k in ("status","pieces","cleared"))
    results.append((i,cpu))
with (out/"process_cpu.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(("case","cpu_s"))
    w.writerows(results)
