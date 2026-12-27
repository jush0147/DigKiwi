"""Rebuild complete successful relations from an outer DAG, then test edges natively."""
from score import *
import subprocess
sys.path.insert(0,'../double_return')
from ceiling import trim,move
def confirm(x,T):
    H=tuple(map(int,x['holes']))
    length=len(H)
    wanted=set()
    @lru_cache(None)
    def outer(board,h,d,n,w):
        g=H[d:]
        opts=[]
        for c in ([x['tape'][n]] if n<6 else sorted({u[n-6]for u in x['words'] if u.startswith(w)})):
            q=w+c if n>=6 else w
            for piece,after in set([(c,h),(h,c)]):
                for dig in range(int(n-d==2),2):
                    for b in move(board,g[0],piece,bool(dig)):
                        state=b,after,d+dig,n+1,q
                        if d+dig==length or outer(*state):
                            wanted.add((board,g,piece))
                            opts.append((piece,state))
        return tuple(opts)
    start=trim(x['b']),x['hold'],0,0,''
    outer(*start)
    requests=sorted(wanted)
    out=subprocess.check_output(['target/release/confirm'],input=''.join(json.dumps(t)+'\n'for t in requests),text=True)
    allowed={key:set((d,tuple(v))for d,v in rows) for key,rows in zip(requests,map(json.loads,out.splitlines()),strict=True)}
    ids={(n,d,trim(b),h):int(k)for k,(n,d,b,h) in T[1].items()}
    # Forward propagation. All viable paths, no summary until an actual exit is crossed.
    states={(start,())};complete={};events=0
    while states:
        layer=set()
        for st,past in states:
            b,h,d,n,w=st
            for piece,z in outer(*st):
                a,v,j,k,q=z
                if (j-d,a) not in allowed[b,H[d:],piece]:continue
                events+=1
                keep=past
                if k<=2:keep=(*keep,(k,j,a,v))
                if d<x['cross']==j:
                    keep=(*keep,(k,j,a,v))
                if j<length:
                    layer.add((z,keep))
                else:
                    if x['cross']==1 and keep[0][1]==1:keep=(keep[0],keep[2],keep[1])
                    key=tuple(ids[r] for r in keep),q
                    complete[key]=min(complete.get(key,99),k)
        states=layer
    ref={(tuple(link),w):len(p) for (link,w),p in T[2]}
    assert complete==ref,(x['id'],len(complete),len(ref))
    stats=[outer.cache_info().currsize,len(requests),events,len(ref)]
    outer.cache_clear()
    return stats
def examples(zs,ts):
    for i,(z,t) in enumerate(zip(zs,ts,strict=True)):
        if i in [24,48,77,116,174,181]:yield i,z,t
if __name__=='__main__':
    for i,z,t in examples(read('input'),read('input.result')):print('history',i,confirm(z,t),flush=True)
    for i,(z,t) in enumerate(zip(read('v'),read('v.result'),strict=True)):
        if i in [235,262,280,284]:print('variant',i,confirm(z,t),flush=True)
