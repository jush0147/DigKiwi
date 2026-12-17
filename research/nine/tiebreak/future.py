"""Preselect up to three different-result states plus the separate rescue case."""
from run import here,os,csv,hashlib,model,digest,cases,run,ProcessPoolExecutor

if __name__=="__main__":
    assert not any(k.startswith("NINE_") for k in os.environ)
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    with (here/"observed.csv").open() as f:
        tags=sorted({r["tag"] for r in csv.DictReader(f)
                     if r["tag"]!="extra" and r["pieces"]!=r["original"]})[:3]+["extra"]
    selected=[c for c in cases() if c[0] in tags]
    assert len(selected)==len(tags)
    jobs=[(c,i,j) for j in range(8) for c in selected for i in c[-1]]
    print(tags,len(jobs),flush=True)
    with ProcessPoolExecutor(4) as pool:
        rows=list(pool.map(run,jobs))
    with (here/"future.csv").open("w") as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
