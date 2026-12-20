"""Conservative prefix cache keys on 85 previously sampled, eligible Wide spawns."""
import argparse
from collections import Counter
from pathlib import Path
import json

from panel import ARMS,games
from study import examples,save_csv

MASK=(1<<64)-1


def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK
    x=((x^(x>>27))*0x94d049bb133111eb)&MASK
    return x^(x>>31)


def samples(o):
    # Independent translation of ordinary (12-world, depth-10) Wide draws.
    assert o['hold'] and 8<=o['locked']<=119 and o['remaining']>=35
    k=7-o['locked']%7
    window=[o['current']]+o['next']
    seen=window[-(7-k):] if k!=7 else []
    residual=[c for c in 'IOTSZJL' if c not in seen]
    assert len(residual)==k
    g=o['garbage_rows']
    assert 3<=g<=9 and not any(o['rows'][g+6:])
    cap=sum(v<<(j*10) for j,v in enumerate(o['rows'][g:g+6]))
    rng=0x519633d25dcd4e1^((cap*0x9e3779b97f4a7c15)&MASK)^o['remaining']
    def roll():
        nonlocal rng
        rng^=(rng<<13)&MASK
        rng^=rng>>7
        rng^=(rng<<17)&MASK
        return rng>>32
    n=8 if k==1 else 7
    for i in range(12):
        left=list(residual) if k>1 else list('IOTSZJL')
        stock=[]
        for j in range(n,11):
            if not left:
                left=list('IOTSZJL')
            stock.append(left.pop((i if j==n else roll())%len(left)))
        orbit=stock.copy()
        if k in (3,4):
            left=list(residual)
            code=i
            for j in range(k):
                shift=mix(cap^o['remaining']^j) if j else 0
                code,rank=divmod(code,len(left))
                orbit[j]=left.pop((rank+shift)%len(left))
        assert stock[0]==orbit[0] and stock[k:]==orbit[k:]
        holes=[(1023^v).bit_length()-1 for v in reversed(o['rows'][:g])]
        while len(holes)<20:
            v=(roll()%18+1)//2
            if v!=holes[-1]:
                holes.append(v)
        yield stock,orbit,holes


def run(folder):
    rows=[]
    for src in ARMS:
        control=dict(games(src))
        for r in examples(folder,src)[0]:
            i,t=r['i'],r['t']
            o=control[i][t]['observation']
            k=7-t%7
            worlds=list(samples(o))
            g=o['garbage_rows']
            n=8 if k==1 else 7
            first=min(n-1,g)+1
            for arm,j in [('wide',0),('orbit',1)]:
                pair=len(set(tuple(w[j][:2]) for w in worlds))
                cnt=Counter(tuple(w[j][:k]) for w in worlds) if k<=4 and k!=1 else {}
                if arm=='orbit' and k in (3,4):
                    assert len(cnt)==(6 if k==3 else 12) and len(set(cnt.values()))==1
                    assert pair==(6 if k==3 else 12)
                slots=plain=strict=0
                for d in range(first,11):
                    # A transition at depth d consumes at most d holes. The
                    # static evaluator then reads at most four from the cursor.
                    # Include the whole generated piece prefix through depth d.
                    pieces=[tuple(w[j][:max(0,d-n+1)]) for w in worlds]
                    plain+=12-len(set(pieces))
                    strict+=12-len(set((p,tuple(w[2][:d+4])) for p,w in zip(pieces,worlds)))
                    slots+=12
                rows.append(dict(source=src,i=i,t=t,k=k,arm=arm,g=g,pairs=pair,distinct=len(cnt) or None,
                             shared=first-1,slots=slots,by_piece=plain,by_piece_hole=strict))
    save_csv(folder/'prefixes.csv',rows)
    for arm in ('wide','orbit'):
        group=[r for r in rows if r['arm']==arm]
        print(arm,[sum(r[f] for r in group) for f in ['shared','slots','by_piece','by_piece_hole']])
        for k in (2,3,4):
            sub=[r for r in group if r['k']==k]
            print(k,len(sub),[sum(r[f] for r in sub)/len(sub) for f in ['pairs','distinct']])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    run(p.parse_args().folder)
