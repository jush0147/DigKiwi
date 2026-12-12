"""Lock balanced conditional streams before running any route."""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

out = Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent))
from experiment import pieces, plan, run


def select(i):
    groups = {p:[] for p in pieces}
    j = 12
    while min(map(len,groups.values()))<3:
        q = plan(i,j)[3]
        if len(groups[q[7]])<3:
            groups[q[7]].append(j)
        j += 1
    return groups


if __name__=="__main__":
    for k in ("NINE_TRACE_ROOTS","NINE_DS_MEAN_ONLY"):
        os.environ.pop(k,None)
    groups = {i:select(i) for i in (25,254)}
    manifest = out/"samples.json"
    text = json.dumps(groups,indent=2)+"\n"
    if manifest.exists():
        assert manifest.read_text()==text
    else:
        manifest.write_text(text)
    jobs = []
    for r in range(3):
        for k,p in enumerate(pieces):
            for i in groups:
                arms = ["original","alternative"][::(-1)**(k+r+i)]
                jobs.extend((i,groups[i][p][r],arm) for arm in arms)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(run,jobs))
    (out/"games.json").write_text(json.dumps(rows,indent=2)+"\n")
