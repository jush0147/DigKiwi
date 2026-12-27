"""Recover handoffs independently from lock histories. No actual future pieces are exported."""
import sys,json,lzma,collections
sys.path.insert(0,'../multi_return')
from history import games,events
from replay import prefix,dump,run,event
from online import Stream

def info(o):
    k=o['garbage_rows']
    holes=''.join(str((1023^v).bit_length()-1) for v in reversed(o['rows'][:k]))
    assert all(u!=v for u,v in zip(holes,holes[1:]))
    return dict(b=o['rows'][k:k+9],holes=holes,hold=o['hold'],tape=o['current']+''.join(o['next']),left=o['remaining'])
def height(b):return max([0]+[i+1 for i,v in enumerate(b) if v])
def cases():
    rows=map(json.loads,lzma.open('../multi_return/evidence/stages.xz'))
    for (s,i,g),(a,j,L) in zip(games(),rows,strict=True):
        assert (s,i)==(a,j)
        st=Stream(100,9)
        for e in events(g):st.consume(e)
        assert [list(r) for r in st.rows]==L
        for k,(ix,t,_,d,*_) in enumerate(L):
            if ix is None or k==0 or L[k-1][0] is None:continue
            x=info(g[t]['observation'])
            r=L[k-1][-1]
            assert 1<=r<=8 and r<=len(x['holes']) and x['hold'] and x['left']==100-d
            assert L[k][4]==d+r
            yield dict(id=[s,i,t],r=r,goal=min(4,r),**x),g,L,k
def data():
    c=collections.Counter()
    h=collections.Counter()
    with open('target/roots','w') as out:
        for x,g,L,k in cases():
            c[x['r']]+=1;h[height(x['b'])]+=1
            dump(out,x)
    print(sum(c.values()),sorted(c.items()),'heights',sorted(h.items()))
if __name__=='__main__':data()
