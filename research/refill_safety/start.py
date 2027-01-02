"""Build a deterministic catalogue of straight-drop six-dig openings, holding O."""
import json,sys
sys.path.insert(0,'../refill_stream')
from geo import spec, forms
pieces='IJLOSTZ'

def setup():
    with open('target/forms.h','w') as out:
        for p in pieces:
            cells=spec[p]['coords']
            norm=set()
            for _ in range(4):
                h=min(i for i,j in cells)
                v=min(j for i,j in cells)
                norm.add(tuple(sorted((i-h,j-v)for i,j in cells)))
                cells=[(-x,y)for y,x in cells]
            for shape in sorted(norm):
                for x in range(10-max(j for i,j in shape)):
                    m=sum(1<<(i*10+j+x)for i,j in shape)
                    low=[j+x for i,j in shape if i==0]
                    print(f'init({pieces.index(p)}, {m}ULL, {low[0]if len(low)==1 else -1});',file=out)

def openings():
    q={((),'',-1):[]}
    for i in range(6):
        v={}
        for (b,s,k),path in q.items():
            for p in 'IJLSTZ':
                if p in s:continue
                for x in range(10):
                    if x==k or any(t>>x&1 for t in b):continue
                    for cells in sorted(forms[p]):
                        r=list(b)+[0]*3
                        for h,j in cells:
                            y=x+j
                            if y<0 or y>=10 or any(t>>y&1 for t in b[h:]):break
                            r[h]|=1<<y
                        else:
                            while r and not r[-1]:r.pop()
                            a=tuple(t for t in r if t!=1023)
                            v.setdefault((a,''.join(sorted(s+p)),x),path+[(p,x,a)])
        q=v
    return q

if __name__=='__main__':
    setup()
    q=openings()
    with open('target/start','w') as f, open('target/openings','w') as g:
        for i,((b,_,k),path) in enumerate(q.items()):
            print(json.dumps(path),file=g)
            if len(b)<=3: print(i,k,sum(t<<(10*j) for j,t in enumerate(b)),file=f)
    print('openings',len(q))
