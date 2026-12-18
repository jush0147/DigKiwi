"""Rebuild every changed candidate's forecast without using the actual reveals."""
import argparse
from collections import Counter
import csv
import gzip
import json
from pathlib import Path

from probe import calls

MASK=(1<<64)-1


def public_next(old, observed):
    # Use the executed landing to test compact geometry. Explicitly discard
    # the newly revealed piece and all freshly spawned holes before scoring.
    assert old["hold"] is not None
    n=old["locked"]%7
    seen=([old["current"]]+old["next"])[-n:] if n else []
    possible=[p for p in "IOTSZJL" if p not in seen]
    dug=old["remaining"]-observed["remaining"]
    start=old["garbage_rows"]-dug
    g=observed["garbage_rows"]
    previous=old["rows"][:start]
    assert previous==observed["rows"][g-start:g]
    assert observed["next"][:4]==old["next"][1:]
    count=len(possible)
    times=count*((6+count-1)//count) if g>start else count
    for j in range(times):
        rows=previous.copy()
        rng=(0xac719a53ebd249ef*(j+1))&MASK
        while len(rows)<g:
            rng ^= (rng<<13)&MASK
            rng ^= rng>>7
            rng ^= (rng<<17)&MASK
            row=1023^(1<<(((rng>>32)%18+1)//2))
            if row != rows[0]:
                rows.insert(0,row)
        yield dict(observed,rows=rows+observed["rows"][g:],
                   next=old["next"][1:]+[possible[j%count]])


def run(folder,binary):
    with (folder/"decisions.csv").open() as f:
        changed=[r for r in csv.DictReader(f) if int(r["changed"])]
    jobs=map(json.loads,gzip.open(folder/"jobs.jsonl.gz"))
    pairs=map(json.loads,gzip.open(folder/"consequences.jsonl.gz"))
    counts=Counter()
    for r,job,pair in zip(changed,jobs,pairs,strict=True):
        counts["changed"]+=1
        if r["stage"]=="8":
            counts["relaxed_veto"]+=1
            continue
        assert r["stage"]=="7"
        vals=[]
        old=job["observed"]
        for suffix in pair:
            after=suffix["path"][0]["observation"]
            synth=list(public_next(old,after))
            predictions=calls(binary,synth,"score")
            counts["observations"]+=len(predictions)
            dug=old["remaining"]-after["remaining"]
            counts["refills"]+=int(after["garbage_rows"]>old["garbage_rows"]-dug)
            vals.append([sum(v[i] for v in predictions)//len(predictions)+1000*dug for i in [1,2]])
        actual=[b-a for a,b in zip(*vals)]
        assert actual==[int(r["w1"]),int(r["w2"])],(r,actual)
        counts["matched"]+=1
    (folder/"audit.json").write_text(json.dumps(counts,indent=2)+"\n")
    print(counts)


if __name__=="__main__":
    assert __debug__
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("binary",type=Path)
    run(**vars(p.parse_args()))
