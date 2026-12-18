"""Describe divergences on old public traces. Endpoints are never fed back to an engine."""
from pathlib import Path
import csv
import gzip
import json
from zipfile import ZipFile
from statistics import median, mean

HERE = Path(__file__).resolve().parent
HISTORY = HERE.parent / "tail_value/results"


def load(z, i, arm):
    return list(map(json.loads, gzip.decompress(z.read(f"{i:03}-{arm}.jsonl.gz")).splitlines()))[:-1]


def summary():
    stats, rows = {}, []
    with ZipFile(HISTORY / "games.zip") as z:
        for a,b,n in [("wide","kite",480),("surge","wide",120)]:
            first = []
            total = shared = 0
            for i in range(n):
                x,y = load(z,i,a)[:161],load(z,i,b)[:161]
                same = [u["observation"] == v["observation"] for u,v in zip(x,y)]
                shared += sum(same)
                total += len(same)
                # Different next states, ignoring equivalent inputs.
                start = True
                for j in range(len(same)-1):
                    if not same[j] or same[j+1]:
                        continue
                    if start:
                        first.append(j)
                    gap = next((t for t in range(2,len(same)-j) if same[j+t]), None)
                    def gain(t):
                        if j+t >= len(same):
                            return None
                        return y[j+t]["observation"]["remaining"] - x[j+t]["observation"]["remaining"]
                    rows.append(dict(arm=a, reference=b, i=i, locked=j, first=int(start),
                                     same_again=gap, gain1=gain(1), gain6=gain(6),
                                     gain12=gain(12), gain24=gain(24)))
                    start=False
            pairs = [r for r in rows if r["arm"]==a]
            stats[a+"-"+b]=dict(n=n, shared=shared, total=total, starts_diverging=len(first),
                median_first_at=median(first), divergent=len(pairs),
                reunite_by={t:sum(r["same_again"] is not None and r["same_again"]<=t for r in pairs)
                            for t in (2,4,6,12)},
                means={t:mean(r[t] for r in pairs if r[t] is not None)
                       for t in ("gain1","gain6","gain12","gain24")})
    with (HERE / "results/divergences.csv").open("w",newline="") as f:
        w=csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (HERE / "results/history.json").write_text(json.dumps(stats,indent=2)+"\n")
    print(stats)


if __name__ == "__main__":
    summary()
