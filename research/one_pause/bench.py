"""Rotating order, six runs each. Includes startup, I/O and Z generation."""
import json
import statistics
import subprocess
import time
from itertools import permutations

records = open("target/states","rb").readlines()
selected = [x for x in records if len(json.loads(x)[3][2]) < 5 and json.loads(x)[3][1][0] != "-"]
assert len(selected) == 282
for name, values in (("all", records), ("cross", selected)):
    payload = b"".join(values)
    times = {k: [] for k in ["packed","scalar","cold"]}
    for order in permutations(times):
        for mode in order:
            start = time.perf_counter()
            subprocess.run(["target/release/one-pause",mode],input=payload,stdout=subprocess.DEVNULL,check=True)
            times[mode].append(round(time.perf_counter()-start,5))
    for mode in times:
        print(name,mode,times[mode],statistics.median(times[mode]),flush=True)
