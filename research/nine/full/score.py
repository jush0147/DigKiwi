"""Independent source/physics checks plus paired whole-game and progress metrics."""
import gzip
import json
import sys
from collections import Counter,defaultdict
from statistics import mean
from run import folder,arms,n,key,audit,panel

root = folder.parents[1]
sys.path.insert(0,str(root/"zero_local"))
from analyze import save,interval,single_count
sys.path.insert(0,str(root/"actual_moves"))
from audit import history


def inspect(events,arm):
    meta,*turns,end = events
    assert not meta["probe"] and not meta["reactive"]
    replay = audit(events)
    stream = list(history(turns))[-1]
    holes = []
    total = Counter()
    steps = []
    cleared = 0
    prior = None
    pending = []
    for t,out in zip(turns,replay,strict=True):
        g = t["g"]
        assert 1<=g<=9 and t["path"]==t["proposal"]
        assert t["remaining"]==100-cleared and t["spawned"]==cleared+g
        for j,bits in enumerate(reversed(t["rows"][:g]),cleared):
            assert bits.bit_count()==9
            if j==len(holes):
                holes.append(1023^bits)
            assert holes[j]==1023^bits
        digs = out["dig"]
        assert digs in (0,1)
        # Check 9/3 independently, including normal line clears without digging.
        rest = g-digs
        refill = 9-rest if not out["lines"] else int(digs and rest<3)
        assert out["refill"]==min(100-t["spawned"],refill)
        if panel in ("width","sample64"):
            assert t["world_width"]==(108 if arm=="W" and not t["terminal"] else 36)
        if panel=="sample64":
            assert t["world_count"]==(64 if arm=="S" and not t["terminal"] else 16)
        checked = t
        if arm in ("L4","L6"):
            local = min(g,int(arm[1]))
            assert t["cut"]==g-local and t["plan"]==local
            assert t["terminal"]==(t["remaining"]==g)
            # Reuse finite C's branch checks on the planner's local task.
            checked = dict(t,g=local,remaining=local,terminal=True)
        if panel=="span":
            assert ("route" in t)==(arm in ("C2","C3") and not t["terminal"])
            route=t.get("route")
            follow=False
            if route:
                assert route["span"]==int(arm[1])
                assert route["prior"]==(pending.pop(0) if pending else None)
                follow=route["used"]
                if follow:
                    assert route["prior"] and not route["votes"] and route["chosen"] is None
                    assert not t["nodes"] and [s[0] for s in t["profile"]["stages"]]==["setup","follow"]
                    assert t["profile"]["skip"] is None
                else:
                    assert t["nodes"] and route["chosen"]
                    pending=[]
                    votes=route["votes"]
                    assert len(votes)<=16 and len(set(w for w,a,b in votes))==len(votes)
                    if len(votes)==16:
                        assert [w for w,a,b in votes]==list(range(16))
                        for k in range(1,route["span"]):
                            if len({v[k] for v in votes})!=1: break
                            pending.append(votes[0][k])
                assert pending==route["pending"]
            assert follow==any(s[0]=="follow" for s in t["profile"]["stages"])
        stats = Counter(single_count(checked,{"A":"A","R":"R","R6":"R","U":"R","P":"R","G":"R","C2":"R","C3":"R","W":"R","S":"R","F":"B"}.get(arm,"C")))
        if arm!="A":
            assert stats["mlp"]==stats["linear"]==0
        del stats["mlp"],stats["linear"]
        stats.update(digs=digs,refill=out["refill"],cap=out["cap"],
                     skims=out["lines"]-digs,blank=int(not out["lines"]),
                     refill_turn=int(out["refill"]>0),terminal_locks=int(t["terminal"]))
        if panel in ("six","handover","staged","guard","span"):
            assert t["world_count"]==16 and t["world_width"]==36 and "cut" not in t
            enabled = arm in ("R6","U","P","G","C2","C3") and not t["terminal"]
            assert t.get("target",0)==6*enabled
            calls,hits,locks=t["profile"]["six"]
            assert calls>=hits>=0 and locks>=6*hits
            assert (calls>0)==(enabled and bool(stats["pimc"]))
            stats.update(six_calls=calls,six_hits=hits,six_locks=locks)
        if panel in ("staged","guard","span"):
            pilot=t["profile"].get("pilot")
            if arm in ("P","G","C2","C3") and calls>32:
                before,after=pilot
                assert 2<=after<=before and before>2 and calls==before*4+after*12
            else:
                assert pilot is None and calls%16==0
                before=after=calls//16
            if panel=="guard":
                rescue=t["profile"].get("rescue")
                assert (rescue is not None)==(arm=="G" and pilot is not None)
                if rescue:
                    assert after>=3
                stats.update(rescues=int(bool(rescue)))
            stats.update(candidates=before,completed=after,saved_calls=12*(before-after),
                         screened=int(pilot is not None),reduced=int(before>after))
        if panel=="span":
            stats.update(follow=int(follow),attempt=int(bool(route and route["prior"])),
                         commitments=int(bool(route and not follow and pending)),
                         triples=int(bool(route and not follow and len(pending)==2)))
        if panel=="handover":
            assert ("contest" in t)==(arm=="U" and not t["terminal"])
            if "contest" in t:
                c=t["contest"]
                assert c["prior"]==prior and len(c["votes"])<=16
                after=len(c["scored"])
                assert after*16==calls
                before=c["before"] if c["before"] is not None else after
                if prior in c["scored"]:
                    assert after==min(before,3)
                else:
                    assert after==before
                stats.update(suggested=int(prior is not None),retained=int(prior in c["scored"]),
                             reduced=int(before>after),saved_roots=before-after,
                             accepted=int(prior is not None and prior==c["chosen"]),
                             challenged=int(prior in c["scored"] and prior!=c["chosen"]))
                votes=c["votes"]
                prior=votes[0] if len(votes)==16 and len(set(votes))==1 else None
            else:
                stats.update(suggested=0,retained=0,reduced=0,saved_roots=0,accepted=0,challenged=0)
        if panel=="rolling":
            stats.update(cropped=int(t.get("cut",0)>0),landing_mismatch=int(not t.get("landing_ok",True)))
        total.update(stats)
        cleared += digs
        if end["status"]=="finish":
            assert 4*total["locks"]==cleared+10*total["skims"]+out["cap"]
        steps.append((t,stats,cleared))
    if end["status"]=="finish":
        assert len(holes)==100 and total["refill"]==91 and cleared==100
    return stream,holes,total,steps


def main():
    indices = list(range(n))
    if "--actions-only" in sys.argv:
        assert panel=="hunt16"
        indices.remove(14)  # interrupted runner, kept separate from local timing
    else:
        assert len(list((folder/"raw").glob("*.gz")))==n*len(arms)
    seeds = {key(i) for i in range(n)}
    assert len(seeds)==n and seeds.isdisjoint(map(str,range(430001,430017))) and "219020" not in seeds
    for p in [*folder.parent.rglob("*.gz"),*(root/"zero_local/raw").glob("*.gz")]:
        # All three horizon panels intentionally share indices 0..7.
        other = p.parent.parent.name
        if panel!=other and {panel,other} <= {"rolling","hunt16","six"}:
            index = int(p.name.split("-")[0])
            if index<8:
                with gzip.open(p) as f:
                    assert json.loads(next(f))["args"][0]==key(index)
                continue
        if folder in p.parents or folder.parent/"draws" in p.parents or p.parent.name=="probes" or p.name.endswith((".json.gz",".jsonl.gz")):
            continue
        with gzip.open(p) as f:
            assert json.loads(next(f))["args"][0] not in seeds
    import hashlib
    assert seeds.isdisjoint(str(int.from_bytes(hashlib.sha256(
        f"digkiwi/train-full-v1/{j}".encode()).digest()[:8],"big")) for j in range(800))
    games,progress = [],[]
    transitions = Counter()
    phases = defaultdict(Counter)
    visible,stages = defaultdict(Counter),defaultdict(Counter)
    for i in indices:
        streams,holes = [],[]
        for arm in arms:
            with gzip.open(folder/"raw"/f"{i:02}-{arm}.gz") as f:
                events = list(map(json.loads,f))
            assert events[0]["args"]==[key(i),"100","0","zero","R6" if arm in ("U","P","G","C2","C3") else arm]
            stream,garbage,total,steps = inspect(events,arm)
            streams.append(stream)
            holes.append(garbage)
            end = events[-1]
            cpu = end["cpu_us"]/1e6
            games.append(dict(index=i,seed=key(i),arm=arm,status=end["status"],pieces=end["pieces"],
                cost=end["pieces"] if end["status"]=="finish" else 261,
                cpu_s=cpu,peak_mib=end["image_peak_kib"]/1024,final_cells=steps[-1][1]["cap"],**total))
            for t,stats,k in steps:
                # Include the lock that reaches each threshold in the preceding band.
                stop = next(v for v in (9,25,50,75,91,100) if 100-t["remaining"]<v)
                phases[arm,stop].update(locks=1,dig=stats["digs"],blank=stats["blank"],
                    blank_refill=int(stats["blank"] and stats["refill"]>0),
                    skim_only=int(not stats["blank"] and not stats["digs"]),
                    normal_lines=stats["skims"],cpu_us=stats["search_us"])
                visible[arm,t["g"]].update(stats)
                nxt = t["g"]-stats["digs"]+stats["refill"]
                assert 0<=nxt<=9
                transitions[arm,t["g"],nxt,stats["refill"]] += 1
                if stats["digs"] and k in (9,25,50,75,91,100):
                    progress.append(dict(index=i,arm=arm,cleared=k,locks=t["turn"]+1,cells=stats["cap"]))
                for stage,us,nodes,counters in t["profile"]["stages"]:
                    stages[arm,stage].update(calls=1,cpu_us=us,nodes=nodes)
        for seqs in (streams,holes):
            longest = max(seqs,key=len)
            assert all(longest[:len(s)]==s for s in seqs)
    save(folder,"phases.csv",[dict(arm=a,through=k,**counts)
        for (a,k),counts in sorted(phases.items())])
    save(folder,"transitions.csv",[dict(arm=a,before=g,after=k,refill=r,count=count)
        for (a,g,k,r),count in sorted(transitions.items())])
    save(folder,"games.csv",games)
    save(folder,"progress.csv",progress)
    for name,label,data in [("visible","g",visible),("stages","stage",stages)]:
        save(folder,name+".csv",[dict(arm=a,**{label:k},**v) for (a,k),v in sorted(data.items())])
    table = {a:[r for r in games if r["arm"]==a] for a in arms}
    report = {"included_indices":indices} if "--actions-only" in sys.argv else {}
    for a,rows in table.items():
        pcs = sorted(r["pieces"] for r in rows if r["status"]=="finish")
        avg = lambda col:mean(r[col] for r in rows)
        report[a] = dict(finish=len(pcs),distribution=pcs,mean_cost=avg("cost"),
            within={k:sum(p<=k for p in pcs) for k in (161,170,172,175,180,185,190)},
            cpu_s=avg("cpu_s"),cpu_lock=avg("cpu_s")/avg("locks"),peak_mib=max(r["peak_mib"] for r in rows),
            visible9=visible[a,9]["locks"]/sum(r["locks"] for r in rows),
            mean_g=sum(g*visible[a,g]["locks"] for g in range(1,10))/sum(r["locks"] for r in rows),
            refill_turns=avg("refill_turn"),
            games_per_cpu_hour=3600/avg("cpu_s"),nodes=avg("nodes"),skims=avg("skims"),
            final_cells=avg("final_cells"),mean_cells=avg("cap")/avg("locks"),
            checkpoints={k:mean(p["locks"] for p in progress if p["arm"]==a and p["cleared"]==k)
                         for k in (9,25,50,75,91,100) if len(pcs)==len(indices)})
    if panel in ("width","sample64"):
        challenger = arms[-1]
        pairs = ((challenger,"R"),(challenger,"A"),("R","A"))
        for a in ("R",challenger):
            assert all(r["refills_simulated"]>0 and r["pimc"]>0 and r["exact"]==r["terminal_locks"]
                       for r in table[a])
    elif panel=="span":
        pairs=(("C2","P"),("C3","P"),("C3","C2"),("C2","R"),("C3","R"),("P","R"))
        assert all(r["refills_simulated"]>0 and r["pimc"]>0 and r["exact"]==r["terminal_locks"]
                   for r in games)
        assert all(r["follow"]>0 for r in games if r["arm"] in ("C2","C3"))
    elif panel in ("six","handover","staged","guard"):
        pairs = (("R6","R"),)
        if panel!="six":
            extra = "U" if panel=="handover" else "P"
            pairs = ((extra,"R6"),(extra,"R")) + pairs
        if panel=="guard":
            pairs = (("G","R6"),("G","P"),("G","R")) + pairs
        assert all(r["refills_simulated"]>0 and r["pimc"]>0 and r["exact"]==r["terminal_locks"]
                   for r in games)
        assert all(r["six_hits"]>0 for r in table["R6"])
    elif panel=="rolling":
        pairs = (("L4","R"),("L6","R"),("L4","L6"))
        assert all(r["refills_simulated"]>0 and r["exact"]==r["terminal_locks"] for r in table["R"])
        for a in ("L4","L6"):
            assert all(r["refills_simulated"]==0 and r["exact"]==r["locks"] and r["cropped"]>0 for r in table[a])
    elif panel in ("hunt","hunt16"):
        pairs = (("D","A"),)
        assert all(r["refills_simulated"]==0 and r["exact"]==r["locks"] for r in table["D"])
    elif panel=="refill":
        pairs = (("R","F"),("R","D"),("R","A"),("F","D"),("D","A"))
        assert all(r["refills_simulated"]>0 and r["pimc"]>0 for r in table["R"])
        assert all(r["refills_simulated"]==0 for a in ("D","F") for r in table[a])
    else:
        pairs = (("D","A"),("N","A"),("D","N"))
    for a,b in pairs:
        delta = [x["cost"]-y["cost"] for x,y in zip(table[a],table[b])]
        report[a+"-"+b] = dict(delta=delta,difference=mean(delta),ci=interval(delta),
            wins=sum(d<0 for d in delta),ties=delta.count(0),losses=sum(d>0 for d in delta))
        if panel!="full":
            cpu = [x["cpu_s"]-y["cpu_s"] for x,y in zip(table[a],table[b])]
            report[a+"-"+b].update(cpu_difference=mean(cpu),cpu_ci=interval(cpu),
                                    faster=sum(d<0 for d in cpu))
    (folder/"results.json").write_text(json.dumps(report,indent=2)+"\n")
    for a,row in report.items():
        print(a,row)


if __name__=="__main__":
    main()
