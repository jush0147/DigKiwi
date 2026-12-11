"""Export complete shorter answers on the development seeds, once per race."""
import gzip
import json
from pathlib import Path
import subprocess
import sys

out = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"astra_9l"
arm = json.loads((out/"decision.json").read_text())["selected"]
def load(i, arm):
    with gzip.open(out/"dev"/f"{i:03}-{arm}.gz") as file:
        return list(map(json.loads,file))

answers = []
for i in range(12):
    a, b = load(i,"base"),load(i,arm)
    assert a[0]["args"][0] == b[0]["args"][0]
    if b[-1]["status"] != "finish" or a[-1]["status"] != "finish":
        continue
    if b[-1]["pieces"] < a[-1]["pieces"]:
        answer = dict(dev=i, seed=b[0]["args"][0], original=a[-1]["pieces"],
                      shorter=b[-1]["pieces"], prefix=[], suffix=[r["path"] for r in b[1:-1]])
        subprocess.run([binary,"--replay-finite-route"],input=json.dumps(answer).encode(), check=True)
        answers.append(answer)
(out/"model-shorter-dev.json").write_text(json.dumps(answers,indent=2)+"\n")
