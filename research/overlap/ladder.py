"""Exact first-lock sets for an H/H goal. Emit hard-drop witnesses for Rust."""
import json
from fractions import Fraction
from pathlib import Path
from check import drop
assert __debug__
S=json.loads(Path('../../support/guideline.json').read_text())['minos']
A=('26813528','TZLISOJOLJTSZITJZIOLS',[52,56,19,77,4,50,1,23,6,10,14,12,17,58])
B=('13519428','OTSILJZZIJLOSTZTILJOSO',[8,50,62,5,2,15,51,19,10,54,7,15,22,62,37])
def options(p,x):
    a=S[p]['coords']
    seen=set()
    for r in range(4):
        low=min(i for i,j in a)
        base=[j for i,j in a if i==low]
        if len(base)==1:
            pts=frozenset((i-low-1,j-base[0]+x) for i,j in a if i!=low)
            if pts not in seen and all(0<=j<10 for i,j in pts):
                yield pts,10*r+min([x]+[j for _,j in pts])
                seen.add(pts)
        a=[(-j,i) for i,j in a]
def sift(b):
    full={i for i,_ in b if all((i,x) in b for x in range(10))}
    return frozenset((i-sum(y<i for y in full),x) for i,x in b if i not in full)
def paths(b,hold,q,hs):
    if not hs:
        yield [],True
        return
    x=hs[0]
    for p,next_hold,flag in [(q[0],hold,0),(hold,q[0],40)]:
        for pts,c in options(p,x):
            if pts&b:continue
            hd=not any(j==y and i>z for i,j in b for z,y in [*pts,(-1,x)])
            for seq,ok in paths(sift(b|pts),next_hold,q[1:],hs[1:]):
                yield [flag+c,*seq],ok and hd

def study(file,root,left):
    past,q,script=root
    h=len(left)+1
    assert all(set(q[i:i+7])==set('IJLOSTZ') for i in range(0,len(q)-6,7))
    print('H',h,'holes',past+'|'+left+'?')
    mass={}
    value=Fraction(0)
    for x in range(10):
        if x==int(left[-1]):continue
        hs=left+str(x)
        holes=past+hs+('0123456789' if x!=0 else '1234567890')
        assert all(i!=j for i,j in zip(holes,holes[1:]))
        obs=(0,9,'-',0,0)
        for c in script: obs=drop(obs,q,holes,c)
        d,g,hold,a,b=obs
        assert d==8 and g>=h and hold!='-' and a==len(script)+1
        if root==A:assert (g,hold,b)==(8,'T',0x8020399)
        else:assert (g,hold,b)==(7,'Z',0x120)
        cells={(i//10,i%10) for i in range(10*8) if b>>i&1}
        relaxed=set()
        replay={}
        for seq,ok in paths(cells,hold,q[a:],list(map(int,hs))):
            relaxed.add(seq[0])
            if ok:replay.setdefault(seq[0],seq)
        assert relaxed==replay.keys()
        w=Fraction(1 if x in (0,9) else 2,17 if left[-1] in '09' else 16)
        if replay:value+=w
        print(hs,sorted(relaxed))
        # Even a losing goal has a verified script up to the entrance.
        for key,seq in (replay or {None:[]}).items():
            if key is not None:mass[key]=mass.get(key,0)+w
            print(holes,q,len(script),len(seq),*script,*seq,file=file)
    print('full',value,'fixed first',dict(sorted(mass.items())),'loss',value-max(mass.values()))
    assert value>max(mass.values())

if __name__=='__main__':
    with open('target/ladder.txt','w') as file:
        for segment in ('1','07','027'):study(file,B,segment)
        study(file,A,'2518')
