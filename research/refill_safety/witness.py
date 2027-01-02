"""Check the local obstruction two ways: capacity DP and explicit answer menus."""
from itertools import combinations,combinations_with_replacement,product
from native import H,read
from safety import *
A=('O',3,3,3)
Q=(29,32,34,46,58)
def mask(ws):return sum(1<<i for i in ws)

def explicit(t,h):
    # Without any private memory after the first move. At the observation of x,
    # choose up to two actions; each extra preparation can then use another question.
    choices=defaultdict(list)
    for p in t.raw:
        if p[:len(h)]!=h:continue
        results=[]
        for x,f in t.raw[p].items():
            opts=[]
            for move,suffix in f.items():
                if isinstance(suffix,int):opts.append(suffix)
                else:
                    opts.extend(m|n for m,n in combinations_with_replacement(suffix.values(),2))
            results.append(maximal(m|n for m,n in combinations_with_replacement(opts,2)))
        choices[p[len(h)]].append(maximal(union(l)for l in product(*results)))
    menus={}
    for a,rows in choices.items():
        if h+(a,) in t.raw:
            assert len(rows)==1
            menus[a]=rows[0]
        else:
            available=[m for ls in rows for m in ls]
            menus[a]=maximal(m|n for m,n in combinations_with_replacement(available,2))
    return menus

def families(menus,allow_duplicates):
    return maximal(m|n for a,b in combinations_with_replacement(menus,2)
                   if a!=b or allow_duplicates for m in menus[a] for n in menus[b])

def local_tables(t,h):
    tab=tables(t,h,None)
    active={p[-1]for p in t.reset if p[:-1]==h}
    flow=step(tab.values(),4)
    forget=step([{m:n for m,n in c.items() if a not in active or n==1}for a,c in tab.items()],4)
    return tab,active,flow,forget

def report(row):
    d=next(d for k,d in jobs([row])if k[2]==10)
    t=Tree(d)
    tab,active,flow,forget=local_tables(t,H)
    menus=explicit(t,H)
    assert all(menus[a]==maximal(m for m,k in tab[a].items()if k==1) for a in tab)
    assert all(H+(a,) in t.raw for a in tab.keys()-active)
    print('successful actions',len(tab),'including Z',len(active))
    for k in (1,2,3,4):
        f,g=[maximal(m for m,j in table.items()if j<=k)for table in (flow,forget)]
        print('labels',k,'frontier sizes',len(f),len(g),'scores',f[0].bit_count(),g[0].bit_count())
        if k==1:
            before,after=f,g
            # Independent check. Forbid duplicating even a non-Z action in the
            # explicit reset construction. Equality certifies this suffices.
            assert f==families(menus,True) and g==families(menus,False)
        else:
            assert f==g==(t.total,)
    assert t.solve(1)==t.solve(8)==(t.total,)
    print('reopen from z',t.total.bit_count())
    lost,=[m for m in before if not any(m&n==m for n in after)]
    assert lost==union(menus[A]) and tab[A][lost]==2
    print('lost mask',list(bits(lost)))
    complements=sorted(lost^m for m in maximal(lost&n for n in after))
    print('minimal omissions',[list(bits(m))for m in complements])
    assert len(complements)==5 and all(not a&b for a,b in combinations(complements,2))
    gaps=sorted(sorted(w)for w in product(*(bits(m)for m in complements)))
    assert len(gaps)==12 and tuple(gaps[0])==Q
    print('minimal obstructions',gaps)
    for a in sorted(menus):
        hit=maximal(mask(Q)&m for m in menus[a])
        if hit:print(a,'maximal one-entry on Q',[list(bits(m))for m in hit])
    for p,m in sorted(t.tips.items()):
        if p[:3]==H+(A,):
            print(p[3],'on Q',list(bits(mask(Q)&m)),'on all',list(bits(m)))
    # Early label can instead carry an index into two disjoint pairs of actions.
    k=mask(Q)
    opts=[(a,m)for a,ls in sorted(menus.items())for m in ls]
    def cover(selection):return k&union(m for a,m in selection)==k
    plans=[list((a,list(bits(m&k)))for a,m in picks)
           for picks in combinations(opts,3) if len({a for a,m in picks})==3 and cover(picks)]
    print('early example',plans[0])
    assert not any(cover(pair)for pair in combinations(opts,2)if pair[0][0]!=pair[1][0])
    assert any(cover(pair)for pair in combinations(opts,2)if pair[0][0]==pair[1][0]==A)
    for label,group in [('flow',before),('reset',after)]:
        with open('target/'+label,'w')as out:
            for m in group:print(' '.join(map(str,bits(m))),file=out)

def twins():
    row=next(r for r in batch('cases')if r[:2]==[3,529])
    d=next(d for key,d in jobs([row])if key[2:]==(1,'O'))
    t=Tree(d)
    h=(('S',127,10,2,2,2),('T',10,2,2,2))
    tab,active,f,r=local_tables(t,h)
    levels,pair=exchanges(tab,active)
    a,b=sorted(pair)
    assert pair_block(tab,pair) and tab[a]==tab[b] and f==r
    one=step([{m:n for m,n in c.items()if k not in active or n==1}for k,c in tab.items()if k!=b],4)
    print('twins',a,b)
    for table in (f,r,one):
        print('scores at DD', [max(m.bit_count() for m,j in table.items()if j<=k)for k in (1,2)])
    for m,j in tab[a].items():
        if j==1:print('twin option',list(bits(m)))
    limited=Tree({k:m for k,m in d.items()if k[0][:3]!=h+(b,)})
    assert limited.solve(1)==t.solve(1)==(t.total,)
    print('reopen from z',t.total.bit_count())
if __name__=='__main__':
    row,=read('paths')
    report(row)
    twins()
