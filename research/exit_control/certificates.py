"""Independent lock search, without entry, height, or preparation pruning."""
from outcomes import *
from functools import lru_cache
from second import Replay

# Rules-derived reference masks and contact from visible_cost/verify_routes.py.
P='IOTSZJL'
rules=json.loads((HERE.parents[1]/'support/guideline.json').read_text())
forms={}
for p in P:
    m=rules['minos'][p]
    a=m['coords']
    forms[p]={}
    seen=set()
    for r in range(4):
        x=min(x for y,x in a)
        y=min(y for y,x in a)
        shape=tuple(sorted((v-y,u-x)for v,u in a))
        if shape not in seen:
            seen.add(shape)
            for col in range(10-max(u for v,u in shape)):
                forms[p][r,col]=tuple((v,u+col)for v,u in shape)
        a=[(m['width']-1-u,v)for v,u in a]

def position(o):return tuple(u for u in o['rows'][o['garbage_rows']:] if u)

def lock(rows,h,shape,y):
    a=[1023^(1<<h),*rows,0,0,0,0]
    landing=[(v+y+1,u) for v,u in shape]
    if any(a[v]>>u&1 for v,u in landing):return
    if all(v>0 and not a[v-1]>>u&1 for v,u in landing):return
    for v,u in landing:a[v]|=1<<u
    dug=int(a[0]==1023)
    assert dug==int(y<0)
    return tuple(m for m in a[1:] if m and m!=1023),dug

def words(o,n):
    q=o['current']+''.join(o['next'])
    used=(o['locked']+7)%7
    def options(b,n):
        if not n:yield '';return
        for x in P:
            if x in b:continue
            for future in options((b+x) if len(b)<6 else '',n-1):
                yield x+future
    return list(options(q[-used:] if used else '',n))

def reachable(cap,hold,holes,queue,target,extension=False):
    # Bit 1: enough digs. Bit 2: enough digs and no net cap growth.
    total=sum(x.bit_count()for x in cap)
    @lru_cache(None)
    def solve(rows,h,j,t):
        if j>=target and not extension:return 1
        if len(queue)-t+j<target:return 0
        if t==len(queue):
            return 3 if sum(x.bit_count()for x in rows)<=total else 1
        answer=0
        for p,u in {(queue[t],h),(h,queue[t])}:
            for shape in forms[p].values():
                for y in range(-1,len(rows)+1 if len(queue)-t+j>target else 0):
                    dest=lock(rows,holes[j],shape,y)
                    if dest:
                        answer|=solve(dest[0],u,j+dest[1],t+1)
                        if answer==3:return answer
        return answer
    return solve(tuple(cap),hold,0,0)

def route(o,holes,seq,path,inputs,L,D,e):
    state=Replay(o)
    a=position(o)
    reserve=o['hold']
    j=0
    for t,((p,r,x,y),keys)in enumerate(zip(path,inputs,strict=True)):
        piece=P[p]
        assert piece==(reserve if keys[0]=='Hold' else seq[t]) and len(keys)<=40
        f=forms[piece][r,x]
        pts=[[v+y+state.g,u]for v,u in f]
        a,k=lock(a,holes[j],f,y)
        reserve=state.play(seq[t],reserve,dict(piece=piece,keys=keys,cells=pts,digs=k,cap=list(a)))
        j+=k
        if t==L-1:
            assert j==D and state.g==e['g'] and list(a)==e['a'] and reserve==e['r']
    if len(path)>L:
        assert j>=D+2 and sum(x.bit_count()for x in a)<=sum(x.bit_count() for x in e['a'])

def main(dst):
    keys=json.loads(subprocess.check_output(['node',HERE/'certify.mjs',src]))
    (dst/'keys.json').write_text(json.dumps(keys,separators=(',',':'))+'\n')
    stats=Counter()
    for i in range(N):
        _,f,data,records,games=load(i)
        if not f:continue
        p=f['pair']
        D=p['D']
        t=f['t']
        L=D+1
        o=records[t]['observation']
        h=[(x^1023).bit_length()-1 for x in reversed(o['rows'][:o['garbage_rows']])]
        q=o['current']+''.join(o['next'])
        assert p['W']==words(o,D-2)
        assert not reachable(position(o),o['hold'],h,q[:D],D)
        b=records[t+1]['observation']
        hit=o['remaining']-b['remaining']
        assert not reachable(position(b),b['hold'],h[hit:],q[1:L],D-hit)
        stats['roots']+=1
        assert p['pos']['route'][0]==p['neg']['route'][0]
        assert p['pos']['a']!=p['neg']['a']
        z=list(zip(p['pos']['labels'],p['neg']['labels'],strict=True))
        assert len(z)==len(p['W']) and z.count(('Y','N'))==p['n']>0
        assert all(a=='Y' or b=='N' for a,b in z)
        stats['words']+=len(z)
        for arm,choice in [('pos','good'),('neg','other')]:
            e=p[arm]
            route(o,h,q,e['route'],f[choice],L,D,e)
            for w,label in zip(p['W'],e['labels'],strict=True):
                stats[arm+'_'+label]+=1
                if label=='Y':
                    yes=keys[str(i)][arm][w]
                    route(o,h,q+w,e['route']+yes['route'],f[choice]+yes['keys'],L,D,e)
                    stats['witness_locks']+=L+3
                if label=='N':
                    r=reachable(e['a'],e['r'],h[D:],q[L:]+w,2,True)
                    assert r<2,(i,arm,w)
                    stats[arm+'_two_without_clear']+=int(r==1)
    (dst/'checks.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)
if __name__=='__main__':main(Path(sys.argv[1]))
