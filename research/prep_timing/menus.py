"""Post hoc. Exact minimum number of allowed slots before observing x,q.
For each menu S we always permit the no-prep route as well."""
from measure import groups
from itertools import zip_longest
from collections import defaultdict,Counter
import csv,json,sys

def slots(a,z,row):
    assert a['id']==z['id']==row['id']
    xs,qs,rs,w=groups(a)
    N=len(a['holes'])+1
    actions=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:[0]*(N+1))))
    for act,b,j,forced,k,q,x,r,path in z['hits']:
        for u in (qs if q=='-' else q):
            mask=(1<<len(rs[u]))-1 if r=='-' else 1<<rs[u].index(r)
            actions[act][x,u][b][j]|=mask
    def value(tab,m):
        total=0
        for (x,u),replies in tab.items():
            best=0
            for parts in replies.values():
                cover=parts[-1]
                for j in range(N):
                    if (m>>j)&1:cover|=parts[j]
                best=max(best,cover.bit_count())
            total+=w[x]*best
        return total
    def solve(m):
        return max([(0,'')]+[(value(tab,m),act) for act,tab in actions.items()])
    assert solve(0)[0]==int(row['none'])
    assert max(solve(1<<j)[0] for j in range(N))==int(row['single'])
    opt=int(row['all'])
    assert solve((1<<N)-1)[0]==opt
    for m in sorted(range(1<<N),key=int.bit_count):
        v,act=solve(m)
        if v==opt:break
    # Conditional geometric timing gaps, AFTER fixing act,x,q,b,r.
    # Count each combination with at least one feasible P; no weights.
    positive=gaps=0
    for tab in actions.values():
        for (x,u),replies in tab.items():
            for parts in replies.values():
                for i in range(len(rs[u])):
                    choices=[j for j in range(N) if (parts[j]>>i)&1]
                    if choices:
                        positive+=1
                        gaps+=choices[-1]-choices[0]+1!=len(choices)
    return dict(id=a['id'],g=N-1,all=opt,den=row['den'],single=row['single'],
                minimum=m.bit_count(),a=act,slots=''.join(str(j) for j in range(N) if (m>>j)&1),
                positive=positive,gaps=gaps)

def compare(tag,roots,hits,table):
    with open(roots) as a,open(hits) as b,open(table) as c:
        rows=[slots(json.loads(u),json.loads(v),s) for u,v,s in zip_longest(a,b,csv.DictReader(c))]
    with open('target/'+tag+'.menus.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    possible=[s for s in rows if s['all']]
    print(tag,'positions',len(rows),'possible',len(possible))
    for g in [0,3,4,5]:
        part=[s for s in possible if not g or s['g']==g]
        print('g',g,'minimum,counts',sorted(Counter(s['minimum'] for s in part).items()),
              'gaps',sum(s['gaps'] for s in part),'of',sum(s['positive'] for s in part),
              'positions with gaps',sum(s['gaps']>0 for s in part))
    for s in possible:
        if s['minimum']>=2:print(s['id'],s['single'],s['all'],s['den'],s['a'],s['slots'])

if __name__=='__main__':
    compare('dev','target/roots','target/results','dev.csv')
    compare('trial','target/trial.in','target/trial.out','trial.csv')
