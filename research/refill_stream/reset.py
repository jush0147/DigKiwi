"""Recheck the archived masks, and audit the forced second refill via native paths."""
from itertools import combinations
from stream import source, jobs, Tree, sizes, union, bits
from collections import defaultdict,Counter
import json,lzma

def audit():
    pre=(('S',520),('I',776,256,256),('O',776,268,268))
    d=next(d for k,d in jobs(source('second'))if k==(3,2382,48,'I'))
    cut={k:m for k,m in d.items()if k[0][:3]==pre}
    assert {at for p,at in cut}=={2}
    # Directly count legal possibilities at the fourth hand from the native table.
    raw=defaultdict(int)
    n=0
    with lzma.open('../refill_three/evidence/rival-native.xz','rt') as f:
        for xy,_,found,*_ in map(json.loads,f):
            n+=1
            for moves,ends in found:
                if any(u=='I' for u,_ in ends):
                    path=tuple((p,*b)for p,b,k in moves)
                    if path[:3]==pre:raw[path,2]|=1<<int(xy)
    assert n==81 and raw==cut
    table=defaultdict(int)
    for (p,at),m in cut.items():table[p[3]]|=m
    for r,m in sorted(table.items()):print(r,list(bits(m)))
    assert len(table)==5
    row=[max(union(sub).bit_count()for sub in combinations(table.values(),j))for j in range(1,6)]
    print('one to five actions',row)
    assert row[1]==13 and row[3]==16
    for mode,subset in [('free',d),('fixed',cut)]:
        tree=Tree(subset)
        assert pre in tree.reset
        a=[sizes(tree.solve(m,name))[0]for m in (1,2,8)for name in ('flow','erase','reload','both')]
        print(mode,a)
        assert a==([35]*12 if mode=='free' else [13]*4+[16,16,13,13]*2)

def audit_tables():
    total=Counter()
    for name,count in zip(('routes','cases','first','second'),(1022,16909,135,92)):
        ref=None
        if name in ('routes','cases'):
            with lzma.open('../refill_machine/evidence/'+name+'.xz','rt')as f:
                ref={tuple(key[:4]):set(z)for key,z,*_ in map(json.loads,f)if key[-1]==3}
            assert len(ref)==count
        seen=set()
        hist=Counter()
        changed=loss=large=0
        with open('target/'+name+'-families')as f:
            for key,loc,fs in map(json.loads,f):
                k=tuple(key)
                assert k not in seen
                seen.add(k)
                assert len(fs)==6 and all(t==fs[0]for t in fs[1:5])
                if ref is not None:assert set(fs[0])==ref[k]
                hist.update(dict(loc))
                large+=len(fs[0])
                if fs[-1]!=fs[0]:
                    a,b=(int(group[0],16).bit_count()for group in (fs[0],fs[-1]))
                    print('two states and both resets',k,a,b)
                    changed+=1
                    loss+=a-b
        assert len(seen)==count
        print(name,count,large,sorted(hist.items()),changed,loss)
        total.update(hist)
    print('local message counts',sorted(total.items()))

if __name__=='__main__':
    audit()
    audit_tables()
