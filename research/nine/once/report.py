"""Whole-game paired effects. All effects use candidate minus reference."""
from collections import Counter
from math import sqrt
from statistics import mean,median,stdev
import json
from pathlib import Path

here = Path(__file__).resolve().parent


def distribution(rows,arm):
    data = [r[arm] for r in rows]
    cpu = sum(x["cpu_s"] for x in data)
    counts = [x["score"] for x in data]
    locks = sum(x["pieces"] for x in data)
    return dict(mean=mean(counts),median=median(counts),scores=dict(sorted(Counter(counts).items())),
                le13=sum(v<=13 for v in counts),ge17=sum(v>=17 for v in counts),
                finished=sum(x["status"]=="finish" for x in data),
                locks=locks,cpu_s=cpu,cpu_s_per_lock=cpu/locks,cpu_s_per_game=cpu/len(data),
                nodes=sum(x["nodes"] for x in data),
                changes=dict(sorted(Counter(len(x["changes"]) for x in data).items())))


def diff(rows,arm,ref,primary=False):
    if not rows:
        return None
    d = [r[arm]["score"]-r[ref]["score"] for r in rows]
    result = dict(n=len(d),total=sum(d),mean=mean(d),wins=sum(v<0 for v in d),ties=d.count(0),
                  losses=sum(v>0 for v in d),indices=[r["i"] for r in rows],deltas=d)
    if primary:
        assert len(d)==24
        margin = 2.0686576104190406*stdev(d)/sqrt(len(d))
        result.update(ci95=[mean(d)-margin,mean(d)+margin],
                      leave_one_out_range=[(sum(d)-max(d))/23,(sum(d)-min(d))/23])
    return result


def analyze(rows):
    assert [r["i"] for r in rows]==list(range(24))
    assert len({r["seed"] for r in rows})==24
    old = json.loads((here.parent/"conditional/repeat/direct.json").read_text())
    assert not {r["seed"] for r in rows}.intersection(r["seed"] for r in old)
    out = {a:distribution(rows,a) for a in ("original","once","repeat")}
    for arm,ref in [("repeat","once"),("once","original"),("repeat","original")]:
        out[arm+"_minus_"+ref]=diff(rows,arm,ref,True)
    for j,(arm,ref) in enumerate([("once","original"),("repeat","once")]):
        triggered=[r for r in rows if len(r["repeat"]["changes"])>j]
        out[f"trigger_{j+1}"]=dict(all=diff(triggered,arm,ref))
        for rank in (2,3):
            subset=[r for r in triggered if r["repeat"]["changes"][j]["rank"]==rank]
            out[f"trigger_{j+1}"][str(rank)]=diff(subset,arm,ref)
    return out


if __name__=="__main__":
    summary=analyze(json.loads((here/"results.json").read_text()))
    (here/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    for k,v in summary.items():
        print(k,v)
