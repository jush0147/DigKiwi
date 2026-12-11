"""Change one actual BC-4 decision, then let formal BC-4 play to completion."""
import json
import gzip
from concurrent.futures import ThreadPoolExecutor
import subprocess
from audit import bins, data, out, history

def run(r):
    original = gzip.open(data/"dev"/f'{r["index"]:03}-base.gz').read()
    header, *base, end = map(json.loads,original.splitlines())
    t = r["turn"]
    assert header["args"] == [r["seed"],"9","0","formal","base"]
    assert [a["path"] for a in base] == r["prefix"] + r["bc4"]
    forced = r["prefix"] + r["other"][:1]
    raw = subprocess.check_output([bins/"astra_9l",r["seed"],"9",str(t+1),"formal","base","fork9"],
                                  input=json.dumps(forced).encode())
    subprocess.run([bins/"astra_9l","--replay"],input=raw,check=True)
    _, *turns, result = map(json.loads,raw.splitlines())
    for i in range(t+1):
        for key in ("rows","cur","hold","q","g","mask","draws","deadline"):
            assert base[i][key] == turns[i][key]
    a,b = [list(history(rows))[-1] for rows in (base,turns)]
    assert a.startswith(b) or b.startswith(a)
    (out/f'formal-{r["index"]}.jsonl.gz').write_bytes(gzip.compress(raw,mtime=0))
    print(r["index"],t+1,end["pieces"],result["pieces"],a,b,flush=True)

records = json.loads((out/"forks.json").read_text())
with ThreadPoolExecutor(2) as pool:
    list(pool.map(run,[r for r in records if r["challenger"]<r["original"]]))
