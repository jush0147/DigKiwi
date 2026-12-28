"""Independent forward expansion via raw Stacker for the six-lock example."""
import sys,json
from collections import defaultdict
from multiprocessing import Pool
sys.path.insert(0,'../contact_transfer')
from native import invoke,query
from study import static

def batch(keys):
    for k in keys:assert len(k)==4
    return [(k,[(d,tuple(v)) for d,v in raw]) for k,raw in zip(keys,
        invoke('native',(query(*k,False) for k in keys)),strict=True)]

def solve(pool):
    # Hard-code the public state. 43 garbage remaining, so a zero-clear always fills to 9.
    seq='JZITLTI'
    todo={((1009,960),9,'J',0,(), ''):True}
    # Keys contain physical state, number dug, old history and generated new prefix.
    pending={}
    seen={}
    found=defaultdict(set)
    for t in range(6):
        pending.clear()
        for b,g,h,d,hist,tail in todo:
            spare=t==d
            for p in sorted({h,seq[t+1]}):
                if d<3:xs='341'[d]
                elif len(tail)>d-3:xs=tail[-1]
                else:xs=''.join(x for x in '0123456789' if x!=('1'+tail)[-1])
                for x in xs:
                    if not spare and not static(list(b),int(x),p):continue
                    k=b,g,int(x),p
                    pending.setdefault(k,[]).append((h,d,hist,tail))
        new=sorted(set(pending)-set(seen))
        for z in pool.imap(batch,(new[i:i+128] for i in range(0,len(new),128))):
            seen.update(z)
        print('step',t+1,'front',len(todo),'new queries',len(new),flush=True)
        todo={}
        for (b,g,x,p),sources in pending.items():
            for dig,v in seen[b,g,x,p]:
                zero=sum(z.bit_count() for z in v)==sum(z.bit_count() for z in b)+4
                for h,d,hist,tail in sources:
                    if not dig and (t!=d or t==5):continue
                    k=d+dig
                    g2=9 if zero else g-dig
                    h2=h if p==seq[t+1] else seq[t+1]
                    if d<3:
                        hist+=((p,bool(dig),v),)
                    else:
                        # Append the hole column once, keeping the same column over a P.
                        tail=tail[:d-3]+str(x)
                    if k==5:
                        found[hist].add((tail,'early' if len(hist)==4 else 'zero' if t==4 else 'late'))
                    else:
                        todo[v,g2,h2,k,hist,tail]=True
    return found

if __name__=='__main__':
    with Pool(3) as pool:got=solve(pool)
    assert set(y for z in got.values() for y,_ in z)=={str(x)+str(y) for x in range(10)
              for y in range(10) if x!=1 and x!=y}
    _,_,_,raw=json.loads(open('target/paths').readlines()[1662])
    expected=defaultdict(set)
    for path,[(zero,p,q)] in raw:
        key=tuple((p,d,tuple(b)) for p,d,b in path)
        for mask,mode in [(int(zero,16),'early' if len(path)==4 else 'zero'),(int(p,16)|int(q,16),'late')]:
            expected[key].update((f'{i:02d}',mode) for i in range(100) if mask>>i&1)
    assert got==expected
    print('identical routes',len(got),'route / pair / mode',sum(map(len,got.values())))
