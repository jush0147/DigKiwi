"""Minimal obstructions by complements, and the exact four-boundary timetable."""
from itertools import product
from cert import *

def small(ms):
    out=[]
    for m in sorted(set(ms),key=lambda t:(t.bit_count(),t)):
        if not any(m&v==v for v in out):out.append(m)
    return out

def supports(xs):
    return tuple(int(m,16)for m in xs)

def cuts(tag):
    all_z={(mode,M):supports(xs)for mode,M,xs in read(tag+'-global')}
    old=all_z['flow',8]
    assert all_z['flow',2]==old
    kind='erase' if tag=='seam' else 'reload'
    reset=all_z[kind,8]
    assert reset==all_z['both',8]==all_z[kind,2]
    assert all_z['erase' if kind=='reload' else 'reload',8]==old
    winners=defaultdict(set)
    lost=[]
    for A in old:
        if A in reset:continue
        blocks=small(A&~r for r in reset)
        assert all(blocks)
        assert union(blocks).bit_count()==sum(t.bit_count()for t in blocks)
        print(tag,'old mask',hex(A),A.bit_count(),'minimal losses',[list(bits(t))for t in blocks])
        lost.append([hex(A),[list(bits(t))for t in blocks]])
        for items in product(*(bits(t)for t in blocks)):
            m=sum(1<<i for i in items)
            assert all(m&r!=m for r in reset)
            assert all(any(r&(m^(1<<i))==m^(1<<i)for r in reset)for i in items)
            winners[m].add(A)
    assert len(winners)==dict(turn=42,delay=12,three=2,seam=6)[tag]
    print(tag,'minimal examples',len(winners),'size',min(k.bit_count()for k in winners))
    assert len({k.bit_count()for k in winners})==1
    save(tag+'-losses',lost)
    save(tag+'-minimal',([list(bits(k)),[hex(m) for m in sorted(v)]]for k,v in sorted(winners.items())))
    return old,winners

def forced(tag,row,winners):
    ex={'turn':[5,14,30,40],'delay':[4,64,74,87],'three':[40,50,53],'seam':[42,43,45]}[tag]
    assert sum(1<<i for i in ex)in winners
    focus=CASES[tag][-1]
    for key,data in jobs([row]):
        z=key[2]
        if z!=focus:
            assert not all(union(data.values())>>i&1 for i in ex)
            continue
        need=ex[1:] if tag=='turn' else ex
        n=5 if tag=='seam' else 4 if tag=='delay' else 3
        paths=[]
        for w in need:
            a,={p[:n]for (p,t),m in data.items() if m>>w&1}
            print(tag,'%02d'%w,a)
            paths.append(a)
        if tag=='delay':
            assert len({p[:2]for p in paths})==1
            assert sorted(Counter(p[:3]for p in paths).values())==[1,3] and len(set(paths))==4
        else:
            assert len({p[:-1]for p in paths})==1 and len(set(paths))==3

def masks(r):return [[i+1 for i in bits(k)]for k in small(r)]

def schedule(tag,row,original,winners):
    all_z=defaultdict(list)
    plans=[]
    for key,data in jobs([row]):
        z=key[2]
        init=sum(t.bit_count()for t in row[3][z][2])
        paths=convert(data,init)
        for allowed in range(16):
            prog=compile_routes(paths,'flow',2,allowed)
            all_z[allowed].extend(prog)
            for m,plan in prog.items():
                check(plan,data,init,'flow',2,allowed)
                plans.append([allowed,z,hex(m),sorted(plan.items())])
    fs={k:maximal(v)for k,v in all_z.items()}
    assert fs[15]==original
    for k in range(16):
        for i in bits(k):
            assert all(any(x&r==x for r in fs[k])for x in fs[k^(1<<i)])
    best=sizes(original)[0]
    full=masks(k for k,f in fs.items()if f==original)
    maximum=masks(k for k,f in fs.items()if sizes(f)[0]==best)
    print(tag,'keep to match score',maximum,'to match all',full,
          '16 optima',[sizes(fs[k])[0]for k in range(16)])
    save(tag+'-schedule',([k,[hex(m)for m in fs[k]]]for k in range(16)))
    save(tag+'-clock',plans)
    per=defaultdict(int)
    for x in winners:
        mm=masks(k for k,f in fs.items() if any(x&r==x for r in f))
        per[str(mm)]+=1
    print('minimal examples',dict(per))

if __name__=='__main__':
    from collections import Counter
    for tag,row in zip(CASES,read('fast'),strict=True):
        baseline,winners=cuts(tag)
        forced(tag,row,winners)
        schedule(tag,row,baseline,winners)
