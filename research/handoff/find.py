"""Discovery search on complete endgame handoffs. Outputs every input and retained pair."""
from cubes import *
import subprocess,itertools
sys.path.insert(0,'../double_return')
from ceiling import move,trim,choose
def call(w,args):
    z=subprocess.check_output(['target/release/'+w[0],*w[1:]],input=''.join(json.dumps(x)+'\n' for x in args),text=True)
    return list(map(json.loads,z.splitlines()))
def skyline(b):
    return tuple(height([v&1<<j for v in b]) for j in range(10))
def mass(b):return sum(v.bit_count() for v in b)
def col(b):return tuple(sum(v>>j&1 for v in b) for j in range(10))
def run_mode():
    req=[]
    ref=[]
    for i,(z,g,L,k) in enumerate(cases()):
        if z['left']!=z['r'] or z['r']>4:continue
        t=z['id'][2]
        seq=events(g)
        for s in range(t-1,max(t-7,L[k-1][1]-1),-1):
            p=seq[s:t].replace('Z','P').replace('C','P')
            if p[0]!='P' or p.count('P')>2:continue
            a=info(g[s]['observation'])
            if len(a['holes'])!=a['left'] or a['left']>=9:continue
            req.append(dict(a,events=p))
            ref.append([i,s,z])
    raw=call(['forks'],req)
    return list(zip(req,ref,raw,strict=True))
def groups(rows):
    # Find both skyline aliases and aliases of the lower three ordinary rows.
    S=collections.defaultdict(list)
    for j,((b,h),path) in enumerate(rows):
        for m,feat in enumerate([skyline(b),tuple(b[:3]),(skyline(b),col(b)),tuple(b[:2])]):
            S[m,h,mass(b),height(b),feat].append(j)
    return [v for v in S.values() if len(v)>1]
def direct(x,b,h):
    a={(trim(b),h)}
    for cur,hole in zip(x['tape'],x['holes']):
        a={(v,carry) for v0,held in a for used,carry in choose(cur,held)
           for v in move(v0,int(hole),used,True)}
        if not a:break
    return bool(a)

def scan():
    res=run_mode()
    data=[]
    cnt=collections.Counter()
    for a,(i,s,z),rows in res:
        cnt.update(requests=1,boards=len(rows))
        c=groups(rows)
        use=set()
        for group in c:
            if any(direct(z,*rows[j][0]) for j in group):
                use.update(group)
        cnt.update(retained=len(use))
        data.append([a,i,s,z,[rows[j] for j in sorted(use)]])
    print(dict(cnt))
    with open('target/matches','w') as out:
        for line in data:dump(out,line)
if __name__=='__main__':scan()
