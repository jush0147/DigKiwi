"""Post-hoc common-state checks on the previous panel, excluded from outcomes."""
import csv
import gzip
import json
import subprocess
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter

folder = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"zero_local"


def inspect(i):
    raw = gzip.decompress((folder.parent/"full/raw"/f"{i:02}-A.gz").read_bytes())
    game = list(map(json.loads,raw.splitlines()))
    seed = game[0]["args"][0]
    payload = dict(game=game)
    for slot,arm in zip("BC","FR"):
        # B,C are the two proposal slots in zero_audit, not the policy names.
        data = subprocess.check_output(["prlimit","--cpu=210:210","--",binary,seed,arm,"probe"],input=raw)
        (folder/"probes"/f"{i:02}-{arm}.gz").write_bytes(gzip.compress(data,mtime=0))
        payload[slot] = list(map(json.loads,data.splitlines()))
        assert payload[slot][0]["args"][-1]==arm
    summary = subprocess.check_output([binary,"audit"],input=json.dumps(payload).encode())
    details = [t for t in map(json.loads,summary.splitlines()) if "agree" in t]
    rows = []
    for out,f,r in zip(details,payload["B"][1:-1],payload["C"][1:-1],strict=True):
        assert f["turn"]==r["turn"]==out["turn"]
        terminal = r["terminal"]
        assert f["profile"]["exact"]==r["profile"]["exact"]==terminal
        assert f["plan"]==r["g"] and r["plan"]==(r["g"] if terminal else 32)
        if terminal:
            assert f["proposal"]==r["proposal"] and f["nodes"]==r["nodes"]
        af,ar,fr = out["agree"]
        rows.append(dict(index=i,turn=out["turn"],g=r["g"],terminal=int(terminal),
            same_AF=int(af),same_AR=int(ar),same_FR=int(fr),dig_F=out["probe_dig"][1],
            dig_R=out["probe_dig"][2],finish_F=int(f["profile"]["goal"] is True)))
    return rows


if __name__=="__main__":
    (folder/"probes").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        rows = [r for group in pool.map(inspect,range(12)) for r in group]
    with (folder/"probes.csv").open("w") as f:
        w = csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(Counter((r["terminal"],r["same_FR"]) for r in rows))
