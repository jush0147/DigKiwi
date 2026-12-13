"""Reprice only fallback worlds. Wider searches are a diagnostic, not ground truth."""
from collections import Counter
import csv,gzip,json,sys
from statistics import mean,median
from probe import check,folder,options
sys.path.insert(0,str(folder.parents[1]/"zero_local"))
from analyze import interval,save

def price(p,fee):
    return min(v+fee*(6-k) for k,v in enumerate(p) if v is not None)

def rank(v):
    assert len(v)==16 and min(v)>0
    return (75*(sum(v)//16)+25*(sum(sorted(v)[-4:])//4))//100

def validate(t):
    draw=t["draw"]
    values=dict(draw["scores"])
    if values:
        assert len(draw["queues"])==len(draw["holes"])==16
        for q,h in zip(draw["queues"],draw["holes"]):
            assert q[:6]==list(map("IOTSZJL".index,[t["cur"],*t["q"]]))
            mask=t["mask"]
            for c in q[6:]:
                assert mask & (1<<c)
                mask=(mask^(1<<c)) or 127
            prev=(1023^t["rows"][0]).bit_length()-1
            for x in h:
                assert 0<=x<10 and x!=prev
                prev=x
        assert min(values,key=lambda k:(rank(values[k]),k))==draw["chosen"]
    fb={(k,w):p for k,w,p in draw.get("fallback",[])}
    for (k,w),p in fb.items():
        assert price(p,350)==values[k][w]
    calls,hits,_=t["profile"]["six"]
    assert calls==16*len(values) and hits+len(fb)==calls
    return values,fb

times=[]
states=[]
matches=[]
for i in range(12):
    raw={a:gzip.decompress((folder/"raw"/f"{i:02}-{a}.gz").read_bytes()) for a in options}
    runs=check(i,raw)
    row=dict(index=i)
    for a in options:
        row[a+"_s"]=json.loads(raw[a].splitlines()[-1])["cpu_us"]/1e6
        row[a+"_nodes"]=sum(t["nodes"] for t in runs[a])
    times.append(row)
    for t,u in zip(runs["base"],runs["wide"],strict=True):
        v,fb=validate(t)
        wide,miss=validate(u)
        if not v:
            continue
        start=dict(index=i,turn=t["turn"],g=t["g"])
        rescored={k:list(vec) for k,vec in v.items()}
        nofee={k:list(vec) for k,vec in v.items()}
        for (k,w),p in fb.items():
            nofee[k][w]=price(p,0)
            if (k,w) in miss:
                continue
            rescored[k][w]=wide[k][w]
            matches.append(dict(**start,root=k,world=w,original=v[k][w],no_fee=nofee[k][w],extended=wide[k][w]))
        best=lambda vals:min(vals,key=lambda k:(rank(vals[k]),k))
        old=best(v)
        states.append(dict(**start,calls=len(v)*16,miss=len(fb),extended_miss=len(miss),
            chosen_miss=sum(k==old for k,w in fb),original=old,no_fee=best(nofee),
            repaired=best(rescored),extended=best(wide)))
save(folder,"timing.csv",times)
save(folder,"states.csv",states)
save(folder,"recovered.csv",matches)
def total(rows,key):
    return sum(r[key] for r in rows)
def summarize(ids):
    a,b,c=([r for r in data if r["index"] in ids] for data in (times,states,matches))
    o=dict(positions=len(a)*12,reranked=len(b),calls=total(b,"calls"),miss=total(b,"miss"),
           extended_miss=total(b,"extended_miss"),chosen_miss=total(b,"chosen_miss"),recovered=len(c))
    for name in options:
        for suffix in ("_s","_nodes"):
            o[name+suffix]=total(a,name+suffix)
    savings=[1-r["skip_s"]/r["base_s"] for r in a]
    o.update(faster=sum(s>0 for s in savings),mean_saving=mean(savings),ci=interval(savings))
    for mode in ("original","no_fee"):
        err=[r[mode]-r["extended"] for r in c]
        o[mode]=dict(mean_bias=mean(err),median_bias=median(err),mae=mean(map(abs,err)))
    for mode in ("no_fee","repaired","extended"):
        o[mode+"_changes"]=sum(r[mode]!=r["original"] for r in b)
    return o
report={k:summarize(ids) for k,ids in [("first8",range(8)),("last4",range(8,12)),("all",range(12))]}
(folder/"results.json").write_text(json.dumps(report,indent=2)+"\n")
print(report["all"])
