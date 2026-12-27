"""Direct all-arm verification of the six necessary choices and external Y score comparison."""
import json,lzma
from data import clock,expand
from digits import dense
from front import frontier

def reference():
    previous=iter(map(json.loads,lzma.open('../early_menu/corrected/rows.xz')))
    j=-1
    count=0
    arms=0
    for key,far,both,details in map(json.loads,open('target/signals')):
        i,x,y=key
        while j<i:
            j+=1
            ref=next(previous)
        assert ''.join(q for q,n,t in details)==ref['q']
        for q,n,t in details:
            goals={h:row[y] for h,cols in ref['data'].get(q,{}).items()
                   for col,row in cols if col==x and row[y]}
            must={h for h,g in goals.items() if g==max(goals.values())}
            expected={h for k,a in t if k=='max' for h in a}
            assert expected==must and (not must or set(far)&must)
            assert all(set(both)&set(a) for c,a in t)
            count+=1
            arms+=len(must)
    print('Y optima checked against corrected rows',count,'winning keys',arms)

def six():
    a=list(map(json.loads,open('target/roots')))[1105]
    b=clock(a,'11')
    [(key,far,both,details)]=[r for r in map(json.loads,open('target/signals')) if r[0]==[1105,6,1]]
    assert len(both)==6 and len(far)==3
    z=json.load(open('target/all_six'))
    last,live,terms=expand(a,z,b,{(6,q):[1] for q in a['q']})
    union=set()
    rows=[]
    for q,n,items in details:
        paths=terms[6,1,q]
        F,_=frontier(last,live,paths,q,3)
        V=dense(F,60)
        assert V[0]>0
        vals={}
        for h in sorted({p[0] for p in paths}):
            opt,_=frontier(last,live,{p:t for p,t in paths.items() if p[0]==h},q,3)
            s=dense(opt,60)
            vals[h]=s if (q,(h,)) in live else (-1,)*60+s[-1:]
        assert tuple(map(max,zip(*vals.values())))==V
        assert tuple(map(max,zip(*(vals[h] for h in both if h in vals))))==V
        assert tuple(map(max,zip(*(vals[h] for h in far if h in vals))))[-1]==V[-1]
        for c,a0 in items:
            c=60 if c=='max' else c
            assert set(a0)=={h for h,p in vals.items() if p[c]==V[c]}
        print(q,'individual',n,'endpoints',V[0],V[-1])
        if q in 'ILZ':
            for c in (0,60):
                winners={h for h,r in vals.items() if r[c]==V[c]}
                assert winners and winners.isdisjoint(union)
                rows.append((q,c,V[c],sorted(winners)))
                union.update(winners)
    print('disjoint endpoint constraints')
    for r in rows:print(*r)
    assert len(rows)==6
if __name__=='__main__':
    reference()
    six()
