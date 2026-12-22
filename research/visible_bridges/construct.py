"""Synthetic valid starts, first Hold parks O through six direct digs.
Search order for discovery only. All reported openings get exact independent replays."""
import json,random,itertools,sys
from pathlib import Path
from functools import lru_cache
shapes=json.loads(Path('../../support/guideline.json').read_text())['minos']
def options():
    for p,s in shapes.items():
        w=s['width']
        b=s['coords']
        for rot in ('','>','2','<'):
            low,x=min(b)
            if sum(i==low for i,j in b)==1:
                for offset in range(-min(j for i,j in b),10-max(j for i,j in b)):
                    masks=tuple(sum(1<<(j+offset) for i,j in b if i==k) for k in range(low+1,low+4))
                    d=offset-s['spawn'][1]
                    yield p,x+offset,masks,rot+'l'*(-d)+'r'*d+'!'
            b=[(w-j-1,i) for i,j in b]
opts=list(dict.fromkeys(options()))
@lru_cache(100000)
def digs(b):
    y=0
    cols=[]
    for row in reversed(b):
        y|=row
        cols.append(y)
    cols.reverse()
    out=[]
    for p,x,masks,m in opts:
        if y>>x&1 or any(u&v for u,v in zip(masks,cols)):continue
        rows=[b[j]|v for j,v in enumerate(masks)]
        rows=[v for v in rows if v!=1023]
        out.append((p,x,tuple(rows+[0]*(3-len(rows))),m))
    return out

def prefixes():
    rng=random.Random(207)
    seen=set()
    while True:
        path=[]
        b=(0,0,0)
        for _ in range(6):
            pool=[e for e in digs(b) if all(t[0]!=e[0] for t in path) and (not path or e[1]!=path[-1][1])]
            if not pool:break
            p,x,c,m=rng.choice(pool)
            path.append((p,x,m))
            b=c
        if len(path)==6 and b not in seen:
            seen.add(b)
            yield b,path
def first(b,path):
    return ('O'+''.join(e[0] for e in path),''.join(str(e[1]) for e in path),'H'+''.join(e[2] for e in path))

def hunt():
    for j,(b,path) in enumerate(prefixes()):
        if j>200000:break
        for x in range(9):
            row=3<<x
            if any(v&row for v in b):continue
            c=(row|b[0],row|b[1],b[2])
            if 1023 in c:continue
            for p1,h1,c1,m1 in digs(c):
                if p1=='I' or h1==path[-1][1]:continue
                for p2,h2,c2,m2 in digs(c1):
                    if p2 in (p1,'I') or h2==h1:continue
                    for p3,h3,c3,m3 in digs(c2):
                        if p3 in (p1,p2,'I') or h2==h3 or c3!=(1<<h3,0,0):continue
                        f,hs,cmd=first(b,path)
                        tail=p1+p2+p3+'I'+''.join(sorted(set(f)-set(p1+p2+p3+'I')))
                        print(j,b,f,hs,cmd,tail,str(h1)+str(h2)+str(h3),x,m1,m2,m3,c3)
                        return
if __name__=='__main__':hunt()
