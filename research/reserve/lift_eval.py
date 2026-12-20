"""Audit the necessary inequalities against played, untruncated trajectories."""
import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import time
import numpy as np

import lift_trial
from draw import HERE,N
from score import load,game,base,supply_ref
from lift import ROW,slices,visible,excludes

MINOS=json.loads((HERE.parents[1]/'support/guideline.json').read_bytes())['minos']


def shape(piece,r):
    cells=MINOS[piece]['coords']
    for _ in range(r):
        cells=[(-x,y) for y,x in cells]
    a,b=map(min,zip(*cells))
    return [(y-a,x-b) for y,x in cells]


def lemma():
    n=0
    for p in MINOS:
        for r in range(4):
            cells=shape(p,r)
            for shift in range(10-max(x for y,x in cells)):
                rows=[sum(1<<(x+shift) for y,x in cells if y==i)
                      for i in range(max(y for y,x in cells)+1)]
                assert all('0' not in bin(m)[2:].strip('0') for m in rows)
                if p=='O':
                    assert all(m.bit_count()==2 for m in rows)
                if rows[0].bit_count()==1:
                    n+=1
                    x=rows[0].bit_length()-1
                    assert rows[1]&rows[0]
                    for k,m in enumerate(rows[1:]):
                        assert m in slices(x,k>0)
    return n


def replay(g):
    # Rebuild the order of surviving original ordinary rows. No score,
    # certificate or claim about a future action is used here.
    history=[]
    ids=list(range(4*len(g)+30))
    for t,r in enumerate(g):
        d,o=r['decision'],r['observation']
        history.append(ids[:55])
        rows=list(o['rows'])
        for y,x in shape(d['piece'],d['rotation']):
            y+=d['row']
            x+=d['column']
            assert 0<=x<10 and 0<=y<20 and not (rows[y]>>x)&1
            rows[y]|=1<<x
        n=o['garbage_rows']
        dig=rows[n-1]==ROW
        assert ROW not in rows[:n-1]
        for k,m in reversed(list(enumerate(rows[n:]))):
            if m==ROW:
                ids.pop(k)
        if t+1==len(g):
            assert dig and o['remaining']==1
        else:
            after=g[t+1]['observation']
            assert after['remaining']==o['remaining']-dig
            cap=[m for m in rows[n:] if m!=ROW]+[0]*20
            assert after['rows'][after['garbage_rows']:]==cap[:20-after['garbage_rows']]
    return history


def compare(g,i,out):
    ids=replay(g)
    digs=[t for t,r in enumerate(g) if r['decision']['row']==r['observation']['garbage_rows']-1]
    assert len(digs)==100
    first={k:min(len(g),156) for k in ('supply','area','piece','lift')}
    measured=[]
    start=time.process_time_ns()
    for r in g:
        o=r['observation']
        measured.append(visible(o['rows'],o['garbage_rows']))
    us=(time.process_time_ns()-start)/1000
    for t,(r,cert) in enumerate(zip(g,measured,strict=True)):
        o=r['observation']
        done=100-o['remaining']
        for j,(z,a,b,c) in enumerate(cert):
            d=digs[done+j]
            assert d>=t
            bottom=ids[t].index(ids[d][0])
            actual=d-t-j
            non_o=sum(q['decision']['piece']!='O' for q in g[t:d])-j
            assert 0<=z<=bottom and 0<=a<=b<=actual and 0<=c<=min(b,non_o)
            out.append(dict(i=i,t=t,j=j+1,z=z,floor=bottom,area=a,prep=b,non_o=c,
                      actual_prep=actual,actual_non_o=non_o,full=int(j+1==len(cert))))
        def fails(budget):
            q=[o['current'],*o['next']]
            u=supply_ref(budget,o['hold'],q,r['mask'])
            return excludes(cert[-1],budget,o['remaining'],u)
        assert not fails(len(g)-t)
        if t<156:
            budget=156-t
            u=supply_ref(budget,o['hold'],[o['current'],*o['next']],r['mask'])
            rem=o['remaining']
            a,b=cert[-1][1:3]
            for k,v in dict(supply=u<rem,area=u<rem or rem+a>budget,
                            piece=u<rem or rem+b>budget,lift=fails(budget)).items():
                if v:
                    first[k]=min(first[k],t)
    return first,us


def proof(folder,records,binary):
    out=folder/'proof.csv'
    if binary:
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'jobs'
            src.write_text(''.join(json.dumps(game(g,e))+'\n' for g,e,_ in records))
            raw=subprocess.check_output([binary,src,'156,finish','combo','2','8192','14'])
        if not out.exists():
            out.write_bytes(raw)
        def stable(raw):
            return [{k:v for k,v in d.items() if k not in ('us','peak_us')}
                    for d in csv.DictReader(StringIO(raw.decode()))]
        assert stable(raw)==stable(out.read_bytes())
    with out.open() as f:
        return list(csv.DictReader(f))


def summary(out):
    def column(items,k):
        return np.array([r[k] for r in items])
    def group(items):
        d=dict(n=len(items))
        for k,v in [('z','floor'),('area','actual_prep'),('prep','actual_prep'),('non_o','actual_non_o')]:
            a,b=column(items,k),column(items,v)
            d[k]=dict(mean=float(a.mean()),actual=float(b.mean()),equal=int((a==b).sum()),
                      positive=int((a>0).sum()),gap=int((b-a).max()),hist=dict(sorted(Counter(a.tolist()).items())))
        d['row_beats_area']=int((column(items,'prep')>column(items,'area')).sum())
        return d
    return dict(prefix=group(out),visible=group([r for r in out if r['full']]))


def times(rows,key):
    slots=starts=hit=0
    for i in range(0,len(rows),4):
        ticks=666
        for r in rows[i:i+4]:
            if ticks<137:
                break
            starts+=1
            ticks-=37
            slots+=int(ticks>=156)
            t=r[key]
            if t>ticks or r['guard']<t:
                break
            if r['pieces']<=156:
                assert t==r['pieces']
                hit+=1
                break
            ticks-=t
    return dict(starts=starts,slots=slots,hit=hit,mean=float(np.mean([r[key] for r in rows])))


def run(folder,binary):
    records=list(load(folder))
    assert all(e['status']=='finish' for _,e,_ in records)
    ref=proof(folder,records,binary)
    assert len(records)==N==48 and len(ref)==2*N
    out=[]
    rows=[]
    costs=[]
    for i,(g,e,notes) in enumerate(records):
        f,us=compare(g,i,out)
        a,b=ref[2*i:2*i+2]
        assert int(a['id'])==int(b['id'])==i and int(a['target'])==156
        assert f['supply']==min(156,int(a['base']))
        assert int(b['target'])==int(b['new'])==len(g)
        c=min(156,int(a['new']))
        guard=next((t for t,n in enumerate(notes) if isinstance(n,dict) or 3+60.1*n[2]>=350),len(g))
        rows.append(dict(i=i,seed=e['seed'],pieces=len(g),guard=guard,
                    d156=100 if len(g)<=156 else 100-g[156]['observation']['remaining'],
                    **f,combo=c,both=min(c,f['lift'])))
        costs.append(dict(i=i,spawns=len(g),cpu_us=us))
    if not (folder/'timing.csv').exists():
        base.report.save_csv(folder/'timing.csv',costs)
    base.report.save_csv(folder/'paired.csv',rows)
    base.report.save_csv(folder/'checks.csv',out)
    stats=summary(out)
    pieces=np.array([r['pieces'] for r in rows])
    stats.update(template_checks=lemma(),n=N,best=int(pieces.min()),mean=float(pieces.mean()),
                 hits={k:int((pieces<=k).sum()) for k in [156,159,165,170,175]},
                 upper156=base.upper(N,int((pieces<=156).sum())),
                 guards=sum(r['guard']<r['pieces'] for r in rows),violations=0)
    stats['sessions']={k:times(rows,k) for k in ('supply','area','piece','lift','combo','both')}
    for a,b in [('area','supply'),('piece','area'),('lift','piece'),('lift','supply'),('both','combo')]:
        x=np.array([r[b]-r[a] for r in rows])
        assert min(x)>=0
        stats[a+'-vs-'+b]=dict(earlier=int((x>0).sum()),saved=float(x.mean()),maximum=int(x.max()))
    (folder/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--binary',type=Path)
    a=p.parse_args()
    run(a.folder,a.binary)
