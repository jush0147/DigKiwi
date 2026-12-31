"""After-the-fact bounds over every route that could make the intervention target."""
from score import inputs,arrival,write,Counter,json,Path,sys
from functools import cache
sys.path.insert(0,'../o_choice')
from reversal import TYPES
from debt import strip,earliest,pose
from make import emit

def jobs(n):
    for i in range(n):
        r,end,z=inputs(i)
        f=z['first']
        if not f:continue
        t,k=f['t'],f['k']
        o=r[t]['observation']
        cap=o['rows'][o['garbage_rows']:]
        while cap and not cap[-1]:cap.pop()
        holes=[]
        for row in r[t:]:
            a=row['observation']
            d=o['remaining']-a['remaining']
            for j,m in enumerate(reversed(a['rows'][:a['garbage_rows']])):
                x=(1023^m).bit_length()-1
                if d+j==len(holes):holes.append(x)
                assert holes[d+j]==x
        if len(holes)<=k:continue
        W=arrival([v['observation']for v in r[t:]],100-end['cleared'])
        C=arrival([a for a,_ in z['fork']['trace']],z['fork']['remaining'])
        assert len(C)>k and len(W)>k and C[k-1]<=6<W[k-1]
        def src(j):
            state=r[t+j]['observation']
            return state['current']+''.join(state['next'])
        q=src(0)+src(6)
        assert all(src(j)==q[j:j+6] for j in range(7))
        yield (str(i),o['hold'],cap,holes[:k],q[:6]),dict(game=i,t=t,k=k,visible=int(o['garbage_rows']>k),
                         next_hole=holes[k],W7=W[k-1],C7=C[k-1],W8=W[k],C8=C[k]),q,f['route']

def endpoint(job,path):
    _,hold,cap,h,q=job
    a=list(cap)
    d=0
    for j,(p,r,x,y) in enumerate(path):
        if TYPES[p]!=q[j]:
            assert TYPES[p]==hold
            hold=q[j]
        for z,v in enumerate(pose[p,r,x],y):
            if z<0:
                assert z==-1 and v==1<<h[d]
                d+=1
            else:
                if z==len(a):a.append(0)
                assert not a[z]&v
                a[z]|=v
        a=[v for v in a if v!=1023]
    assert d==len(h)
    return (len(path),tuple(a),hold)

def run(n,log,dest):
    records=iter(jobs(n))
    result=[];paths=0
    for line in open(log):
        row=line.split()
        if row[0]=='B':
            job,stats,q,used=next(records)
            assert job[0]==row[1]
            endpoints=set();found=False;count=0
        if row[0]=='R':
            path=[list(map(int,row[j:j+4]))for j in range(1,len(row),4)]
            found|=path==used
            endpoints.add(endpoint(job,path))
            paths+=1;count+=1
        if row[0]!='E':continue
        assert row[4]=='1'and int(row[3])==count and found
        x=stats['next_hole']
        def price(v):
            j,a,r=v
            return max(j+1+strip(a,x),j+earliest(a,x,q[j:j+6],r))
        low=100
        for v in sorted(endpoints,key=lambda v:(v[0]+1+strip(v[1],x),v)):
            if v[0]+1+strip(v[1],x)>=low:break
            low=min(low,price(v))
        actual=price(endpoint(job,used))
        assert low<=actual<=stats['C8']
        result.append(dict(**stats,paths=count,endpoints=len(endpoints),bound=low,chosen=actual))
    assert next(records,None)is None
    write(dest,'exits',result)
    print(json.dumps(dict(paths=paths,n=len(result),visible=sum(r['visible']for r in result),
          delayed=sum(r['C8']>r['W8']for r in result),forced=sum(r['bound']>r['W8'] for r in result),
          chosen=sum(r['chosen']>r['W8'] for r in result),visible_forced=sum(r['bound']>r['W8']and r['visible']for r in result)),indent=2))
if __name__=='__main__':
    if sys.argv[1]=='inputs':emit(v[0]for v in jobs(int(sys.argv[2])))
    else:run(int(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
