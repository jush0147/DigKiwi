"""Validate disjoint pilot / continuation work against independent full reruns."""
from probe import folder
import gzip,json,csv

def read(path):
    return list(map(json.loads,gzip.open(path)))

def risk(v):
    # 25% weight on worst quartile, same integer divisions as beam.rs.
    assert min(v)>=0
    n=len(v)
    return (3*(sum(v)//n)+sum(sorted(v,reverse=True)[:n//4])//(n//4))//4

def survivors(scores,n=4,gap=100):
    if len(scores)<=2:
        return set(scores)
    rank={k:risk(v[:n]) for k,v in scores.items()}
    first,second=sorted(rank.values())[:2]
    return {k for k,v in rank.items() if v<=max(first+gap,second)}

def compare(i,x,y,ref,focus):
    assert x["proposal"]==x["path"]==ref["path"]
    for k in ("rows","q","draws","hold","cur","mask","g","turn","path"):
        assert x[k]==y[k]==ref[k]
    a,b=x["draw"],y["draw"]
    for k in ("roots","queues","holes"):
        assert a.get(k)==b.get(k)
    s,t=dict(a["scores"]),dict(b["scores"])
    assert s.keys()==t.keys() and len(s)==len(a["scores"])==len(b["scores"])
    keep=survivors(s)
    for k,v in s.items():
        assert len(v)==16 and t[k]==v[:16 if k in keep else 4]
    assert y["profile"].get("pilot")==([len(s),len(keep)] if len(s)>2 else None)
    calls=x["profile"]["six"][0]
    used=y["profile"]["six"][0]
    assert calls==16*len(s) and used==4*len(s)+12*len(keep)
    if s:
        assert min(s,key=lambda k:(risk(s[k]),k))==a["chosen"]
        assert min(keep,key=lambda k:(risk(s[k]),k))==b["chosen"]
    same=x["proposal"]==y["proposal"]
    assert same==(a.get("chosen")==b.get("chosen"))
    if focus: assert same
    return dict(index=i,lock=x["turn"]+1,focus=int(focus),roots=len(s),kept=len(keep),
                full=calls,staged=used,changed=int(not same))

def save(name,rows):
    with (folder/name).open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

def main():
    rows=[]
    cpu=[]
    for i in range(8):
        ref=read(folder.parent/"handover/raw"/f"{i:02}-R6.gz")
        for suffix in (["","-focus"] if i in (0,6) else [""]):
            a,b=[read(folder/"probes"/f"{i:02}-{m}{suffix}.gz") for m in ("full","staged")]
            assert len(a)==len(b)==(3 if suffix else 20)
            assert a[-1]["status"]==b[-1]["status"]=="finish"
            if not suffix:
                cpu.append(dict(index=i,full_us=a[-1]["cpu_us"],staged_us=b[-1]["cpu_us"]))
            for x,y in zip(a[1:-1],b[1:-1]):
                rows.append(compare(i,x,y,ref[x["turn"]+1],bool(suffix)))
    save("fixed.csv",rows)
    save("cpu.csv",cpu)
    print([r for r in rows if r["focus"] or r["changed"]])
    print({k:sum(r[k] for r in rows if not r["focus"]) for k in ("full","staged","changed")})
    print({k:sum(r[k] for r in cpu) for k in ("full_us","staged_us")})

if __name__=="__main__":
    main()
