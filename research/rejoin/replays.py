"""Verify locks with two movement implementations. Rebuild each refill from the shared stream."""
from twins import *

def padded(h,n):
    while len(h)<n:h+='0' if h[-1]!='0' else '1'
    return h

def observation(o,c,g,h,d,held,t,q):
    assert len(h)>=d+g and len(c)+g<=20
    garbage=[1023^(1<<int(x)) for x in h[d:d+g][::-1]]
    return dict(o,hold=held,remaining=o['remaining']-d,locked=o['locked']+t,current=q[t],
                next=list(q[t+1:t+6]),garbage_rows=g,rows=garbage+c+[0]*(20-g-len(c)))

def replay(jobs,tag):
    # Future letters outside the route and holes below the last tested
    # hole are inert. Never replace the current top hole with padding.
    states=[o for o,q,h,v in jobs]
    dig=[0]*len(jobs)
    logs=[[] for _ in jobs]
    cached={}
    for j in range(max(len(v) for o,q,h,v in jobs)):
        req={}
        for i,(o,q,h,v) in enumerate(jobs):
            if j>=len(v):continue
            cur=states[i]
            assert q[j:j+6]==cur['current']+''.join(cur['next'])
            assert dig[i]<len(h) and holes(cur)[0]==h[dig[i]]
            # Physics and key generation only read board, current and Hold.
            key=cur['current'],cur['hold'],tuple(cur['rows']),cur['garbage_rows'],v[j]
            req.setdefault(key,[]).append(i)
        keys=[key for key in req if key not in cached]
        for p in range(0,len(keys),512):
            group=keys[p:p+512]
            batch=[(states[req[k][0]],'',[k[-1]]) for k in group]
            for k,((step,),g,held) in zip(group,check(batch),strict=True):
                cached[k]=step,g,held
        for k,indices in req.items():
            m,g,held=cached[k]
            for i in indices:
                o,q,h,v=jobs[i]
                dig[i]+=m['digs']
                states[i]=observation(o,m['cap'],g,padded(h,dig[i]+g),dig[i],held,j+1,q)
                logs[i].append(m['keys'])
    print(tag,len(jobs),'paths',sum(map(len,logs)),'locks',len(cached),'distinct locks',flush=True)
    return list(zip(states,logs))

def filled(q,n):
    return (q+'IOTSZJL'*4)[:n]

def schedules(dst):
    ledger={(e['panel'],e['i'],e['arm']):tr for e,tr in cases()}
    jobs=[];meta=[]
    for name in ['all','free','r1','r2','pair']:
        for r in csv.DictReader((dst/(name+'.csv')).open()):
            assert r['result'] in ['no','refill','progress','route']
            if r['result']!='route':continue
            i,t,k=map(int,(r['i'],r['t'],r['horizon']))
            tr=ledger[r['panel'],i,r['arm']] if 'arm' in r else stream(r['panel'],i)[t:]
            o=tr[0][0]
            assert o['locked']==t
            q,h=material(tr,k)
            v=r['route'].split()
            assert len(v)==k
            assert sum(a.endswith(',-1') for a in v[:int(r.get('r',1))])>=int(r.get('n',1))
            jobs.append((o,q,h,v))
            meta.append((tr[k][0],name,r))
    records=[]
    for (now,log),(end,name,r) in zip(replay(jobs,'endpoints'),meta,strict=True):
        if name in ['all','r1']:assert now==end
        if name=='pair':assert now['garbage_rows']==int(r['early'])
        assert cap(now)==cap(end)
        for key in ('hold','current','next','remaining','locked'):assert now[key]==end[key]
        a,b=holes(now),holes(end)
        assert a.startswith(b) or b.startswith(a)
        records.append([name,r['panel'],r['i'],r['t'],r['horizon'],r.get('arm'),now['garbage_rows'],log])
    dump(dst/'endpoint_keys.gz',json.dumps(records,separators=(',',':')).encode())

def example(dst):
    jobs=[];meta=[]
    root=stream('blind',24)[114][0]
    plans={3:['2,2,7,-1','1,0,5,0'],8:['1,0,5,0','2,2,7,-1']}
    for h,q,*_ in worlds():
        for y in '0123456789':
            if y==h[-1]:continue
            for g,v in plans.items():
                jobs.append((root,'OI'+q,'8'+h+y,v))
                meta.append((g,h,q,y))
    boards={};logs={}
    for (end,keys),(g,h,q,y) in zip(replay(jobs,'O/T prefixes'),meta,strict=True):
        assert state(end)==('I',g,1,100) and end['remaining']==39
        assert holes(end).startswith(h) and (g==3 or holes(end)[3]==y)
        assert end['current']+''.join(end['next'])==q
        assert logs.setdefault(g,keys)==keys
        boards[g,h,q,y]=end
    blocks=gzip.decompress((dst/'menus.gz').read_bytes()).decode().split('@\n')
    assert blocks.pop()==''
    jobs=[];meta=[]
    for (h,q,*_),block in zip(worlds(),blocks,strict=True):
        for line in block.splitlines():
            head,*paths=line.split(' | ')
            g,k,token,bits=head.split()
            g,k=int(g),int(k)
            seen=0
            for path in paths:
                y,*v=path.split()
                assert not seen>>int(y)&1
                seen|=1<<int(y)
                o=boards[g,h,q,y]
                jobs.append((o,filled(q,12),h+y,v))
                meta.append((g,h,q,k,token,y))
            assert seen==int(bits)
    keys=[];first={}
    for (o,q,h,v),(end,buttons),info in zip(jobs,replay(jobs,'O/T menus'),meta,strict=True):
        g,h,q,k,token,y=info
        assert len(v)<=k and end['remaining']==35
        assert first.setdefault((g,h,q,k,token),buttons[0])==buttons[0]
        keys.append(buttons)
    dump(dst/'menu_keys.gz',json.dumps(dict(prefix=logs,keys=keys),separators=(',',':')).encode())
    print('O/T inputs',logs)

if __name__=='__main__':
    example(Path(sys.argv[1]))
    schedules(Path(sys.argv[1]))
