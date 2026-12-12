"""Deterministic spot check of archived BC-4 labels on each training batch."""
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from recall import bank, out, panel

sys.path.insert(0, str(bank))
from mine import complete, source


def check(i):
    saved = json.load(gzip.open(bank/"raw"/f"{i:04}.gz"))
    turns = complete(source(i), "formal")
    assert turns == saved["original"], i
    return dict(index=i,pieces=len(turns))


if __name__=="__main__":
    panel_rows = panel()
    ids = list(panel_rows)
    sample = [i for start,end in [(0,320),(320,800)] for flag in [False,True]
              for i in [j for j in ids if start<=j<end and bool(int(panel_rows[j]["saved"]))==flag][:3]]
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(check,sample))
    (out/"base-check.json").write_text(json.dumps(results,indent=2)+"\n")
