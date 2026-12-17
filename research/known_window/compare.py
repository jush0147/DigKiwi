"""Compare two replayable known-source witnesses at identical problem entries."""
import csv
import gzip
import json
from pathlib import Path

out = Path(__file__).resolve().parent
repo = out.parents[1]

def read(path):
    return list(map(json.loads, gzip.decompress(path.read_bytes()).splitlines()))

def main():
    results=[]
    for file in ("games.csv","fresh.csv"):
        for case in csv.DictReader((out/file).open()):
            t=int(case["turn"])
            _,*states,end=read(repo/case["source"])
            initial=states[t]
            known=[initial["cur"],*initial["q"]]
            hold=initial["hold"]
            pos=0
            best=(0,0)
            for i,row in enumerate(states[t:]):
                current=known[pos] if pos<len(known) else None
                if "Hold" in row["path"]:
                    if hold is None:
                        pos+=1
                        played=known[pos] if pos<len(known) else None
                    else:
                        played=hold
                    hold=current
                else:
                    played=current
                if played is None: break
                pos+=1
                # Store a witness only when all compatible post-lock spawns are safe.
                if any(row["rows"][15:]) or any(c!=" " for c in row["deadline"]):break
                left=states[t+i+1]["g"] if t+i+1<len(states) else 0
                best=min(best,(left-initial["g"],i+1))
            p=read(out/"raw"/(case["case"]+".jsonl.gz"))[t+1]["plans"][0]
            results.append(dict(case=case["case"],bc_digs=-best[0],bc_locks=best[1],
                                search_digs=p["digs"],search_locks=p["locks"],
                                better_bc_witness=best<(-p["digs"],p["locks"]) and best[0]<0))
    with (out/"entry_comparison.csv").open("w") as f:
        w=csv.DictWriter(f,fieldnames=results[0].keys(),lineterminator="\n")
        w.writeheader();w.writerows(results)
if __name__=="__main__":main()
