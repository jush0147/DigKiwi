"""Post hoc search in single-hole variants of #993, including all negative results."""
import sys,json
from decision import evaluate
a=json.loads(open('target/roots').readlines()[993])
def variants():
    hs=a['holes']
    assert hs=='54542' and a['age']==5 and a['dug']==4 and a['q']=='S'
    for j in range(1,5):
        for h in '0123456789':
            w=hs[:j]+h+hs[j+1:]
            if w!=hs and all(u!=v for u,v in zip(w,w[1:])):yield dict(a,holes=w)
if __name__!='__main__':pass
elif len(sys.argv)==1:
    for z in variants():print(json.dumps(z,separators=(',',':')))
else:
    for a,z in zip(variants(),map(json.loads,open(sys.argv[1])),strict=True):
        rows=list(evaluate(0,a,z,None))
        c=rows[-1]['S']
        opts=[(s[0]-s[-6],x,y,s) for x,y,q,_,s in rows[:-1] if c<=1 and s[-5]==210]
        print(a['holes'],c,len(rows)-1,len(opts),min(opts,default=None))
