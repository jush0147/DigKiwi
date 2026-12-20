"""Aggregate only. Input files stay local, including all stripped field traces."""
import argparse
import csv
from collections import Counter, defaultdict
import math
from pathlib import Path
from statistics import mean, median


def load(path):
    with path.open(encoding="utf-8-sig") as src:
        return [{k: v if k in {"mode", "group", "wild_check"} else float(v)
                 for k, v in row.items()} for row in csv.DictReader(src)]


def q(a, fraction):
    return sorted(a)[math.ceil(len(a)*fraction)-1]


def summarize(panel, target, mode, group, a):
    diff = [r["base"]-r["new"] for r in a]
    ms = [r["saved_ms"] for r in a]
    assert min(diff) >= 0 and min(ms) >= 0
    calls = sum(r["calls"] for r in a)
    us = [r["us"] for r in a]
    base = sum(r["base_ms"] + r["startup_ms"] for r in a)
    net = sum(ms) - sum(us)/1000
    row = dict(panel=panel, group=group, target=int(target), mode=mode, n=len(a),
               earlier=sum(x > 0 for x in diff), base_locks=mean(r["base"] for r in a),
               new_locks=mean(r["new"] for r in a), mean_gain=mean(diff), median_gain=median(diff),
               p10=q(diff,.1), p90=q(diff,.9), max_gain=max(diff),
               us_per_game=mean(us), p95_us=q(us,.95), p99_peak_us=q([r["peak_us"] for r in a],.99),
               calls_per_game=calls/len(a), limit_count=int(sum(r["limits"] for r in a)),
               spare_0=sum(r["slack"] == 0 for r in a), spare_1=sum(r["slack"] == 1 for r in a),
               spare_2=sum(r["slack"] == 2 for r in a),
               outside_finite=sum(r["remaining"] > r["visible"] for r in a),
               transitions=int(sum(r["turns"]-1 for r in a)))
    row.update(dict(gross_ms=mean(ms), net_ms=net/len(a), net_total_s=net/1000,
                    base_s=base/len(a)/1000, net_pct=100*net/base) if base else
               dict.fromkeys(["gross_ms","net_ms","net_total_s","base_s","net_pct"],""))
    return row


def save(path, rows):
    with path.open("w", newline="") as f:
        csvout = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        csvout.writeheader()
        for r in rows:
            csvout.writerow({k:round(v,5) if isinstance(v,float) else v for k,v in r.items()})


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    group=ap.add_mutually_exclusive_group()
    group.add_argument("--local",action="store_true")
    group.add_argument("--archive",action="store_true")
    args=ap.parse_args()
    root=args.data
    groups=defaultdict(list)
    prefix="archive" if args.archive else "local" if args.local else "public"
    for spec in (["fast","combo","deep"] if prefix=="public" else ["fast","combo"]):
        rows=load(args.data/f"{prefix}-{spec}.csv")
        assert rows
        for r in rows:
            if r["group"].startswith("fixture-"):
                continue
            for group in ("all",r["group"]):
                groups[spec,r["target"],r["mode"],group].append(r)
    out, contrasts=[],[]
    for key,rows in sorted(groups.items()):
        spec,t,m,g=key
        assert len(rows)==len({r["id"] for r in rows})
        out.append(summarize(*key,rows))
        if g!="all" or spec=="deep" or m not in ("Bag","Combo"):
            continue
        other="Wild" if m=="Bag" else "ComboWild"
        pairs=groups[spec,t,other,g]
        assert [r["id"] for r in rows]==[r["id"] for r in pairs]
        diff=[int(p["new"]-r["new"]) for r,p in zip(rows,pairs)]
        tags=Counter(r["wild_check"] for r,d in zip(rows,diff) if d>0)
        contrasts.append(dict(target=int(t), mode=m, n=len(rows), gain=mean(diff),
                              wins=sum(d>0 for d in diff), losses=sum(d<0 for d in diff),
                              open_20k=tags["Open"], excluded_20k=tags["StrongStop"],
                              limit_20k=tags["Limit"], unchecked=tags[""]))
    save(root/f"{prefix}_summary.csv",out)
    save(root/f"{prefix}_identity.csv",contrasts)
    if prefix=="public":
        rows=load(args.data/"public-positive.csv")
        assert all(r["base"]==r["new"]==r["target"]==r["turns"] for r in rows)
        assert len(rows)==8*132
        counts=Counter(r["group"] for r in rows if r["mode"]=="Combo")
        print(counts, "protected",len(rows)//8,"traces",
              int(sum(r["turns"] for r in rows if r["mode"]=="Combo")),"observations")


if __name__=="__main__":
    main()
