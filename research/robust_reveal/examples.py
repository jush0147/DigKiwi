"""Literal antichains and #447 difference sets. Check the selected public boards."""
from pathlib import Path
import sys,gzip,json,itertools
from cuts import analyze
from audit import atoms,history,scalar,check

def maxima(xs):
    keep=[]
    for x in sorted(set(xs),key=lambda v:(-v.bit_count(),v)):
        if not any(x&~y==0 for y in keep):keep.append(x)
    return keep

def family(tree):
    if None in tree:return [tree[None]]
    union=[]
    for children in tree.values():
        ways=[0]
        for branch in children.values():
            add=family(branch)
            ways=[a|b for a in ways for b in add]
        union+=ways
    return maxima(union)

def merged(a,b):
    return ''.join(str(a if s==b else s)for s in range(10))

def example(folder,i):
    z=json.load(open(folder/f'ex{i}.json'))
    scripts=json.load(gzip.open(folder/f'ex{i}.json.gz'))['stats']
    t=z['result']
    items=z['items']
    g=t['g']
    out=dict(source=z['source'],i=i,t=t['t'],unit=t['unit'],scripts=scripts)
    for dual,name in [(False,'loose'),(True,'both')]:
        a=analyze(g,items,dual=dual)
        check(g,items,a,dual)
        out[name]=a
    W=atoms(items,True)
    histories=history(items,g,W)
    exact='0123456789'
    A=family(histories(exact))
    B=family(histories('0000000000'))
    def pack(x):return [v for j,v in enumerate(W) if x>>j&1]
    weight=lambda n:1 if n in (0,9)else 2
    def point(x):
        v=[0,0]
        for w,r,s,t in pack(x):v[t]+=weight(r)*weight(s)*272//(18-weight(r))
        return tuple(v)
    def front(xs):
        pts=set(map(point,xs))
        return sorted(p for p in pts if not any(q!=p and all(a>=b for a,b in zip(q,p))for q in pts))
    loss=[]
    for x in A:
        diffs=[x&~y for y in maxima([x&y for y in B])]
        if 0 in diffs:continue
        if i in (23,99):
            assert len(diffs)==3 and all(not a&b for a,b in itertools.combinations(diffs,2))
        loss.append(dict(maximum=pack(x),losses=list(map(pack,diffs))))
    out.update(fullSets=len(A),delayedSets=len(B),lost=len(loss),front=[front(A),front(B)])
    if i in (23,99):
        out['differences']=loss
        assert len(loss)==(1 if i==23 else 24)
        assert len(out['both']['witness'])==3
        # Enumerate the exact obstruction when two columns alone are merged.
        edges=[]
        for a,b in itertools.combinations(range(10),2):
            C=family(histories(merged(a,b)))
            if A!=C:edges.append([a,b])
        out['forbidden']=edges
    if i==99:
        assert edges==[[2,5],[2,6],[5,6]]
        assert out['loose']['k']==2 and out['both']['k']==3
        assert set(front(A))-set(front(B))=={(1012,404)}
        assert set(front(B))<=set(front(A))
        assert (944,472)in front(B)and (1778,398)in front(B)
        # All three proofs are small enough to replay by restricting worlds.
        triples=[]
        for x,y in edges:
            anchor=(5,0,1)if (x,y)==(2,6)else (0,8,0)
            required=[('SO',1,x,0),('SO',1,y,0),('SO',*anchor)]
            mask=sum(1<<W.index(v)for v in required)
            partial=merged(x,y)
            assert scalar(histories(exact,mask))==3 and scalar(histories(partial,mask))==2
            assert all(scalar(histories('0000000000',mask^(1<<W.index(v))))==2 for v in required)
            triples.append(dict(merge=[x,y],required=required))
        out['triples']=triples
    if i==13:
        # A joint requirement missed by *all* deadline mixtures on the true law.
        H=histories(exact)
        ranks=sorted(((v[6],m)for m,v in t['head']),reverse=True)
        assert len(W)==38 and ranks[7]==(816,25089)
        assert len(H)==14 and {m for value,m in ranks if value==2096}=={21504,26372}
        assert all(v[0]==0 for m,v in t['head'])
        ranked=family({m:H[m]for m in [21504,26372]})
        chosen=family({m:H[m]for m in [21504,25089]})
        assert A==chosen and len(A)==5 and len(ranked)==4
        triple=[('',6,s,0)for s in (1,3,8)]
        holes=sum(1<<W.index(v) for v in triple)
        covers={m:[pack(x) for x in maxima([holes&y for y in family({m:H[m]})])] for m in H}
        assert [m for m,x in covers.items() if triple in x]==[25089]
        gaps=[]
        for x in A:
            differences=[x&~y for y in maxima([x&y for y in ranked])]
            if 0 not in differences:gaps.append(sorted(differences))
        assert gaps==[sorted(1<<W.index(v) for v in triple)]
        out['ranking']=ranks
        out['covers']=covers
        out['rankedMaxima']=list(map(pack,ranked))
        out['allMaxima']=list(map(pack,A))
    if i==33:
        # Even every nonnegative weighting of loose successes ties these openings.
        assert out['loose']['a']==out['both']['a']==1
        xx=histories(exact)
        loose=[k for k,x in enumerate(W)if not x[3]]
        mask=sum(1<<k for k in loose)
        assert len(loose)==18
        out['openingFronts']={m:front(family({m:child}))for m,child in xx.items()}
        same=[m for m,child in xx.items() if any(u&mask==mask for u in family({m:child}))]
        assert sorted(same)==[4196,4228,9792]
        assert out['openingFronts'][4196]==out['openingFronts'][4228]==[(944,0)]
        assert out['openingFronts'][9792]==[(876,544),(910,374),(944,170)]
        assert len(A)==len(family({9792:xx[9792]}))
        assert A==family({9792:xx[9792]})
    if i==107:
        assert out['loose']['a']==1 and out['both']['a']==2
    if i==126:
        # Natural-law safety for every single pair in #448, versus robust safety.
        assert len(out['loose']['witness'])==2
        out['forbidden']=[[a,b]for a,b in itertools.combinations(range(10),2)
                          if A!=family(histories(merged(a,b)))]
    return out

if __name__=='__main__':
    print(json.dumps([example(Path(sys.argv[1]),i) for i in [99,23,107,126,33,13]],indent=2))
