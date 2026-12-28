"""Lift ordered words to first bags. The 4,800 bag choices fit a Python int."""
from collections import Counter
from itertools import permutations
from fractions import Fraction
from math import prod

P = 'IJLSTZ'
bags = [''.join(b) for b in permutations('IJLOSTZ') if b[:2] not in [('S','Z'),('Z','S')]]
den = 18*16**5*17**5


def emit(bag,flags):
    held = ''
    used = 0
    out = ''
    for i in range(6):
        p = bag[used]
        used += 1
        if flags >> i & 1:
            held,p = p,held
            if not p:
                p = bag[used]
                used += 1
        if p=='O':
            return None
        out += p
    return out


def compatible():
    words = {''.join(p):0 for p in permutations(P)}
    for j,b in enumerate(bags):
        options = {emit(b,k) for k in range(64)}-{None}
        if b[0]=='O':
            assert options=={b[1:]}
        for w in options:
            words[w] |= 1<<j
    for w,mask in words.items():
        # Construct all compatible input bags from the deadline inequality.
        partial = ['.......']
        for i,p in enumerate(w):
            partial=[s[:j]+p+s[j+1:] for s in partial for j in range(i+2) if s[j]=='.']
        all_bags = {s.replace('.','O') for s in partial}
        assert len(all_bags)==64
        assert {b for b in all_bags if b[:2] not in ('SZ','ZS')} == {
            bags[i] for i in range(len(bags)) if (mask>>i)&1}
    print('bags per ordering',sorted(Counter(v.bit_count() for v in words.values()).items()))
    return words


def weight(h):
    # Common denominator den. The first row is the first one inserted.
    a = [1 if c in '09' else 2 for c in h]
    return prod(a)*prod(15+x for x in a[:-1])


def scenario(mode,words):
    good = {}
    order_count = 0
    retained = [0]*5
    for line in open('target/solutions'+str(mode)):
        w,h,c = line.split()
        mask = words[w]
        order_count += 1
        if mode==1:
            cuts = good.setdefault(h,[0]*6)
            cuts[0] |= mask
            for i in range(5):
                if int(c)>>i&1:
                    cuts[i+1] |= mask
                    retained[i] += 1
        else:
            good[h]=good.get(h,0)|mask
    counts = [0]*6
    mass = [0]*6
    examples = {}
    for h,item in sorted(good.items()):
        mass_h = weight(h)
        v = item if mode==1 else [item]
        assert all(a&~v[0]==0 for a in v)
        for j,a in enumerate(v):
            k=a.bit_count()
            counts[j]+=k
            mass[j]+=k*mass_h
            if a!=v[0] and j not in examples:
                diff=v[0]^a
                examples[j]=[bags[(diff&-diff).bit_length()-1],h]
    print('mode',mode,'ordered',order_count,'distinct holes',len(good))
    for j in range(6 if mode==1 else 1):
        prob=Fraction(mass[j],len(bags)*den)
        print(j,order_count if j==0 else retained[j-1],counts[j],mass[j],prob,
              f'{float(prob)*100:.9f}%',examples.get(j,'-'))
    if mode==1:
        assert counts[-1]==counts[0] and mass[-1]==mass[0]
        with open('target/affected','w') as out:
            for h,v in sorted(good.items()):
                if any(a!=v[0] for a in v):
                    print(h,*[(v[0]^a).bit_count() for a in v[1:5]],file=out)
        return {h:v[0] for h,v in good.items()}
    return good


if __name__=='__main__':
    assert len(bags)==4800
    assert sum(weight(f'{n:06d}') for n in range(1000000)
               if all(a!=b for a,b in zip(f'{n:06d}',f'{n:06d}'[1:])))==den
    print('denominators',len(bags)*10*9**5,len(bags)*den)
    words=compatible()
    prev={}
    for mode in (2,1,0):
        succ=scenario(mode,words)
        assert all(not (mask & ~succ[h]) for h,mask in prev.items())
        prev=succ
