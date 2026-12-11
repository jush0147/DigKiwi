"""Offline bounds in a separate process after all decisions and replay checks."""
import gzip
import json
import subprocess
import sys
from pathlib import Path

out = Path(__file__).resolve().parent
bins = Path(sys.argv[1]).resolve()
for index in map(int,sys.argv[2:]):
    with gzip.open(out/"raw"/f"{index:03}.gz") as f:
        record = json.load(f)
    with gzip.open(out.parent/"real_preview"/"fresh"/f"{index:03}-formal.gz") as f:
        header,*turns,end = map(json.loads,f)
    stream = []
    for t in turns:
        visible = [t["cur"],*t["q"]]
        stream.extend(visible[-(t["draws"]-len(stream)):])
        assert stream[-6:]==visible
    for pos in range(0,len(stream),7):
        bag = stream[pos:pos+7]
        assert len(set(bag))==len(bag)
    n = len(record["best"])
    query = dict(rows=turns[0]["rows"],stream=stream,hold=None,witness=n,limit=8_000_000)
    def call(flag):
        return json.loads(subprocess.check_output([bins/"known_window",flag],input=json.dumps(query).encode()))
    result = call("--offline-lower")
    lower = result["lower"]
    if result["tests"] and result["tests"][-1][1]=="RELAXED-POSSIBLE":
        query.update(g=9,cap=lower)
        answer = call("--offline-physical")
        result["offline_physical"] = answer
        if answer["tests"][0][1]=="PROVED-UNSAT":
            lower += 1
        if answer["route"]:
            replay = dict(seed=record["seed"],prefix=[],suffix=answer["route"],shorter=lower)
            subprocess.run([bins/"astra_9l","--replay-finite-route"],
                           input=json.dumps(replay).encode(),check=True)
    assert lower<=n
    (out/"raw"/f"{index:03}.json").write_text(json.dumps(
        dict(index=index,query=query,result=result,lower=lower),indent=2)+"\n")
