"""Post-hoc example with largest spread. Offline fixed-stream bound only."""
import csv
import gzip
import json
import sys
import subprocess
from pathlib import Path
from loss_run import folder,weights,key
from multi_eval import replay,action

rows = list(csv.DictReader((folder/"test.csv").open()))
def spread(row):
    scores = [int(row[k]) for k in weights]
    return max(scores)-min(scores)

example = max(rows,key=spread)
i = int(example["index"])
winner = min(weights,key=lambda a:int(example[a]))
actions = {}
report = dict(index=i,winner=winner,spread=spread(example),arms={})
for arm in weights:
    header,*turns,end = map(json.loads,gzip.open(folder/"test"/f"{i:03}-{arm}.gz"))
    assert end["status"]=="finish"
    stream,steps = replay(key(i),turns)
    actions[arm] = list(map(action,steps))
    report["arms"][arm] = dict(pieces=len(turns),garbage_before=[t["g"] for t in turns],
                               first_change_vs_base=next((j+1 for j,(x,y) in enumerate(
                                   zip(actions["base"],actions[arm])) if x!=y),None))
    if arm==winner:
        query = dict(rows=turns[0]["rows"],stream=list(stream),hold=None,
                     witness=len(turns),limit=8000000,disable_roof=True)
solver = Path(sys.argv[1]).resolve()/"known_window"
report["fixed_stream_only"] = json.loads(subprocess.check_output(
    [solver,"--offline-lower"],input=json.dumps(query).encode()))
print(report)
(folder/"case.json").write_text(json.dumps(report,indent=2)+"\n")
