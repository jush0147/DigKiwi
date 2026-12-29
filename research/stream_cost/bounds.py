"""Per-tape evaluation only. These results must never be passed to a live policy."""
from pathlib import Path
from multiprocessing import Pool
from hashlib import sha256
import time,json,gzip,subprocess,resource,sys,os
from tapes import read
from oracle import forms

def starters(h,q):
    supply=[max(d,j) for d,j in enumerate([i for i,p in enumerate(q)if p!='O'][:100],1)]
    # Chronological action on an empty cap, omit all occupancy constraints between digs.
    f={(0,q[0])}
    edge=[255]*100
    for t,c in enumerate(q[1:],1):
        u=set()
        for d,r in f:
            for p,b in [(c,r),(r,c)]:
                u.add((d,b))
                if forms[p,int(h[d])]:
                    edge[d]=min(edge[d],t)
                    if d<99:u.add((d+1,b))
        if edge[-1]<255:break
        f=u
    assert len(supply)==100
    return supply,edge

def cpu():
    r=resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime

def one(job):
    path,out,exe=job
    *turns,end=[json.loads(x)for x in gzip.open(path)]
    assert end['status']=='finish',end
    h,q,t=read(path)
    s,e=starters(h,q)
    v={}
    raw=f'{h} {q}\n'
    for mode,name in enumerate(('area','both')):
        before=cpu()
        line=subprocess.check_output([exe,str(mode)],input=raw,text=True)
        v[name]=list(map(int,line.split()))
        v[name+'_cpu_s']=round(cpu()-before,6)
    a,b=v['area'],v['both']
    for x in (s,e,a,b,t):
        assert len(x)==100 and all(i<j for i,j in zip(x,x[1:])),(path,x)
    assert all(i<=j<=k<=m<=n for i,j,k,m,n in zip(s,e,a,b,t)),(path,s,e,a,b,t)
    obj=dict(v,supply=s,edge=e,actual=t,holes=h,pieces=q,
             decision_wall_us=sum(r.get('wall_us',0)for r in turns))
    out.write_text(json.dumps(obj,separators=(',',':'))+'\n')
    return out.name, v['area_cpu_s'], v['both_cpu_s']

if __name__=='__main__':
    src,out,exe=map(Path,sys.argv[1:4])
    workers=int(sys.argv[4])
    m=json.loads((src/'draw.json').read_bytes())
    out.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for i in range(len(m['seeds'])):
        for arm in ['same','swap']:
            jobs.append((src/arm/f'{i:02}.jsonl.gz',out/f'{arm}{i:02}.json',exe.resolve()))
    if 'WAIT_FOR_HOST' in os.environ:
        assert sha256(exe.read_bytes()).hexdigest()==m['hashes']['stream']
    def ready():
        for job in jobs:
            if 'WAIT_FOR_HOST' in os.environ:
                while not job[0].exists() or time.time()-job[0].stat().st_mtime<1:time.sleep(1)
            yield job
    t0=time.monotonic()
    with Pool(workers) as pool:
        for j,(name,a,b) in enumerate(pool.imap_unordered(one,ready()),1):
            print(j,name,a,b,round(time.monotonic()-t0,2),flush=True)
