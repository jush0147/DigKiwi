"""Session accounting and per-opening scores. Invoked via study.py."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from zipfile import ZipFile

import numpy as np

from draw import SIZES, N, name
from tail_value.analyze import Prefix, upper
from pack import split
from tail_value import exposure
import report
from clock_model import Clock
from reserve import consider
from tail_stats import paired_hit


def contrast(a,b):
    # All 144 opening pairs. No decile trimming or padding.
    delta=a-b
    ix=np.random.default_rng(6401).integers(len(delta),size=(10000,len(delta)))
    return dict(difference=float(delta.mean()),
                ci95=np.quantile(delta[ix].mean(1),[.025,.975]).tolist(),
                ge90=paired_hit(a>=90,b>=90))


def optional(games, task, enabled, binary):
    clock = Clock()
    ms = 1000 * clock.seconds
    horizon = 175 if task=="finish175" else 161
    result=[]
    for pos, (moves,r) in enumerate(games):
        if ms < clock.setup + 100*clock.slot(1):
            break
        before = ms
        ms -= clock.setup
        hit = False
        check_at = -1
        played = 0
        for j,(o,m) in enumerate(moves[:horizon]):
            if task=="finish161" and (m[1] or m[2]):
                why = "bound" if m[2] else "gate"
                ms = max(0, ms-15)
                break
            if enabled and pos==0 and check_at<0:
                swap = consider(o,ms,clock.setup,horizon,binary)
                if swap is not None:
                    check_at = j
                    ms = max(0,ms-15)
                    if swap:
                        why = "exchange"
                        break
            ms -= clock.price(m,True)
            if ms<0:
                ms,why = 0,"time"
                break
            if clock.unsafe(m):
                why="abort"
                break
            played+=1
        else:
            why = r["status175"] if horizon==175 else r["status"]
            hit = why=="finish" or (task=="progress90" and why=="limit" and r["digs"]>=90)
        result.append(dict(i=r["i"],before=before,check=check_at,played=played,
                           reason=why,hit=int(hit),after=ms))
        if hit or why in ("abort","time","finish","no_move"):
            break
    return result


def session_stats(outcomes):
    flags=[any(t["hit"] for t in r) for r in outcomes]
    return dict(n=len(outcomes),starts=sum(map(len,outcomes)),hits=sum(flags),
                upper95=upper(len(flags),sum(flags)),
                reasons=Counter(t["reason"] for r in outcomes for t in r)),flags


def exchange_summary(games, arm, task, binary, truth, details):
    groups=[games[i:i+2] for i in range(0,len(games),2)]
    paths=[[optional(g,task,a,binary) for g in groups] for a in (False,True)]
    for rule,runs in zip(("keep","exchange"),paths,strict=True):
        for i,trial in enumerate(runs):
            for turn in trial:
                details.append(dict(arm=arm,task=task,rule=rule,session=i,**turn))
            if task=="finish161" and rule=="keep":
                assert [(t["i"],t["reason"],t["played"]) for t in trial] == [
                    (t["index"],t["reason"],t["played"]) for t in truth[i]]
    base,x=session_stats(paths[0])
    changed,y=session_stats(paths[1])
    abandoned=[(a,b) for a,b in zip(*paths) if b[0]["reason"]=="exchange"]
    return dict(keep=base,optional=changed,exchanges=len(abandoned),
                abandoned_hits=sum(a[0]["hit"] for a,_ in abandoned),
                second_hits=sum(len(b)>1 and b[1]["hit"] for _,b in abandoned),
                paired=paired_hit(y,x))


def run(folder,bins):
    digest=json.loads((folder/"physics.json").read_bytes())["games_sha256"]
    assert sha256((folder/"games.zip").read_bytes()).hexdigest()==digest
    seeds=json.loads((folder/"draw.json").read_bytes())["seeds"]
    assert len(seeds)==N
    costs=report.rates()
    arms={a:[] for a in SIZES}
    full={a:[] for a in SIZES}
    rows=[]
    with ZipFile(folder/"games.zip") as z:
        for i,seed in enumerate(seeds):
            for arm in SIZES:
                v=Prefix(z,i,arm,seed)
                g=report.load(v,i,arm,seed,costs)
                end=v.end
                r=g["row"]
                r.update(status175=end["status"],locks175=end["pieces"],digs175=end["cleared"],
                         finish175=int(end["status"]=="finish"))
                arms[arm].append(g)
                rows.append(r)
                turns,_,_=split(z.read(name(i,arm)),seed,arm)
                moves=[]
                notes=json.loads(gzip.decompress(z.read("path-"+name(i,arm))))
                for j,(t,p) in enumerate(zip(turns,notes,strict=True)):
                    o=t["observation"]
                    keys=t["decision"]["inputs"]
                    err=isinstance(p,dict)
                    if err:
                        p=[0,False,0,False,None,0]
                    m=(t["wall_us"],j==r["gate"] and j<161,j==r["bound"] and j<161,
                       100-o["remaining"],len(keys),len(p[4] or keys),p[0],p[2],p[5],err)
                    moves.append((o,m))
                full[arm].append((moves,r))
    report.save_csv(folder/"paired.csv",rows)
    exposure.run(folder)
    stats, windows, details, optional_rows={},{},[],[]
    sessions={}
    for arm,games in arms.items():
        a=report.analyze_arm(games,arms["pivot"])
        a.update(upper95=upper(N,a["hits"]),finishes175=sum(g["row"]["finish175"] for g in games),
                 quantiles=np.quantile([g["row"]["digs"] for g in games],[.1,.5,.9,.99]).tolist())
        stats[arm]=a
        windows[arm]={}
        for scenario in ("main","2pps","five_minutes","slow_cpu"):
            groups,s=report.windows(games,"gate",report.CLOCKS[scenario])
            sessions[arm,scenario]=[any(t["reason"]=="finish" for t in r) for r in groups]
            s["upper95"]=upper(s["sessions"],s["hits"])
            windows[arm][scenario]=s
            if scenario=="main":
                truth=groups
            for j,group in enumerate(groups):
                details.extend(dict(arm=arm,scenario=scenario,session=j,**t) for t in group)
        windows[arm]["voluntary"]={task:exchange_summary(full[arm],arm,task,bins/"reach_features",
                                                        truth,optional_rows)
                                   for task in ("finish161","progress90","finish175")}
    report.save_csv(folder/"sessions.csv",details)
    report.save_csv(folder/"voluntary.csv",optional_rows)
    def both(k):
        return [np.array([g["row"][k] for g in arms[arm]]) for arm in ("reach","pivot")]
    a,b=both("digs")
    out=dict(n=N,arms=stats,sessions=windows,paired_sessions={
        s:paired_hit(sessions["reach",s],sessions["pivot",s]) for s in windows["pivot"] if s!="voluntary"},
        D=contrast(a,b),finish175=paired_hit(*both("finish175")),finish161=paired_hit(*both("hit")))
    (folder/"summary.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
