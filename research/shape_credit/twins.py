"""Public decision and verification. No realized suffix enters discovery."""
from offer import *
from itertools import permutations
from copy import deepcopy

def signature(a):
    c=a['cap']
    return (a['cost'],tuple(x.bit_count()for x in c),tuple(c[:1]))

def relevant(b,rows):
    for z in read(b,rows,'area'):
        baseline,*options=z['opts']
        n=Counter(map(signature,options))
        options=[x for x in options if n[signature(x)]>1]
        if options:
            z.update(wide=baseline,opts=options)
            yield z

def pairs(z):
    for a,b in permutations(z['opts'],2):
        if signature(a)!=signature(b) or a['cap']==b['cap']:continue
        if b['mask']&~a['mask'] or a['mask']==b['mask']:continue
        if not a['exact'] or a['exact'].keys()!=b['exact'].keys():continue
        if any(b['exact'][k]&~m for k,m in a['exact'].items()):continue
        yield (-(a['mask']^b['mask']).bit_count(),-len(a['exact']),a['m'],b['m']),a,b

def untimed(z):
    for a in z['opts']:a.pop('us',None)
    return z

def inspect(b,rows):
    menus=list(relevant(b,rows))
    submit(b,menus)
    timings=[];candidates=[]
    for z in menus:
        timings.append([z['t'],len(z['opts']),sum(a['us'] for a in z['opts'])])
        choices=sorted(pairs(z),key=lambda w:w[0])
        candidates.append(untimed(z))
        for _,a,v in choices:
            # Reject any unresolved mobility gap in either response table.
            h=dict(z,opts=deepcopy([a,v]))
            hi=untimed(submit(b,[h],['proof','upper'])[0])
            if any(x['exact']!=y['exact'] for x,y in zip(hi['opts'],[a,v])):continue
            w=untimed(submit(b,[dict(z,opts=deepcopy([a,v]))],['proof'])[0])
            assert [x['exact']for x in w['opts']]==[a['exact'],v['exact']]
            return w,candidates,timings
    return None,candidates,timings

def proof(b,s,d,n):
    def one(i):
        rows=tape(s,i)
        w,allrows,ts=inspect(b,rows)
        if w:
            t=w['t']
            assert inspect(b,rows[t:t+1])[0]==w
        return w,allrows,ts
    with ThreadPoolExecutor(4)as ex:out=list(ex.map(one,range(n)))
    cases=[v[0]for v in out]
    R.write(d/'tested.gz',[v[1]for v in out])
    R.write(d/'windows.gz',cases)
    table(d/'timing.csv',[dict(i=i,t=t,n=m,us=u)for i,v in enumerate(out) for t,m,u in v[2]])
    certify(s,d,cases)
    return cases

def mass(c):return sum(x.bit_count() for x in c)

def certify(s,d,cases):
    jobs=[];idx=[];proofs=[]
    for i,z in enumerate(cases):
        if not z:continue
        o=tape(s,i)[z['t']]['observation']
        a,v=z['opts']
        assert list(pairs(z)) and a['mask']&~v['mask'] and z['mask']==sum(1<<PIECES.index(p)for p in pool(o))
        for j,x in enumerate([a,v]):
            assert x['g']==z['wide']['g'] and x['cost']<=z['wide']['cost'] and mass(x['cap'])==mass(z['wide']['cap'])
            assert x['m']!=z['wide']['m'] and x['m'].split(',')[0]==z['wide']['m'].split(',')[0]
            bits=0
            for key,m in x['exact'].items():
                code,*path=key.split()
                known=[x['m'],*path]
                jobs.append((o,'',known));idx.append((i,j,key,''))
                wins=x.get('witness',{}).get(key,{})
                assert m==sum(1<<PIECES.index(p)for p in wins) and not m&~z['mask']
                bits|=m
                for p,tail in wins.items():
                    jobs.append((o,p,known+tail));idx.append((i,j,key,p))
            assert x['mask']==bits
    first={}
    for k in range(0,len(jobs),160):
        part=jobs[k:k+160]
        for (i,j,key,p),(o,e,path),(steps,g,held) in zip(idx[k:k+160],part,check(part),strict=True):
            z=cases[i];a=z['opts'][j]
            assert len(steps)==len(path)==(7 if p else 4)
            assert steps[0]['cap']==a['cap'] and steps[0]['digs']==z['dig']
            assert first.setdefault((i,j),steps[0]['keys'])==steps[0]['keys']
            c=mass(a['cap'])
            for t in range(1,len(steps),3):
                code=0;before=c;digs=0
                for step in steps[t:t+3]:
                    d0=step['digs'];digs+=d0
                    after=mass(step['cap']);loss=before+4-d0-after
                    assert loss in (0,10)
                    code=32*code+4*PIECES.index(step['piece'])+2*d0+loss//10
                    before=after
                assert before==c and digs==2
                if t==1:assert code==int(key.split()[0])
            proofs.append([i,j,key,p,[step['keys']for step in steps]])
    for i,z in enumerate(cases):
        if z:z['plans']=[[first[i,j]]for j in range(2)]
    R.write(d/'keys.gz',proofs)
    R.write(d/'chosen.gz',cases)
    print('pairs, certificates, locks',sum(bool(z)for z in cases),len(proofs),sum(len(z[-1])for z in proofs),flush=True)

if __name__=='__main__':
    b,d=map(Path,sys.argv[1:3])
    d.mkdir(parents=True,exist_ok=True)
    proof(b,PRE/'blind',d,64)
