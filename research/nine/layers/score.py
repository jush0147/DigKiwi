"""Audit independent finite games and contrast decisions only on shared observations."""
import csv,gzip,json,subprocess,sys,hashlib
from statistics import mean
from play import folder,binary,arms,count,seed,model,digest
sys.path.insert(0,str(folder.parents[1]/"actual_moves"))
from audit import history,pieces,check_bags
sys.path.insert(0,str(folder.parents[1]/"zero_local"))
from analyze import interval,save

def score(v):
    n=len(v)
    k=(n+2)//3
    assert min(v)>0
    return (70*(sum(v)//n)+30*(sum(sorted(v)[-k:])//k))//100

def audit(a,ts,skip=0):
    streams=list(history(ts))
    for t,stream in zip(ts[skip:],streams[skip:],strict=True):
        assert t["g"]==t["remaining"] and t["spawned"]==9 and t["nodes"]>0
        l=t["layer"]
        if l.get("fallback"): continue
        if "known" in l:
            assert t["g"]<=l["known"]<=6+int(t["hold"] is not None)+int(t["mask"].bit_count()==1)
            continue
        roots=l["roots"]
        assert len({r["id"] for r in roots})==len(roots)
        assert all(r["progress"]<=r["direct"] for r in roots)
        assert [r["id"] for r in roots]==[r["id"] for r in sorted(roots,key=lambda r:(r["progress"],r["id"]))]
        if a in "DK":
            name="direct" if a=="D" else "progress"
            assert l["pick"]==min(roots,key=lambda r:(r[name],r["id"]))["id"]
            assert "queues" not in l
            continue
        mask=t["mask"]
        known=6+int(mask.bit_count()==1)
        assert l["visible"]==known
        qs=l["queues"]
        assert len(qs)==(18 if mask.bit_count()==2 else 30)
        for q in qs:
            assert len(q)==min(15,max(known+int(t["hold"] is not None)+3,t["g"]+8))+5*(a=="E")
            text="".join(pieces[p] for p in q)
            assert text[:6]==stream[-6:]
            check_bags(stream+text[6:])
        ranks=[]
        for r in roots:
            assert len(r["scores"])==len(qs) and r["finished"]>>len(qs)==0
            ranks.append([r["id"],score(r["scores"])])
        assert l["rank"]==sorted(ranks,key=lambda p:(p[1],p[0]))
        assert l["pick"]==l["rank"][0][0]
    return streams[-1]

def short(l):
    return [(r["id"],r["direct"],r["progress"]) for r in l["roots"]]

def common(x,y):
    assert all(x[k]==y[k] for k in ("turn","rows","hold","q","mask","draws","cur","g","deadline"))
    l,r=x["layer"],y["layer"]
    if "known" in l or l.get("fallback"):
        assert l==r and x["path"]==y["path"]
        return True
    assert short(l)==short(r)
    assert (l["pick"]==r["pick"])==(x["path"]==y["path"])
    if "queues" in l and "queues" in r:
        for q,v in zip(l["queues"],r["queues"],strict=True):
            assert q[:min(len(q),len(v))]==v[:min(len(q),len(v))]
    return x["path"]==y["path"]

def first(xs,ys):
    for x,y in zip(xs,ys):
        if not common(x,y):
            return x["turn"]+1
    assert len(xs)==len(ys)
    return None

def summary(games,arm):
    group=[r for r in games if r["arm"]==arm]
    costs=[r["cost"] for r in group]
    return dict(mean=mean(costs),distribution=sorted(costs),fail=costs.count(49),
                cpu=mean(r["cpu_s"] for r in group),nodes=mean(r["nodes"] for r in group),
                within={k:sum(v<=k for v in costs) for k in (12,13,14,15)})

def main():
    assert hashlib.sha256(model.read_bytes()).hexdigest()==digest
    assert len(list((folder/"raw").glob("*.gz")))==count*4
    assert len({seed(i) for i in range(count)})==count
    games,paired,opening,mismatches=[],[],[],[]
    for i in range(count):
        streams,ts,costs=[],{},{}
        for a in arms:
            raw=gzip.decompress((folder/"raw"/f"{i:02}-{a}.gz").read_bytes())
            h,*turns,end=map(json.loads,raw.splitlines())
            assert h["arm"]==a and h["args"]==[seed(i),"9","0","formal","deep",str(model)] and h["sha256"]==digest
            assert end["status"] in ("finish","cap","topout","no_move") and end["pieces"]==len(turns)
            finish=end["status"]=="finish"
            mode={"finish":"--replay","cap":"--replay-cap"}.get(end["status"],"--replay-failed")
            actual=subprocess.check_output([binary,mode],input=raw)
            hits=list(map(json.loads,actual.splitlines()))
            assert len(hits)==sum("pick" in t["layer"] for t in turns)
            before=len(mismatches)
            for x in hits:
                t=turns[x["lock"]-1]
                if x["actual"]!=t["layer"]["pick"]:
                    mismatches.append(dict(index=i,arm=a,lock=x["lock"],planned=t["layer"]["pick"],
                                           actual=x["actual"],height=sum(bool(v) for v in t["rows"]),status=end["status"]))
            if finish: assert len(mismatches)==before
            streams.append(audit(a,turns))
            ts[a]=turns
            costs[a]=len(turns) if finish else 49
            games.append(dict(index=i,seed=seed(i),arm=a,status=end["status"],cost=costs[a],cpu_s=h["cpu_s"],
                nodes=sum(t["nodes"] for t in turns),mismatches=len(mismatches)-before,
                fallback=sum("fallback" in t["layer"] for t in turns),comparisons=sum("roots" in t["layer"] for t in turns)))
        longest=max(streams,key=len)
        assert all(longest.startswith(s) for s in streams)
        row=dict(index=i,**costs)
        for p,q in ("EM","MK","KD","MD","EK","ED"):
            # Shorter sampled queues first.
            row[p+q]=first(ts[q],ts[p])
        paired.append(row)
        m,e=[ts[a][0]["layer"] for a in "ME"]
        for x,y in zip(m["roots"],e["roots"],strict=True):
            n=len(x["scores"])
            idx=x["id"]
            opening.append(dict(index=i,id=idx,worlds=n,direct=x["direct"],progress=x["progress"],
                m=x["finished"].bit_count(),e=y["finished"].bit_count(),
                gained=(y["finished"]&~x["finished"]).bit_count(),lost=(x["finished"]&~y["finished"]).bit_count(),
                mscore=score(x["scores"]),escore=score(y["scores"]),
                **{a:int(ts[a][0]["layer"]["pick"]==idx) for a in arms}))
    save(folder,"games.csv",games)
    save(folder,"paired.csv",paired)
    if mismatches: save(folder,"mismatches.csv",mismatches)
    save(folder,"opening.csv",opening)
    report={a:summary(games,a) for a in arms}
    for p,q in ("EM","MK","KD","MD","EK","ED"):
        d=[r[p]-r[q] for r in paired]
        report[p+q]=dict(delta=mean(d),ci=interval(d),wins=sum(v<0 for v in d),ties=d.count(0),losses=sum(v>0 for v in d),
            same=sum(r[p+q] is None for r in paired),changed_first=sum(r[p+q]==1 for r in paired))
    for label in ["all",*arms]:
        rows=[r for r in opening if label=="all" or r[label]]
        report["opening_"+label]={k:sum(r[k] for r in rows) for k in ("worlds","m","e","gained","lost")}
    (folder/"results.json").write_text(json.dumps(report,indent=2)+"\n")
    for k,v in report.items():print(k,v)
if __name__=="__main__":
    main()
