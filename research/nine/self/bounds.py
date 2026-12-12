"""Post-training only. Never read by learning or race scripts."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import json
import gzip
from play import folder,key
from learn import replay
from mine import solver,run


def proof(row):
    i = row["index"]
    arm = row["kept"][0]
    header,*turns,end = map(json.loads,gzip.open(folder/"train"/f"{i:03}-{arm}.gz"))
    assert header["args"][0]==key(i,False) and len(turns)==row["best"]
    stream,_ = replay(key(i,False),turns)
    query = dict(rows=turns[0]["rows"],stream=list(stream),hold=None,
                 witness=len(turns),limit=8000000,disable_roof=True)
    result = json.loads(run([solver,"--offline-lower"],query))
    assert result["lower"]<=len(turns)
    return dict(index=i,arm=arm,pieces=len(turns),**result)


if __name__=="__main__":
    rows = json.loads((folder/"selection.json").read_text())["rows"]
    with ThreadPoolExecutor(3) as pool:
        checks = list(pool.map(proof,[r for r in rows if r["saved"]]))
    print(Counter(r["pieces"]-r["lower"] for r in checks))
    (folder/"bounds.json").write_text(json.dumps(checks,indent=2)+"\n")
