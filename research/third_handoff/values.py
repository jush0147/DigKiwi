"""Whole-domain comparison with exact integer numerators, no sampling."""
from fractions import Fraction
from game import *

def study(i,case,short,long,r,calls):
    tag,h,b,tape,bag,left=case
    d=dict(i=i,game=int(r['game']),g=len(h),calls=calls,old2=len(short),old3=len(long),
           words=len(draws(bag,len(h)-2)))
    d['den']=(18-wt(int(h[-1])))*272**2*d['words']
    d['live2']=int(r['spare_live'])*(d['den']//int(r['den']))
    names='live oracle xy z1 z2 z3 xz y1 y2 y3 yz original best4 shortfirst longfirst'.split()
    stats='p2 p3 triples common_lost union_lost oracle_lost'.split()
    d.update({k:0 for k in names+stats})
    if not short:return d,[]
    g=Game(case,short,long)
    assert d['den']==g.den
    a=g.stages(g.s)[0]
    assert d['live2']==int(g.w@a)
    d['p2']=int((a.reshape(100,10).max(axis=1)>0).sum())
    d["longfirst"]=d["live2"]
    if not long:return d,[]
    stages=g.stages(g.l)
    b=stages[0]
    o=np.sum(g.l.max(axis=0),axis=0,dtype=np.int32)
    assert np.all(b<=a) and np.all(b<=o)
    d['live']=int(g.w@b)
    d['oracle']=int(g.w@o)
    d['p3']=int((b.reshape(100,10).max(axis=1)>0).sum())
    d['triples']=int((b>0).sum())
    for key,name,groups in [('xy','z',10*X+Y),('xz','y',10*X+Z)]:
        d[key]=g.score(groups)
        for n in (1,2,3):d[name+str(n)]=g.late(stages,groups,n)
        assert d[key]<=d[name+'3']<=d[name+'2']<=d[name+'1']<=d['live']
    d['yz']=g.score(10*Y+Z)
    tab=[g.score(table_groups(t)) for t in labels]
    d['original']=tab[g.sel]
    d['best4']=max(tab)
    assert d['xz']<=d['original']<=d['best4']<=d['live']
    q,after2=divmod(g.lex(g.s,g.l),g.m+1)
    p,after3=divmod(g.lex(g.l,g.s),g.m+1)
    assert np.array_equal(q,a) and np.array_equal(p,b)
    assert np.all((after2<b)==(after3<a))
    d['shortfirst']=int(g.w@after2)
    d['longfirst']=int(g.w@after3)
    d['common_lost']=int((after2<b).sum())
    d['union_lost']=int((b<np.minimum(a,o)).sum())
    d['oracle_lost']=int((b<o).sum())
    pairs=[[i,int(k),int(a[k]),int(b[k]),int(after2[k]),int(after3[k]),int(o[k])]
            for k in np.flatnonzero(b)]
    return d,pairs

def run():
    rows=[]
    with open('target/triples','w') as out:
        for r in roots():
            d,v=study(*r)
            rows.append(d)
            for t in v:print(*t,file=out)
    assert len(rows)==1842
    with open('target/values.csv','w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for n in (0,3,4,5):
        ss=[r for r in rows if n in (0,r['g'])]
        print('g',n,'roots',len(ss),'calls',sum(r['calls'] for r in ss))
        for name in 'old2 old3 p2 p3 triples common_lost union_lost oracle_lost'.split():
            print(name,sum(r[name] for r in ss),'positive',sum(r[name]>0 for r in ss))
        for name in 'live2 live oracle xy z1 z2 z3 xz y1 y2 y3 yz original best4 shortfirst longfirst'.split():
            ref='live2' if name=='longfirst' else 'live'
            gain=[(Fraction(r[ref]-r[name],r['den']),r['i']) for r in ss if r[ref]>r[name]]
            avg=sum(Fraction(r[name],r['den']) for r in ss)/len(ss)
            print(name,'positive',sum(r[name]>0 for r in ss),'mean %',round(float(avg)*100,8),
                  'below',ref,len(gain),'worst',max(gain,default='-'))
if __name__=='__main__':run()
