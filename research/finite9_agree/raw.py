"""Post hoc untrained first-disagreement ablation with exact path sharing."""
import sys
import gzip
import json
from statistics import mean
from assess import load, difference
from evaluate import cross, DATA, validate

RAW=dict(weights=[0,0,0,0,0,1],threshold=0.10)


def first(g):
    seq=g['arms']['once']['turns']
    return next((g['comparisons'][t['comparison']] for t in seq if t['comparison'] is not None),None)


def path(g):
    m=first(g)
    if m is None:
        return 'S'
    assert sum(m['s']['costs'])/8==m['s']['x'][5]
    if m['c']['x'][5]-m['s']['x'][5]>-RAW['threshold']:
        return 'S'
    return 'once' if m['choose_c'] else 'rerun'


def check(r,new):
    validate(new,RAW)
    g=r['game']
    h=new['game']
    assert g['entry']==h['entry']
    for a in ('S','C'):
        assert [t['inputs'] for t in g['arms'][a]['turns']]==[
            t['inputs'] for t in h['arms'][a]['turns']]
    m=first(g)
    m2=first(h)
    assert m2['choose_c'] and not m['choose_c']
    for k in ('s','c'):
        assert m[k]==m2[k]
    for x,y in zip(m['ids'],m2['ids']):
        for k in ('placement','before'):
            assert g['decisions'][x][k]==h['decisions'][y][k]


def run(rows,spent=0):
    start=cross.cpu()-spent
    pilot=spent==0
    for r in rows:
        if path(r['game'])!='rerun':
            continue
        dest=DATA/f"raw{r['i']}.json.gz"
        if dest.exists():
            with gzip.open(dest) as f:
                check(r,json.load(f))
            continue
        if cross.cpu()-start>200:
            raise SystemExit('additional CPU stop')
        req=dict(r['request'],agreement=RAW)
        res=dict(r,request=req,game=cross.call(req,limit=60))
        check(r,res)
        with gzip.open(dest,'wt') as f:
            json.dump(res,f)
        cost=cross.cpu()-start
        print(r['i'],cost,flush=True)
        if pilot and cost>=50:
            raise SystemExit('pilot stop')
        pilot=False


def report(rows):
    vals=[]
    for r in rows:
        src=path(r['game'])
        arms=r['game']['arms']
        if src=='rerun':
            with gzip.open(DATA/f"raw{r['i']}.json.gz") as f:
                alt=json.load(f)
            check(r,alt)
            ts=alt['game']['arms']['once']['turns']
        else:
            ts=arms[src]['turns']
        vals.append(dict(i=r['i'],src=src,raw=len(ts),S=len(arms['S']['turns']),
                         once=len(arms['once']['turns'])))
    return dict(n=len(vals),mean=mean(v['raw'] for v in vals),low=sum(v['raw']<=13 for v in vals),
                selected_C=sum(v['src']!='S' for v in vals),
                raw_minus_S=difference([v['raw']-v['S'] for v in vals]),
                once_minus_raw=difference([v['once']-v['raw'] for v in vals]),sources=vals)


if __name__=='__main__':
    rows=load()
    if sys.argv[1:]==['run']:
        run(rows)
    elif sys.argv[1:]==['resume']:
        spent=float((DATA/'raw_cpu.txt').read_text().split()[-1])
        run(rows,spent)
    else:
        print(json.dumps(report(rows),indent=2))
