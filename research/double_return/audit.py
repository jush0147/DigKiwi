"""Cross-check closures and the safe blocker cut, then bound each policy per root."""
from score import get, policies, extra
import json, csv, sys
from collections import Counter
from itertools import zip_longest

def read(name):
    return map(json.loads,open('target/'+name))
def keys(z):
    return {(tuple(b),tuple(c),tuple(t)) for b,k in z['table'] for c,rows in k for t in rows}
def dump(f,rows):
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
def audit():
    stats={k:Counter() for k in ['full','forced','raw','prefix','drop','free']}
    bounds=[]
    for i,(a,z,f,r,t,l,u,row) in enumerate(zip_longest(read('roots'),*map(read,stats),csv.DictReader(open('points.csv')))):
        for name,v in zip(stats,[z,f,r,t,l,u]):
            assert a['id']==row['id']==v['id']
            stats[name].update(v['stats'])
        assert t['table']==r['table']==z['table']==f['table']
        assert keys(l)<=keys(z)<=keys(u)
        lower,upper=get(a,l),get(a,u)
        assert all(lower[k]<=int(row[k])<=upper[k] for k in policies+extra)
        bounds.append(dict(idx=i,**{'lo_'+k:lower[k] for k in policies+extra},**{'hi_'+k:upper[k] for k in policies+extra}))
    with open('target/bounds.csv','w') as f:dump(f,bounds)
    for n,k in stats.items():print(n,dict(sorted(k.items())))
if __name__=='__main__':audit()
