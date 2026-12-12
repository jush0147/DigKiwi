"""Recreate ties from the archived public second-lock enumeration."""
from run import out, forks, record, source, game, run, public, verify, gzip, json, ThreadPoolExecutor
from mine import complete


def recover(i):
    data = record(i)
    old = data["original"]
    target = len(data["improved"])
    for m,n in data["attempts"]:
        if m[:2]!=["visible",1] or n!=target:
            continue
        obs = {k:old[1][k] for k in public}
        choices = json.loads(run([game,"--opening-locks"],obs))
        prefix = [old[0]["path"],choices[m[2]]["path"]]
        race = complete(source(i),"visible",prefix)
        assert len(race)==target and race[0]["path"]==old[0]["path"]
        verify(i,old,0,[r["path"] for r in race])
        return dict(index=i,method=m,turns=race)


if __name__=="__main__":
    with ThreadPoolExecutor(4) as pool, gzip.GzipFile(out/"ties.jsonl.gz","wb",mtime=0) as f:
        for r in pool.map(recover,[i for i,t in forks.items() if t==0]):
            if r:
                f.write(json.dumps(r).encode()+b"\n")
