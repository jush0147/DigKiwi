"""Summaries on locked pairs only. No reweighting or selection on results."""
from collections import Counter
from statistics import mean, stdev
from math import sqrt
import gzip
import json
from run import out
from experiment import here, plan, ranking


def describe(records):
    return dict(cpu_s=sum(r["cpu_s"] for r in records),nodes=sum(r["nodes"] for r in records),
                mean=mean(r["score"] for r in records),
                scores=dict(sorted(Counter(r["score"] for r in records).items())),
                finished=sum(r["status"]=="finish" for r in records),
                le13=sum(r["score"]<=13 for r in records))


def paired(a,b,critical):
    d=[y["score"]-x["score"] for x,y in zip(a,b,strict=True)]
    margin=critical*stdev(d)/sqrt(len(d))
    return dict(original=describe(a),alternative=describe(b),delta=mean(d),
        interval=[mean(d)-margin,mean(d)+margin],
        wins=sum(x<0 for x in d),ties=d.count(0),losses=sum(x>0 for x in d),
        drop_best=mean(sorted(d)[1:]),differences=d)


def matched():
    groups=json.loads((out/"samples.json").read_text())
    rows=json.loads((out/"games.json").read_text())
    roots=json.loads(gzip.decompress((here.parent/"loss/roots.json.gz").read_bytes()))
    records={(r["i"],r["j"],r["arm"]):r for r in rows}
    assert len(records)==len(rows)==84
    result={}
    for label,bags in groups.items():
        i=int(label)
        old={plan(i,j)[3] for j in range(-1,12)}
        streams=set()
        a,b=[],[]
        by_piece={}
        for piece,ids in bags.items():
            assert len(ids)==3
            for j in ids:
                q=plan(i,j)[3]
                assert q[7]==piece and q not in old
                streams.add(q)
                for arm,key,items in [("original","original",a),("alternative","witness",b)]:
                    with gzip.open(here/"raw"/f"{i}-{j}-{arm}.gz") as f:
                        h,*turns,end=map(json.loads,f)
                    n=ranking[i]["audited_turn"]
                    match=roots[label][n-1][ranking[i][key]["id"]]
                    assert turns[n]["rows"]==match["rows"]
                    assert turns[n-1]["path"].startswith("[Hold")==match["swap"]
                    r=records[i,j,arm]
                    assert h["stream"]==q and r["pieces"]==end["pieces"]
                    items.append(r)
            by_piece[piece]=[y["score"]-x["score"] for x,y in zip(a[-3:],b[-3:])]
        assert len(streams)==21
        result[label]=dict(paired(a,b,2.423116539873409),by_piece=by_piece)
    return result


if __name__=="__main__":
    results=matched()
    rows=json.loads((out/"direct.json").read_text())
    assert len({r["seed"] for r in rows})==len(rows)==16
    results["new"]=dict(paired([r["original"] for r in rows],[r["direct"] for r in rows],
                                2.131449545559323),
                        games_changed=sum(r["first_change"] is not None for r in rows),
                        switches=sum(len(r["direct"]["log"]) for r in rows))
    (out/"summary.json").write_text(json.dumps(results,indent=2)+"\n")
    for key,s in results.items():
        print(key,s)
