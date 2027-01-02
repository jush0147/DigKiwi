from itertools import combinations,permutations
from start import spec
import json
from geo import blocks
def zs(b,p):
    cells=spec[p]['coords']
    norm=set()
    for _ in range(4):
        h=min(i for i,j in cells)
        v=min(j for i,j in cells)
        norm.add(tuple(sorted((i-h,j-v)for i,j in cells)))
        cells=[(-x,y)for y,x in cells]
    for shape in sorted(norm):
        for x in range(10-max(j for i,j in shape)):
            i=max([0]+[1+k-y for y,j in shape for k,t in enumerate(b) if t>>(j+x)&1])
            a=list(b)+[0]*4
            for y,j in shape:a[y+i]|=1<<(x+j)
            if 1023 in a:continue
            while not a[-1]:a.pop()
            yield tuple(a)
def go():
    for pair in combinations(range(20),2):
        b=(sum(1<<i for i in pair if i<10),sum(1<<(i-10)for i in pair if i>=10))
        if not b[0]:continue
        if not b[1]:b=b[:1]
        for suffix,goal,r in [('LJS',4,'ITZ'),('LJZ',7,'ITS'),('JLZ',7,'ITS')]:
            for a,p,q in permutations(r):
                for z in zs(b,a):
                    for h1,d in blocks(z,p):
                        for h2,d2 in blocks(d,q):
                            if h2 in (h1,goal)or d2!=(3,):continue
                            yield [b,a+p+q+suffix,[h1,h2,goal],z,d,d2]
if __name__=='__main__':
    for rec in go():print(json.dumps(rec))
