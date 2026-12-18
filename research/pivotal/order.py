"""Exploratory expectation over permutations of the same starts. No new trials."""
from math import comb
import csv
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
from sessions import play, read, Clock, TASKS
from draw import SIZES
from tail_stats import interval


def chances(first,second,clock=Clock(),opportunity=False):
    assert len(first)==len(second)
    left=np.array([x["after"] for x in first])
    ok=np.array([x["reason"] not in {"finish","time","abort","no_move"} and not x["hit"]
                 for x in first])
    ok &= left>=clock.setup+100*clock.slot(1)
    # Second game is always a fresh attempt with no voluntary exchange.
    eligible=np.array([x["reason"] in {"finish","limit"} if opportunity else bool(x["hit"])
                       for x in second])
    time=np.array([x["before"]-x["after"] for x in second])
    earned=ok[:,None] & eligible[None,:] & (left[:,None]>=time[None,:])
    if not opportunity:
        earned |= np.array([bool(x["hit"]) for x in first])[:,None]
    np.fill_diagonal(earned,False)
    return earned


def rate(m):
    n=len(m)
    return float(m.sum()/(n*(n-1)))


def paired_difference(a,b):
    # Bootstrap entire origin IDs, never individual first/second combinations.
    # Repeated occurrences of one original ID may not face one another.
    m=a.astype(float)-b.astype(float)
    n=len(a)
    w=np.random.default_rng(731).multinomial(n,np.full(n,1/n),size=10000).astype(float)
    totals=((w@m)*w).sum(axis=1)
    return interval(rate(m),totals/(n*n-(w*w).sum(axis=1)))


def run(folder):
    with (folder/"paired.csv").open() as f:
        rows=list(csv.DictReader(f))
    traces={}
    with ZipFile(folder/"games.zip") as z:
        for arm in SIZES:
            games=[read(z,r) for r in rows if r["arm"]==arm]
            traces[arm]={(t,e):[play([g],t,e,first_only=True)[0] for g in games]
                         for t in TASKS for e in (False,True)}
    out={}
    for arms,n in [(("kite","wide","pivot"),180),(tuple(SIZES),90)]:
        table={}
        for t in (*TASKS,"full_second"):
            result=table[t]={}
            for a in arms:
                for b in arms:
                    opportunity=t=="full_second"
                    first="finish161" if opportunity else t
                    second="progress90" if opportunity else t
                    base,ex=[chances(traces[a][first,e][:n],traces[b][second,False][:n],
                                     opportunity=opportunity) for e in (False,True)]
                    summary=dict(base=rate(base),exchange=rate(ex),
                        adjacent_base=int(np.diag(base,k=1)[::2].sum()),
                        adjacent_exchange=int(np.diag(ex,k=1)[::2].sum()))
                    if a==b and t!="finish161":
                        summary["delta"]=paired_difference(ex,base)
                    result[a+"-"+b]=summary
        out[str(n)]=table
    # Verify that averaging over all pairings recovers each assigned outcome
    # when restricted back to the original consecutive pairs.
    observed=json.loads((folder/"exchange_sessions.json").read_bytes())
    raw={(r["arm"],int(r["i"])):r for r in rows}
    costs={}
    for arm,n in SIZES.items():
        for t in TASKS:
            cell=out[str(n)][t][arm+"-"+arm]
            assert cell["adjacent_base"]==observed[arm][t]["hits"]["reference"]
            assert cell["adjacent_exchange"]==observed[arm][t]["hits"]["candidate"]
        lost=[raw[arm,x["index"]] for x in traces[arm]["finish161",True][::2]
              if x["reason"]=="exchange"]
        costs[arm]=dict(exchanged=len(lost),lost_progress90=sum(int(r["digs"])>=90 for r in lost),
                        lost_finish175=sum(int(r["finish175"]) for r in lost))
    out["abandoned_by_161_rule"]=costs
    out["old_independent_sets"]=dict(expected=13*19/480,zero_probability=comb(467,19)/comb(480,19))
    (folder/"permutations.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    assert __debug__
    run(Path(sys.argv[1]))
