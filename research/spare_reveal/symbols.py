"""Post hoc. All 115975 deterministic partitions of the advance notice of S."""
import sys,json
from collections import Counter
from itertools import combinations
import numpy as np
from forward import expand
from records import games,emit

def partitions(i=0,groups=()):
    if i==10:
        yield groups
        return
    for j in range(len(groups)):
        yield from partitions(i+1,groups[:j]+(groups[j]|(1<<i),)+groups[j+1:])
    yield from partitions(i+1,groups+(1<<i,))

parts=sorted(partitions(),key=len)
assert len(parts)==115975 and len(set(parts))==len(parts)
ALL=(1<<len(parts))-1
ids=np.arange(1024)
bits=1<<np.arange(10)
indicator=(ids[:,None]&bits)>0
def pack(v):
    return int.from_bytes(np.packbits(v,bitorder='little').tobytes(),'little')

# Which partitions contain a class with exactly this set of columns?
index=np.zeros((1024,len(parts)),dtype=np.uint8)
for j,groups in enumerate(parts):index[list(groups),j]=1
contains=[pack(row)for row in index]
del index
by_size=Counter(map(len,parts))

def interval(groups):
    return all((x+(x&-x))&x==0 for x in groups)
contiguous=pack([interval(groups)for groups in parts])
def code(groups):
    return ''.join(str(next(i for i,m in enumerate(groups)if m>>s&1))for s in range(10))

same_color={(i,j):sum(contains[k] for k in range(1024)if k>>i&1 and k>>j&1)
            for i,j in combinations(range(10),2)}

def describe(mask):
    assert mask
    first=lambda m:parts[(m&-m).bit_length()-1]
    g=first(mask)
    line=first(mask&contiguous)
    # Would a graph of incompatible pairs suffice to express the exact constraint?
    pairs=[]
    graph=ALL
    for (i,j),same in same_color.items():
        # Classes both containing i and j cannot co-occur.
        if not same&mask:
            pairs.append(str(i)+str(j))
            graph &= ~same
    assert graph&mask==mask
    return dict(k=len(g),map=code(g),ordered=len(line),orderedMap=code(line),
                passing=mask.bit_count(),binary=(mask&((1<<512)-1)).bit_count()-(mask&1),
                pairs=' '.join(pairs),extra=(graph^mask).bit_count())

def aggregate(rows):
    if None in rows:return rows[None]
    return np.maximum.reduce([sum(aggregate(c)for c in v.values())for v in rows.values()])

def prices(t):
    # Normal timings above the first advance of S. Preserve all tied choices.
    if None in t:return t[None],t[None],ALL
    if 'advance' in t:
        assert len(t)==1
        v=aggregate(t['advance'])
        total=int(v[bits].sum())
        good=ALL
        for a in np.where(v!=indicator@v[bits])[0]:
            good &= ~contains[a]
        return total,int(v[-1]),good
    full=low=ok=0
    for branch in t.values():
        f=h=0
        mask=ALL
        for c in branch.values():
            x,y,m=prices(c)
            f+=x
            h+=y
            mask &= m
        if f>full:full,ok=f,mask
        elif f==full:ok |= mask
        low=max(low,h)
    return full,low,ok

def analyze(worlds,trial):
    # Until the natural disclosure at d=G-1, an advance, if any, starts
    # precisely at the nonclear prep. R remains exact. Never reveal real S early.
    g=trial['g']
    tree={}
    for history,w,r,s,jr,js,e,l in worlds:
        a=tree
        advance=False
        for m,j,d,age in history:
            obs=(w[:j],r if j>=jr else -1)
            a=a.setdefault(m,{}).setdefault(obs,{})
            if d>=g-1:
                assert j>=js and j>=len(w)
                if advance:
                    if None not in a:a[None]=np.zeros(10,dtype=np.int64)
                    a[None][s]=l
                else:a.setdefault(None,{})[s]=l
                break
            if j==js:
                assert m&31 and jr<=j and not advance
                a=a.setdefault('advance',{})
                advance=True
    def convert(a,early=False):
        if None in a:
            a[None]=indicator@a[None] if early else sum(a[None].values())
            return
        if 'advance' in a:
            convert(a['advance'],True)
            return
        for children in a.values():
            for c in children.values():convert(c,early)
    convert(tree)
    f,h,ok=prices(tree)
    assert [h,f]==trial['best'][5:7]
    # Check first sufficient map and one unsuccessful coarsening with a
    # literal trie. The code is shared across all R, words and action histories.
    def direct(part):
        codebook=code(part)
        root={}
        for history,w,r,s,jr,js,e,l in worlds:
            a=root
            for m,j,d,age in history:
                label=(w[:j],r if j>=jr else -1,
                       s if d>=g-1 else codebook[s]if j>=js else None)
                a=a.setdefault(m,{}).setdefault(label,{})
                if d==g-1:break
            a[None]=l
        def best(t):
            if None in t:return t[None]
            return max(sum(best(x)for x in branch.values())for branch in t.values())
        return best(root)
    for mask,want in [(ok,True),(ALL^ok,False)]:
        if mask:assert (direct(parts[(mask&-mask).bit_length()-1])==f)==want
    return ok

if __name__=='__main__':
    stats=Counter()
    rows=[]
    joint=ALL
    for i,end,obs,trials in games():
        for trial in trials:
            z=json.loads(next(sys.stdin))
            assert (z['i'],z['t'])==(i,trial['t'])
            if trial['best'][5]==trial['best'][6]:continue
            worlds=list(expand(obs[z['t']][0],z['items'],trial,stats))
            mask=analyze(worlds,trial)
            joint &= mask
            rows.append(dict(i=i,t=z['t'],**describe(mask)))
    assert not sys.stdin.read().strip()
    emit(sys.argv[1],rows)
    print(json.dumps(dict(affected=len(rows),bySize=by_size,minimum=Counter(r['k']for r in rows),
            ordered=Counter(r['ordered']for r in rows),common=describe(joint)),indent=2))
