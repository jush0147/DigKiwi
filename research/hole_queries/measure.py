"""Compute every live context. Empty contexts contribute zero for every budget."""
import json
import sys
from collections import Counter, defaultdict
from views import source, groups
from cuts import analyze, lower
from threshold import stats

def compute(table):
    for key,g,d in groups(table):
        lv,arr=analyze(d,g)
        if table=='routes':
            arr.append(stats(d,lv))
        yield [*key,g,*arr]

def hist(values):
    return sorted(Counter(values).items())

def report(rows,table):
    print(table,'contexts',len(rows),'worlds',sum(x[5] for x in rows))
    for g in [3,4,0] if table=='routes' else [3]:
        part=[x for x in rows if x[4]==g or g==0]
        print('g',g,'n',len(part),'k_first',hist(x[6][0] for x in part),
              'k_last',hist(x[6][-1] for x in part))
        print('r',hist(x[7] for x in part),'excess',hist(x[7]-lower(x[6]) for x in part),
              'false feasible',sum(lower(x[6])<=2<x[7] for x in part))
        for i,title in [(8,'stream'),(9,'forget'),(10,'upfront')]:
            print(title,sum(x[i] for x in part),sum(x[i]<x[5] for x in part),'loss')
        print('memory gain',sum(x[8]>x[9] for x in part),'decisive',sum(x[5]==x[8]>x[9] for x in part))
        if table=='routes':
            for j,title in enumerate(('first','route','per_lock')):
                print('threshold',title,hist(x[12][j] for x in part))
            print('one threshold',sum(x[12][-1] for x in part),'loss',sum(x[12][-1]<x[5] for x in part))
    if table!='routes':
        for row in rows:
            if row[7]>=6 or row[6][-1]>=11:
                print('high',row[:11])
        return
    print('prefix false positives')
    for row in rows:
        if row[7]>lower(row[6]):
            print(row[:11],row[-1])
    print('fixed cases')
    for row in rows:
        if row[:3] in ([7,159,8],[61,67,16]):
            print(row[:11],row[-1])
    # Aggregate for observable U after z. Cannot reselect z for each U.
    scores=defaultdict(lambda:defaultdict(Counter))
    for a,k,z,u,g,v,ks,r,b,f,h,m,(d1,d2,d3,one) in rows:
        assert one<=b and (d3<=1)==(one==v)
        scores[a,k][z].update(full=v,stream=b,forget=f,upfront=h,axis=one,
                              frontzero=max(int(x,16).bit_count() for x in m))
    profiles=list(source('profiles'))
    assert len(profiles)==282
    for mode in ('full','frontzero','stream','forget','upfront','axis'):
        values=[]
        for p in profiles:
            sc=scores[p['a'],p['k']]
            opt=max((x[mode] for x in sc.values()),default=0)
            hist_z=sc[p['histid']][mode]
            if mode=='full':
                assert opt==p['V'] and hist_z==p['hist']
            values.append((opt,hist_z))
        print(mode,'opt',sum(a for a,b in values),'loss',sum(a<p['V'] for (a,b),p in zip(values,profiles)),
              'historical',sum(b for a,b in values),'loss',sum(b<p['hist'] for (a,b),p in zip(values,profiles)))
        if mode in ('stream','forget','axis'):
            print('affected',[(p['a'],p['k'],p['V'],a) for (a,b),p in zip(values,profiles) if a<p['V']])

if __name__=='__main__':
    table=sys.argv[1]
    assert table in ('routes','cases')
    rows=list(compute(table))
    with open('target/'+table,'w') as f:
        for r in rows:
            print(json.dumps(r,separators=(',',':')),file=f)
    report(rows,table)
