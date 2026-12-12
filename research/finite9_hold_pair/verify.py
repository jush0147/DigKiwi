"""Independent follow-up. Nomination uses only the first three suffixes."""
from hold_pairs import suffix, CASES, DATA, N, Path, ex, gzip, json, play, sys

def nominate(rows):
    selected=[]
    for i,(_,s) in enumerate(CASES):
        first=[g for g in rows if g["seed"]==s and g["suffix"] in range(suffix(i,0),suffix(i,3))]
        assert len(first)==6
        if first and sum(ex.objective(g)-ex.objective(b) for b,g in zip(first[::2],first[1::2],strict=True))<=-3:
            selected.append((i,first[1]["variant"]))
    return selected

if __name__=="__main__":
    out=Path(sys.argv[1])
    out.mkdir(parents=True,exist_ok=True)
    selection=nominate(ex.load(DATA/"games.jsonl.gz"))
    print("selected",selection,flush=True)
    jobs=[(i,j,a) for i,v in selection[:4] for j in range(N,N+10) for a in ("base",v)]
    with gzip.open(DATA/"extra.jsonl.gz","wt") as f:
        for batch in (jobs[:4],jobs[4:]):
            if batch:
                ex.execute(batch,lambda k:play(out,k),4)
                results=[play(out,k) for k in batch]
                cpu=sum(r["cpu_ticks"] for r in results)/100
                print(len(batch),cpu,flush=True)
                assert cpu<=8*len(batch)
                for row in results:
                    print(json.dumps(row,separators=(",",":")),file=f)
