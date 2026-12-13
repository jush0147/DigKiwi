"""Offline continuation diagnostics; new information is only read at the next lock."""
from probe import folder,check,modes
import gzip,json,sys
from collections import Counter
from statistics import mean
sys.path.insert(0,str(folder.parents[1]/"zero_local"))
from analyze import interval,save

def action(t):
    d=t["draw"]
    return d["roots"][d["chosen"]] if "chosen" in d else None

def summarize(rows):
    total=lambda k:sum(r[k] for r in rows)
    return dict(n=len(rows),**{k:total(k) for k in ("proposals","worlds","any_world","available",
        "shortlist","any_agree","agree","unanimous","unanimous_agree","distinct","overlap","prior_hits","requests")})

pairs=[]
cpu=[]
for i in range(12):
    runs={a:list(map(json.loads,gzip.open(folder/"raw"/f"{i:02}-{a}.gz"))) for a in modes}
    check(i,runs)
    info=dict(index=i)
    for a in modes:
        e=runs[a][-1]
        info[a+"_s"]=e["cpu_us"]/1e6
        info[a+"_mib"]=e["image_peak_kib"]/1024
    cpu.append(info)
    base,clear,carry,sets=(runs[a][1:-1] for a in modes)
    for j,(t,u) in enumerate(zip(base,base[1:]),1):
        if u["turn"]!=t["turn"]+1: continue
        d=t["draw"]
        nxt=u["draw"]
        chosen=action(u)
        reveal=u["draws"]-t["draws"]
        assert reveal==1+int(t["hold"] is None and t["path"].startswith("[Hold"))
        q=list(map("IOTSZJL".index,[u["cur"],*u["q"]]))
        n=u["spawned"]-t["spawned"]
        holes=[(1023^x).bit_length()-1 for x in reversed(u["rows"][:n])]
        votes=Counter()
        matched=[]
        for r,w,k in d.get("next",[]):
            if r!=d["chosen"]: continue
            votes[k]+=1
            if d["queues"][w][reveal:reveal+6]==q and d["holes"][w][:n]==holes:
                matched.append(k)
        top=min(votes,key=lambda k:(-votes[k],k)) if votes else None
        unique=len(votes)==1
        pool={nxt["roots"][r] for r,v in nxt["scores"]}
        stats=lambda rows:rows[j]["draw"].get("cache",[0,0,0])
        requests,same,prior=stats(carry)
        count,distinct,overlap=stats(sets)
        assert count==requests==stats(clear)[0]
        assert same+prior<=requests and overlap<=distinct<=count
        if u["turn"]%24==1: assert prior<=overlap
        pairs.append(dict(index=i,turn=t["turn"],g=t["g"],reveal=reveal,refill=n,
            proposals=sum(votes.values()),top=top,chosen=chosen,votes=votes.get(top,0),
            worlds=len(matched),any_world=int(bool(matched)),available=int(top in nxt["roots"]),
            shortlist=int(top in pool),any_agree=int(chosen in votes),agree=int(top is not None and top==chosen),
            unanimous=int(unique),unanimous_agree=int(unique and top==chosen),
            requests=count,same_hits=same,prior_hits=prior,clear_hits=stats(clear)[1],
            distinct=distinct,overlap=overlap))
assert len(pairs)==144
save(folder,"pairs.csv",pairs)
save(folder,"timing.csv",cpu)
report={k:summarize(sub) for k,sub in (("all",pairs),("refill",[r for r in pairs if r["refill"]]),
   ("no_refill",[r for r in pairs if not r["refill"]]))}
report["time"]={a:sum(r[a+"_s"] for r in cpu) for a in modes}
for a,b in [("clear","base"),("carry","base"),("carry","clear")]:
    diffs=[r[a+"_s"]/r[b+"_s"]-1 for r in cpu]
    report[a+"-"+b]=dict(faster=sum(x<0 for x in diffs),mean=mean(diffs),ci=interval(diffs))
report["hits"]={k:sum(r[k] for r in pairs) for k in ("same_hits","prior_hits","clear_hits")}
report["peak_mib"]={a:max(r[a+"_mib"] for r in cpu) for a in modes}
print(report)
(folder/"results.json").write_text(json.dumps(report,indent=2)+"\n")
