from duel import CASES,ORIGINAL,run,trajectory_queue,ex,sys

def pairs(rows):
    return zip(rows[::2],rows[1::2],strict=True)

def check_pair(x,y):
    assert [t["inputs"] for t in x["roll_in"]]==[t["inputs"] for t in y["roll_in"]]
    stream=trajectory_queue(x["turns"])
    for idx,p in trajectory_queue(y["turns"]).items():
        assert stream.setdefault(idx,p)==p
    for l,(u,v) in enumerate(zip(x["turns"],y["turns"]),1):
        assert u["before"]==v["before"]
        if u["inputs"]!=v["inputs"]:
            return l
    assert len(x["turns"])==len(y["turns"])
    return 0

def forks(rows):
    return [(i,l) for i,(x,y) in enumerate(pairs(rows)) if (l:=check_pair(x,y))]

def replay(tag,original,points,indices,out):
    jobs=[(i,a,913492001+100*i+j,l) for i,l in points for j in indices for a in ("base","once_plain160")]
    rows=run(tag,jobs,out)
    for (x,y),(i,_,w,l) in zip(pairs(rows),jobs[::2],strict=True):
        assert check_pair(x,y)==l
        for g,r in zip((x,y),original[2*i:2*i+2],strict=True):
            for u,v in zip(g["turns"][:l],r["turns"][:l],strict=True):
                assert u["before"]==v["before"] and u["inputs"]==v["inputs"]
    # Distinct RNG labels need not imply distinct revealed pieces. Record the
    # actual ordered draws too, to detect an ineffective fork.
    for i,l in points:
        streams={tuple(sorted(trajectory_queue(g["turns"]).items()))
                 for g in rows[::2] if g["seed"]==CASES[i][1]}
        assert len(streams)>1
    return rows

def deltas(rows):
    return [ex.objective(y)-ex.objective(x) for x,y in pairs(rows)]

def study(out):
    orig=run("original",ORIGINAL,"audit")
    points=forks(orig)
    print("forks",points,flush=True)
    subset=points[:12]
    rows=replay("paired",orig,subset,range(6),out)
    selected=[p for j,p in enumerate(subset) if sum(deltas(rows[j*12:j*12+6]))<=-3]
    print("selected",selected,flush=True)
    extra=replay("extra",orig,selected[:4],range(6,16),out)
    return orig,points,rows,selected,extra

if __name__=="__main__":
    study(sys.argv[1])
