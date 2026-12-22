"""Paired by game, descriptive intervals on the old sample only."""
import csv,sys,math,statistics
from collections import Counter
from pathlib import Path

def load(p):
    return list(csv.DictReader(open(p)))
def interval(v):
    m=statistics.mean(v)
    e=1.96*statistics.stdev(v)/math.sqrt(len(v))
    return [round(x,4) for x in (m,m-e,m+e)]
def avg(g,k):
    return round(statistics.mean(int(x[k]) for x in g)/1e6,4)
def identity(x):
    return x['seed'], x['target'], x['mode'],x['budget']
old={(r['seed'],r['target']):r for r in load('../inc_fast_srs/blind_128.csv')}
seeds=Path('../inc_fast_srs/blind_seeds_128.txt').read_text().splitlines()[1:]
ref={}
for idx,path in enumerate(sys.argv[1:]):
    print('panel',idx+1)
    records=load(path)
    x={identity(r):r for r in records}
    assert len(records)==len(x)==2048
    for k,r in x.items():
        seed,t,m,b=k
        s=old[seed,t]
        assert r['prod']==s['prod_lock']
        if m in ['Cold','Physics']:assert s['st8k_lock']==r['stop']
        if m=='Stock':assert s['inc'+str(int(b)//1024)+'k_lock']==r['stop']
        if idx:
            reference=ref[seed,t,'Aligned' if m in ('Bypass','Cached') else m,b]
            for field in ['stop','nodes','calls']:assert r[field]==reference[field]
        else:ref[k]=r
    for t in ['159','161']:
        for b in ['4096','8192','16384']:
            for m in ['Cold','Physics','Stock','Aligned','Cached','Bypass']:
                if (seeds[0],t,m,b) not in x:continue
                group=[x[s,t,m,b] for s in seeds]
                assert sorted(Counter(z['order'] for z in group).values())==[16]*8
                base=[x[s,t,'Stock',b] for s in seeds]
                prev=[x[s,t,'Aligned',b] for s in seeds]
                cost=lambda r:int(r['cpu_ns'])/1e6
                net=lambda r:(int(r['saved_ns'])-int(r['cpu_ns']))/1e6
                def delta(f,l,r):
                    return [f(u)-f(v) for u,v in zip(l,r)]
                d=delta(lambda r:int(r['stop']),group,base)
                print(t,b,m,'stops',sum(int(z['stop']) for z in group),'earlier/same/later vs stock',
                      (sum(z<0 for z in d),d.count(0),sum(z>0 for z in d)),
                      'cpu/saved',avg(group,'cpu_ns'),avg(group,'saved_ns'),
                      'net',interval([net(z) for z in group]),
                      'cpu-stock',interval(delta(cost,group,base)),'net-stock',interval(delta(net,group,base)),
                      'cpu-aligned',interval(delta(cost,group,prev)),
                      'max pair',round(max(int(r['peak_pair_ns']) for r in group)/1e6,4))
