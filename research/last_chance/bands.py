"""What can be ruled out using only the first k ordinary rows?"""
from collections import Counter
import sys,json
def data(path):
    for line in open(path):
        i,t,g,h,a,sources,tests=json.loads(line)
        for p,r,x,dist in tests:
            yield i,t,h,a,p,r,x,dist,p in sources
def report(path,results):
    totals=Counter()
    layers=[Counter()for _ in range(8)]
    examples=[]
    for row,values in zip(data(path),open(results),strict=True):
        i,t,h,a,p,r,x,dist,on=row
        v=list(map(int,values.split()))
        assert len(v)==17 and v[0]==int(dist is not None)
        totals['checked']+=1
        totals['impossible']+=1-v[0]
        prev=1
        for j,c in enumerate(layers):
            safe,cropped=v[1+j*2:3+j*2]
            assert v[0]<=safe<=prev and cropped<=safe
            prev=safe
            c['ruled_out']+=1-safe
            c['naive_ruled_out']+=1-cropped
            if not cropped and v[0]:
                c['false_rejections']+=1
                c['false_rejections_available']+=int(on)
                examples.append([i,t,h,a,p,r,x,j+1,dist,on])
    return dict(totals=totals,by_row_count=layers,counterexamples=examples)
if __name__=='__main__':
    if len(sys.argv)==2:
        for i,t,h,a,p,r,x,d,on in data(sys.argv[1]):
            print('IOTSZJL'.index(p),r,x,h,len(a),*a)
    else:print(json.dumps(report(*sys.argv[1:]),indent=2))
