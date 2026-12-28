"""Native forward check on the fixed visible eight-hole example, independent of mask DP."""
import sys
from collections import defaultdict
from multiprocessing import Pool
from game import roots,Game
sys.path.insert(0,'../contact_transfer')
from native import invoke,query
from study import static

def batch(keys):
    return [(k,[(d,tuple(v)) for d,v in raw]) for k,raw in zip(keys,
        invoke('native',(query(*k,False) for k in keys)),strict=True)]

def solve(pool,case,words,holes):
    _,old,b,tape,rem,left=case
    assert len(old)==5 and left>=17 and all(x!=y for x,y in zip(holes,holes[1:]))
    todo={(tuple(b),9,tape[0],0,(),w) for w in words}
    seen={}
    found={7:set(),8:set()}
    for t in range(9):
        pending=defaultdict(list)
        for b,g,h,d,hist,w in todo:
            c=(tape+w)[t+1]
            x=int(holes[d])
            assert g>=2 and t-d in (0,1)
            for p in sorted({h,c}):
                # If we have used up P, skip shapes which cannot possibly dig.
                if t>d and not static(list(b),x,p):continue
                pending[b,g,x,p].append((h if p==c else c,d,hist,w))
        new=sorted(set(pending)-set(seen))
        for z in pool.imap(batch,(new[i:i+128] for i in range(0,len(new),128))):
            seen.update(z)
        print('lock',t+1,'states',len(todo),'new queries',len(new),flush=True)
        todo=set()
        for (b,g,x,p),sources in pending.items():
            for dig,v in seen[b,g,x,p]:
                zero=sum(z.bit_count() for z in v)==sum(z.bit_count() for z in b)+4
                for h,d,hist,w in sources:
                    if not dig and (t!=d or t==8):continue
                    k=d+dig
                    g2=9 if zero else max(3,g-dig)
                    if d<5:hist+=((p,bool(dig),v),)
                    if dig and k>=7:found[k].add((hist,w))
                    if k<8:todo.add((v,g2,h,k,hist,w))
    return found

def check(i,xyz):
    i,case,s,l,_,_=next(r for r in roots() if r[0]==i)
    g=Game(case,s,l)
    print(i,case)
    with Pool(3) as pool:got=solve(pool,case,g.words,case[1]+str(xyz))
    for k,m in [(7,g.s),(8,g.l)]:
        expected=set()
        for j,history in enumerate(g.hist):
            path=tuple((p,d,tuple(b)) for p,d,b in history)
            for w,word in enumerate(g.words):
                if m[j,w,xyz]:expected.add((path,word))
        assert got[k]==expected
        print('dug',k,'distinct history / word',len(expected),
              'old histories',len({h for h,w in expected}),'words',len({w for h,w in expected}))
if __name__=='__main__':
    check(1745,848)
    check(387,527)
