"""Exploratory test biased towards fitting both J footprints."""
import json
import random
from examples import one
from cases import dump
from native import invoke


def source():
    rng = random.Random(8071)
    for i in range(120000):
        x = rng.randrange(2,9)
        b = []
        for j in range(rng.randrange(2,8)):
            r = rng.randrange(1023)
            if i%4:
                r &= rng.randrange(1023)
            if j==0:
                r &= ~(7<<(x-2))
            if j==1:
                r &= ~(3<<x)
            b.append(r)
        yield b, x


def check():
    raw = list(source())
    lost = invoke('contact-transfer', ([b,9,'J'] for b,x in raw), 'lost')
    count = 0
    with open('target/stress','w') as out:
        for i,((b,planted),missing) in enumerate(zip(raw,lost,strict=True)):
            for v,m in missing:
                for x in range(10):
                    if m>>x&1:
                        pairs = one(b,9,x,'J')
                        assert len(pairs)==2 and sum(not f for _,_,f in pairs)==1
                        assert v == next(u for u,k,f in pairs if not f)
                        assert (b[0]^v[0]).bit_count()==3
                        count+=1
                        dump(out,[i,b,planted,x,pairs])
    print('lost J horizontal exits',count,'from',len(raw),'boards, all ten holes per board')
    b,x = raw[70808][0][:],2
    # Greedy deletion for the selected example; then check every subset.
    for j in reversed(range(len(b))):
        for k in range(10):
            if b[j]>>k&1:
                b[j] ^= 1<<k
                if not any(mask>>x&1 for v,mask in next(invoke(
                        'contact-transfer',[[b,9,'J']],'lost'))):
                    b[j] ^= 1<<k
    assert b == [0,18,64,10]
    cells = [(i,k) for i,r in enumerate(b) for k in range(10) if r>>k&1]
    hits = []
    with open('target/subsets','w') as out:
        for mask in range(1<<len(cells)):
            s = [0]*len(b)
            for j,(i,k) in enumerate(cells):
                if mask>>j&1:
                    s[i] |= 1<<k
            arms = one(s,9,x,'J')
            if any(not f for v,k,f in arms):
                hits.append(mask)
            dump(out,[mask,s,arms])
    print('subsets with a missing exit', hits)


if __name__ == '__main__':
    check()
