"""Post-hoc paired trajectory diagnostics and a development probe replay."""
import csv
import gzip
import json
import statistics
import subprocess
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent
binary = Path(sys.argv[1]).resolve()/"zero_local"


def load(p):
    return list(map(json.loads,gzip.open(p)))


def probe():
    game = load(folder.parent/"refill/raw/00-A.gz")
    # B and C are the input slots used by the replay tool.
    data = {"game":game}
    for slot,a in zip("BC","RW"):
        raw = (folder/"probes"/f"00-{a}.gz")
        if not raw.exists():
            replay = b"\n".join(json.dumps(t).encode() for t in game)
            out = subprocess.check_output([binary,game[0]["args"][0],a,"probe"],input=replay)
            raw.write_bytes(gzip.compress(out,mtime=0))
        data[slot] = load(raw)
        assert data[slot][0]["args"][4]==a and data[slot][0]["probe"]
    check = subprocess.check_output([binary,"audit"],input=json.dumps(data).encode())
    samples = [s for s in map(json.loads,check.splitlines()) if "agree" in s]
    for t,r,w in zip(samples,data["B"][1:-1],data["C"][1:-1],strict=True):
        assert r["turn"]==w["turn"]==t["turn"]
        assert r["world_width"]==36 and w["world_width"]==(36 if r["terminal"] else 108)
        if r["terminal"]:
            assert r["proposal"]==w["proposal"] and r["nodes"]==w["nodes"]
    print("pilot",len(samples),"terminal",sum(t["terminal"] for t in data["B"][1:-1]))


def state(t):
    return [t[k] for k in ("rows","deadline","cur","hold","q","mask","draws","g","spawned","remaining")]


def compare(i):
    r,w = [load(folder/"raw"/f"{i:02}-{a}.gz")[1:-1] for a in "RW"]
    # Compare post-lock observations rather than literal keypress strings.
    t = next(j for j in range(1,min(len(w),len(r))) if state(r[j])!=state(w[j]))
    assert state(r[t-1])==state(w[t-1])
    rows = dict(index=i,first_different_lock=t,visible=r[t-1]["g"],delta=len(w)-len(r))
    for name,seq in zip("RW",(r,w)):
        rows[name+"_nodes"] = sum(s["nodes"] for s in seq[:t])
        rows[name+"_cpu_us"] = sum(p[1] for s in seq[:t] for p in s["profile"]["stages"])
    return rows


if __name__=="__main__":
    probe()
    rows = [compare(i) for i in range(20)]
    with (folder/"prefix.csv").open("w") as f:
        writer = csv.DictWriter(f,rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    turns = [r["first_different_lock"] for r in rows]
    print("first divergence",turns,"median",statistics.median(turns))
    for a in "RW":
        print(a,sum(turns),sum(r[a+"_nodes"] for r in rows),sum(r[a+"_cpu_us"] for r in rows)/1e6)
    report = json.loads((folder/"results.json").read_text())
    for a in "ARW":
        r = report[a]
        print(a,"per CPU hour", {k:round(v*r["games_per_cpu_hour"]/20,3) for k,v in r["within"].items()})
