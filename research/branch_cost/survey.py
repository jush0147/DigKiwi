"""Verify every old trade-off, measure sparse descriptions and single-budget query costs."""
from collections import Counter
from data import records
from digits import dense,valid,frontier,generators,fill,query,demand
import json

def run():
    s=Counter()
    sizes=Counter()
    examples={}
    with open('target/points','w') as out:
        for key,B,T,f in records():
            N=B[0]
            v=dense(f,N)
            assert valid(v,B) and frontier(v)==f,key
            p=generators(v,B)
            assert fill(p,B)==v,key
            for i,(c,y) in enumerate(p):
                assert query(p[:i]+p[i+1:],B,c)<y
            for c in range(N+1):
                assert query(p,B,c)==v[c]
            at=0
            for y in range(1,v[-1]+1):
                while v[at]<y:at+=1
                assert demand(p,B,y)==at
            s.update(groups=1,pairs=len(f),kept=len(p),single=len(p)==1,two=len(p)<=2,
                     zero=f[0][1]==0,strict=len(p)<len(f),positive=sum(y>0 for c,y in f),
                     budgets=N+1,demands=v[-1],nonzero_strict=len(p)<sum(y>0 for c,y in f))
            sizes[len(p)]+=1
            for name,w in [('longest',len(f)),('most',len(p)),('saved',len(f)-len(p))]:
                if name not in examples or examples[name][0]<w:
                    examples[name]=(w,key,B,p)
            if key[0] in (1608,1097) and key[2:]==(2,'L') and T==(20,20,0,0,0):
                print('old pair',key,B,T,p)
            print(json.dumps([key,B,p],separators=(',',':')),file=out)
    print('total',dict(s))
    print('sizes',sorted(sizes.items()))
    print(examples)
if __name__=='__main__':run()
