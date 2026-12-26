"""Count attainable bag prefixes for each publicly calculable exit."""
from position import *
from collections import defaultdict
from itertools import permutations
PAIRS=[''.join(z) for z in permutations(PIECES,2)]

def asks(data):
    for (src,hs,*_),(info,ends) in zip(cases().values(),data,strict=True):
        assert info['h']==int(hs[-1])
        for e in ends:yield e.query(e.level,info['h'],src[e.t-2:] or '-')

if __name__=='__main__' and sys.argv[1]=='input':
    print(encode([*rules(),*asks(parse(open(sys.argv[2])))]),end='')

def coverage(ends,masks,level):
    prefixes=defaultdict(int)
    best=all_bits=0
    for e,pair in zip(ends,masks,strict=True):
        bits=pair[2-level]
        if not bits:continue
        best=max(best,bits.bit_count())
        all_bits|=bits
        for record in e.parents:
            q,*moves=record.split(':')
            if int(q)>=level:prefixes[tuple(moves)]|=bits
    # Can distinguish the first fresh draw on move six and both on move seven.
    grouped=defaultdict(list)
    for (x,y,z),mask in prefixes.items():grouped[x,y].append(mask)
    legal=max((sum(max(((v>>j)&63).bit_count() for v in group)
                   for j in range(0,42,6)) for group in grouped.values()),default=0)
    assert best<=legal<=all_bits.bit_count()
    return best,legal,all_bits.bit_count()

def scores(ends,h,masks):
    legal=[j for j,e in enumerate(ends) if e.level==2]
    clean=min(legal,key=lambda j:ends[j].burden(h))
    cover=min(legal,key=lambda j:(-masks[j][0].bit_count(),ends[j].burden(h)))
    a,b,c=coverage(ends,masks,2)
    x,y,z=coverage(ends,masks,1)
    assert a==masks[cover][0].bit_count() and a<=x and b<=y and c<=z
    return dict(clean=clean,cover=cover,clean_hits=masks[clean][0].bit_count(),
                fixed=a,adaptive=b,oracle=c,upper_fixed=x,upper_adaptive=y,upper_oracle=z)

def load_data(folder):
    data=parse((folder/'public').open())
    raw=iter(tuple(map(int,l.split())) for l in (folder/'matrix').open())
    result=[]
    for info,ends in data:
        masks=[next(raw) for _ in ends]
        assert all(not(lo&~hi) and hi<1<<42 for lo,hi in masks)
        result.append((info,ends,masks,scores(ends,info['h'],masks)))
    assert next(raw,None) is None
    return result
