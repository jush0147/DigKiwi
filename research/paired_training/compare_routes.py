"""Offline diagnosis after model selection. Compare to the actual formal BC-4 suffix."""
import gzip
import json
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()
assert (out / "decision.json").exists()
comparison = []
for i in range(12):
    data = list(map(json.loads, gzip.open(out / "dev" / f"{i:03}-base.gz")))
    header, *turns, end = data
    if end["status"] != "finish":
        continue
    states = [dict(r, source=i) for r in turns if r["hold"] and
              1 <= r["g"] <= 5 and set(r["deadline"]) == {" "}]
    records = subprocess.check_output([bins / "known_window", "--train-pairs"],
        input=b"\n".join(json.dumps(r).encode() for r in states))
    for r in map(json.loads, records.splitlines()):
        y = r["label"]
        if y is None:
            continue
        t = r["turn"]
        if t + y["budget"] >= end["pieces"]:
            continue
        # First verify the suffix using only the public observation.
        check = dict(y["public"], action=y["keys"][0], draws=[],
                     budget=y["budget"], replay=y["keys"][1:])
        verify = json.loads(subprocess.check_output([bins / "known_window","--finish-branch"],
                                input=json.dumps(check).encode()))
        assert verify["remaining"][-1] == 0
        comparison.append(dict(dev=i,seed=header["args"][0],turn=t,original=end["pieces"],
                 shorter=t+y["budget"],prefix=[a["path"] for a in turns[:t]],suffix=y["keys"]))
        subprocess.run([bins / "astra_9l", "--replay-finite-route"],
                       input=json.dumps(comparison[-1]).encode(), check=True)
(out / "shorter-dev.json").write_text(json.dumps(comparison,indent=2)+"\n")
