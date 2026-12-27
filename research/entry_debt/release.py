"""Public position in, nonanticipating policy certificates out."""
from pathlib import Path
import sys,time,json,gzip,csv,subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
DIR=Path(__file__).resolve().parent
PREV=DIR.parent/'continuation_cost'
sys.path.insert(0,str(PREV))
from trigger import R,event,job,table,check,rules,encode,PIECES
from boards import suffix,pool

def tape(s,i):
    return [json.loads(line)for line in gzip.open(s/f'{i:02}.jsonl.gz')][:-1]

def packet(o,lim,wide):
    h,q,u,g,*c=job(o)
    mask=sum(1<<PIECES.index(p) for p in pool(o))
    return (h,q,u,mask,g,*c,*lim,PIECES.index(wide['piece']),wide['rotation'],wide['column'],wide['row']-g)

def optimal(b,o,lim,wide):
    arg=packet(o,lim,wide)
    raw=subprocess.check_output([b/'hold_open','proof'],text=True,input=encode([*rules(),arg]))
    *lines,last=raw.splitlines()
    assert last.startswith('@ ')
    n,m,*values,nodes,branches,cpu=map(int,last.split()[1:])
    words=set(suffix(pool(o),3))
    assert len(words)==n and len(values)==16
    lo,hi=values[:8],values[8:]
    assert all(0<=u<=v<=n for u,v in zip(lo,hi))
    seen={};wins=[set()for _ in lo];proof=[]
    for line in lines:
        played,reserve=line.split(' /')
        tag,index,word,*moves=played.split()
        j=int(index)
        assert tag=='W' and word in words and word not in wins[j]
        wins[j].add(word)
        assert 6<=len(moves)<=9 and moves[-1].endswith(',-1')
        for t,a in enumerate(moves):
            # At t=0,1,2 all worlds with the same revealed prefix must agree.
            assert seen.setdefault((j,word[:t],t),a)==a
        cert=[]
        if 0<j<7:
            cert=moves[:j]
            for z in range(1,j+1):
                if sum(a.endswith(',-1')for a in cert[:z])>=lim[6]:
                    cert=cert[:z];break
            cert+=reserve.split()
            assert len(cert)<=6
        else:assert not reserve
        proof.append([j,word,moves,cert])
    assert list(map(len,wins))==lo
    return dict(n=n,first=m,lo=lo,hi=hi,nodes=nodes,branches=branches),proof,cpu

def validate(items):
    jobs={};checks=[]
    for i,o,lim,wide,proof in items:
        for j,word,moves,cert in proof:
            for p in (moves,cert):
                if not p:continue
                key=(i,word[:max(0,len(p)-6)],tuple(p))
                jobs.setdefault(key,(o,key[1],p))
                checks.append((j,key,p is cert,lim,wide,o))
    keys=list(jobs);out={}
    for start in range(0,len(keys),192):
        batch=keys[start:start+192]
        for k,(steps,g,h) in zip(batch,check([jobs[q]for q in batch]),strict=True):
            assert len(steps)==len(k[2])
            out[k]=steps
    buttons=[]
    for j,k,is_cert,lim,wide,o in checks:
        steps=out[k]
        if is_cert:
            assert all(sum(v['digs'] for v in steps[:z])>=n for z,n in enumerate(lim))
        else:
            assert sum(v['digs']for v in steps)==6 and steps[-1]['digs']
            if j==7:
                a=steps[0]
                assert a['piece']==wide['piece']
                assert min(x for y,x in a['cells'])==wide['column']
                assert min(y for y,x in a['cells'])==wide['row']
    for k in keys:buttons.append([*k,[v['keys']for v in out[k]]])
    return buttons

def analyze(b,s,d,refresh):
    d.mkdir(exist_ok=True,parents=True)
    saved=None if refresh else R.read(s/'events.gz')
    def one(i):
        a=tape(s,i)
        v=event(b,a) if refresh else saved[i]
        if not v:return v,None
        t=v['t'];o=a[t]['observation']
        if o['garbage_rows']<6:return v,None
        w=a[t]['decision'];lim=v['due']
        meta,proof,cpu=optimal(b,o,lim,w)
        return v,(o,lim,w,meta,proof,cpu)
    events=[];records=[];work=[];times=[];proofs=[]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i,(v,data) in enumerate(ex.map(one,range(64))):
            events.append(v)
            r=dict(i=i,t=v['t'] if v else '',used=int(data is not None))
            if data:
                o,lim,w,m,p,us=data
                times.append((i,us))
                work.append((i,o,lim,w,p))
                proofs.append((i,p))
            else:m=dict(n=1,first=0,lo=[0]*8,hi=[0]*8,nodes=0,branches=0)
            r.update(n=m['n'],first=m['first'],nodes=m['nodes'],branches=m['branches'])
            for j in range(8):
                for k in ['lo','hi']:r[k+str(j)]=m[k][j]
            records.append(r)
    if refresh:R.write(d/'events.gz',events)
    print('solver microseconds median, p95, max',np.quantile([v for i,v in times],[.5,.95,1]),flush=True)
    checked=validate(work)
    R.write(d/'policies.gz',proofs)
    R.write(d/'keys.gz',checked)
    table(d/'release.csv',records)
    stats(records,d,dict(events=sum(bool(v)for v in events),policies=sum(len(p)for i,p in proofs),
                         paths=len(checked),locks=sum(len(v[-1])for v in checked)))

def stats(records,d,res):
    def a(k):return np.array([[r[k+str(j)]/r['n'] for r in records]for j in range(8)])
    u,v=a('lo'),a('hi')
    ids=np.random.default_rng(60916).integers(64,size=(10000,64))
    res.update(used=sum(r['used']for r in records),lo=u.mean(1).tolist(),hi=v.mean(1).tolist(),
               mismatches=int((u!=v).any(axis=0).sum()),drops=[int((u[j]>v[j+1]).sum())for j in range(6)])
    for name,j,k in [('release',1,6),('immediate',0,1),('total',0,6),('wide_vs_keep',7,1)]:
        x=u[j]-v[k];y=v[j]-u[k]
        res[name]=dict(low=float(x.mean()),high=float(y.mean()),wins=int((x>0).sum()),losses=int((y<0).sum()),
                       interval=[float(np.quantile(x[ids].mean(1),.025)),float(np.quantile(y[ids].mean(1),.975))])
    (d/'stats.json').write_text(json.dumps(res,indent=1)+'\n')
    print(res)
if __name__=='__main__':analyze(Path(sys.argv[1]),PREV/'blind',Path(sys.argv[2]),False)
