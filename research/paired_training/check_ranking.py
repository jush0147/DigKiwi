"""Diagnostic on later training sources never used in the 300-pair fit."""
import gzip
import json
from pathlib import Path
import numpy as np

out = Path(__file__).resolve().parent
def weights(path, line):
    return np.fromstring(path.read_text().splitlines()[line], sep=" ")

baseline = out.parents[1] / "models/spatial_bc4.txt"
correction = (weights(out/"model-300.txt",5)-weights(baseline,5))*weights(baseline,2)
pairs = list(map(json.loads,gzip.open(out/"pairs-1000.jsonl.gz")))
used = {row["source"] for row in pairs[:300]}
before, after = [], []
for row in pairs[300:]:
    if row["source"] in used:
        continue
    y = row["label"]
    margin = (y["bad"]["score"]-y["good"]["score"])/100
    change = np.subtract(y["bad"]["dense"], y["good"]["dense"]) @ correction
    before.append(margin>0)
    after.append(bool(margin+change>0))
result=dict(count=len(after),base=sum(before),trained=sum(after),
            corrected=sum(a and not b for b,a in zip(before,after)),
            reversed=sum(b and not a for b,a in zip(before,after)))
(out/"ranking.json").write_text(json.dumps(result,indent=2)+"\n")
