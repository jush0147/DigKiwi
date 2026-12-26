"""Search for extremes separated by y alone, keeping root, x and q fixed."""
import json,sys
from itertools import product
from neighbours import a,evaluate

def cases():
    for w in product('0123456789',repeat=3):
        h='54'+''.join(w)
        if all(u!=v for u,v in zip(h,h[1:])):
            yield dict(a,holes=h)

if __name__=='__main__':
    if len(sys.argv)==1:
        for z in cases():print(json.dumps(z,separators=(',',':')))
    else:
        for z,v in zip(cases(),map(json.loads,open(sys.argv[1])),strict=True):
            rows=list(evaluate(0,z,v,None))
            c=rows[-1]['S']
            hits=[(x,y,s[-5])for x,y,q,_,s in rows[:-1] if c<=1 and s[0]==1 and s[-5] in (1,210)]
            mixed=sorted({x for x,y,t in hits if t==1}&{x for x,y,t in hits if t==210})
            print(z['holes'],c,len(rows)-1,hits,'same x',mixed)
