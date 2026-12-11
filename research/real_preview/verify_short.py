"""Post-game lower bounds, using the real sequence only after play."""
from pathlib import Path
import gzip
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"known_window"
def verify(r):
    file = out/"fresh"/f'{r["index"]:03}-preview512.gz'
    header,*turns,end = map(json.loads,gzip.open(file))
    stream = []
    for t in turns:
        q = [t["cur"],*t["q"]]
        stream.extend(q[-(t["draws"]-len(stream)):])
        assert stream[-6:]==q
    query = dict(rows=turns[0]["rows"],stream=stream,hold=None,witness=end["pieces"],limit=8_000_000)
    result = json.loads(subprocess.check_output([binary,"--offline-lower"],input=json.dumps(query).encode()))
    return dict(index=r["index"],query=query,**result)
with ThreadPoolExecutor(3) as pool:
    cases = json.loads((out/"shorter.json").read_text())
    results = list(pool.map(verify,[r for r in cases if r["mode"]=="preview512"]))
    (out/"bounds.json").write_text(json.dumps(results,indent=2)+"\n")
    print([(r["index"],r["witness"],r["lower"]) for r in results])
