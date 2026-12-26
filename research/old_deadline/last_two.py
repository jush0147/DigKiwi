"""Check all legal replacements of the final two old holes of root 993."""
import sys,json
from neighbours import a,evaluate
def cases():
    for i in range(10):
        for j in range(10):
            if i!=5 and i!=j:yield dict(a,holes=f'545{i}{j}')
if __name__=='__main__':
    if len(sys.argv)==1:
        for z in cases():print(json.dumps(z,separators=(',',':')))
    else:
        for z,v in zip(cases(),map(json.loads,open(sys.argv[1])),strict=True):
            rows=list(evaluate(0,z,v,None))
            c=rows[-1]['S']
            print(z['holes'],c,len(rows)-1,[(x,y,s[-5])for x,y,q,_,s in rows[:-1] if c<=1 and s[0]==1 and s[-5] in (1,210)])
