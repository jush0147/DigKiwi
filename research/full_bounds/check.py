"""Cross-check the legal improvement using fewer pruning rules and replay both routes."""
from bounds import binary, panel, out
import gzip
import json
import subprocess

rows = list(map(json.loads,(out/"dev_bounds.jsonl").read_text().splitlines()))
for r in rows:
    i = r["index"]
    original = gzip.open(panel.parent/"dev"/f"{i:03}-base.gz").read()
    other = gzip.open(out/f"dev-{i:02}.gz").read()
    for raw in [original,other]:
        subprocess.run([binary.parent/"astra_9l","--replay"],input=raw,check=True)
    assert json.loads(original.splitlines()[0])["args"][0]==json.loads(other.splitlines()[0])["args"][0]
    if i==5:
        query = dict(r["query"],disable_roof=True)
        result = json.loads(subprocess.check_output([binary,"--offline-lower"],input=json.dumps(query).encode()))
        assert result["lower"]==12
        (out/"no_roof.json").write_text(json.dumps(result,indent=2)+"\n")
    if i==10:
        query = dict(r["query"],g=9,cap=13)
        result = json.loads(subprocess.check_output([binary,"--offline-physical"],input=json.dumps(query).encode()))
        if result["route"]:
            replay = dict(seed=json.loads(original.splitlines()[0])["args"][0],prefix=[],
                          suffix=result["route"],shorter=13)
            subprocess.run([binary.parent/"astra_9l","--replay-finite-route"],input=json.dumps(replay).encode(),check=True)
        (out/"dev10-offline.json").write_text(json.dumps(result,indent=2)+"\n")
