"""Search inputs with all seven usable current pieces from one fresh bag."""
from random import Random
import json
from pathlib import Path
import sys
P='IJLOSTZ'


def cases(n):
    roots=list(map(json.loads,open('target/roots')))
    pool=[i for i,a in enumerate(roots) if len(a['holes'])==3 and len(a['q'])==2]
    rng=Random(319263)
    for i in range(n):
        j=rng.choice(pool)
        a=roots[j]
        w=''.join(rng.sample(P,7))
        h=a['holes']
        if rng.randrange(3):
            b=rng.choice('0123456789'.replace(h[0],''))
            h=h[0]+b+rng.choice('0123456789'.replace(b,''))
        yield j,w,h,a


if __name__=='__main__':
    for i,(j,w,h,a) in enumerate(cases(int(sys.argv[1]))):
        print(i,a['carry']+w,h,*a['actual'])
