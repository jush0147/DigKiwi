"""Trajectory diagnostics. Run from repo root with -B, assertions enabled."""
import csv,gzip,json,sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from analyze import check_log,controls,public,stable,read,rerun,best,common,score
assert __debug__

def load(root,name):
    meta=json.loads((root/(name+'.json')).read_text())
    h,*ts,end=map(json.loads,gzip.open(root/(name+'.gz')))
    assert meta['status']==0 and h['seed']==meta['args'][0]
    assert h['source']=='uniform' and h['cache']=='on' and h['limit'] is None
    assert h['panel']==meta['args'][4] and end['status']=='finish' and end['cleared']==100
    if len(meta['args'])>5:assert h['linear']==meta['args'][5]
    if not h['audit']:
        assert len(ts)==end['pieces']
        check_log(ts,None,h['panel']=='margin')
    return meta,ts,end

def probes(root):
    summed=[0.,0.]
    for i in range(2):
        h,ref,finish=read(here.parent/'data',i,'full','j')
        sample=[t for t in ref if t['turn'] in range(0,151,30)]+[next(t for t in ref if t['remaining']==t['g'])]
        cpus=[0.,0.]
        for k,c in enumerate(('ALLAV','LAALV')[i]):
            meta,ts,end=load(root,f'p{i}-{k}')
            assert meta['args']==[h['seed'],'uniform','probe','on','margin',dict(A='baseline',L='linear',V='check')[c]]
            assert end['pieces']==finish['pieces'] and list(map(stable,ts))==list(map(stable,sample))
            if c!='V':cpus[int(c=='L')]+=meta['cpu']
        summed=[a+b for a,b in zip(summed,cpus)]
        print('probes',i,[t['turn'] for t in sample],cpus,1-cpus[1]/cpus[0])
    print('total',summed,1-summed[1]/summed[0])

if __name__=='__main__':
    probes(Path(sys.argv[1]))

def trajectory(ts):
    h=0x6c62272e07bb014262b821756295c58d
    for t in ts:
        c,i,j,r,hold,value=t['selected']
        keys=t['path'][:-1]+(', ' if t['path']!='[]' else '')+'HD]'
        s=f"{t['turn']}:{'IOTSZJL'.index(c)}:{i}:{j}:{r}:{int(hold)}:{value}:{keys};"
        for b in s.encode():h=(h^b)*0x0000000001000000000000000000013B%(1<<128)
    return f'{h:032x}'

def bound(t):
    n=t['turn']
    b=161-n
    known=([t['hold']] if t['hold'] else [])+[t['cur']]+t['q']
    mask=t['mask']
    extra=max(0,b+1-len(known))
    unavoidable=known[:b+1].count('O')+int(bool(mask&2) and extra>=mask.bit_count())+max(0,extra-mask.bit_count())//7
    return min(b,b+1-unavoidable)

def stress(root):
    neon={r['arm']:r for r in csv.DictReader((here/'neon.csv').open())}
    neon161={r['arm']:r for r in csv.DictReader((here/'neon161.csv').open())}
    u,m,b,l=[load(root,k) for k in ('u','m','baseline','linear')]
    for a in [b,l]:
        assert list(map(stable,a[1]))==list(map(stable,m[1]))
    assert b[0]['sha256']==l[0]['sha256'] and b[0]['args'][-1]=='baseline' and l[0]['args'][-1]=='linear'
    print('full J1 linear saving',1-l[0]['cpu']/b[0]['cpu'])
    for j,(meta,ts,end) in enumerate([u,m,b,l]):
        assert meta['args'][0]=='2026160003'
        cutoff=next(x['turn'] for x in ts if bound(x)<x['remaining'])
        digest=trajectory(ts)
        ref=neon['A1_R'+str(min(j,1))]
        print(meta['name'],len(ts),meta['cpu'],'stop',cutoff,'digest',digest,'matches Neon',digest==ref['traj_hash128'])
        prefix=ts[:cutoff]
        print('prefix',trajectory(prefix),'matches Neon',trajectory(prefix)==neon161[ref['arm']]['traj_hash128'],
            'cells',sum(len(r['scores']) for t in prefix for r in t['panel'][0]),
            'stage us',sum(v[1] for t in prefix for v in t['profile']['stages']))
        assert all(best(rows)['root']==chosen for rows,chosen in [t['panel'] for t in ts] if rows)
    changes=[]
    for x,y in zip(u[1],m[1]):
        assert public(x)==public(y)
        common(x,y)
        assert rerun(x['panel'][0],True)==y['panel'][0]
        if controls(x)!=controls(y):
            print('first divergence',x['turn'],controls(x),controls(y),'remaining',x['remaining'],'upper',bound(x))
            break
    for t in u[1]:
        rows=t['panel'][0]
        if not rows:continue
        short=rerun(rows,True)
        r=best(rows)
        if r['root']!=best(short)['root']:
            changes.append(t['turn'])
            for v,s in zip(rows,short):
                if v['root'] in [r['root'],best(short)['root']]:
                    print('changed',t['turn'],v['root'],v['action'],'scores',[score(v['scores'][:n]) for n in (4,8,16)],'evaluated',len(s['scores']))
    print('U path M changes',changes)

def pair_rows(rows):
    if not rows:return []
    gap=[max(min(x-y for x,y in zip(r['scores'][:2],s['scores'][:2])) for s in rows) for r in rows]
    live=[r for r,d in zip(rows,gap) if d<=240]
    if len(live)==1:
        a,b=live[0]['scores'][:2]
        div=lambda x,n: (-1 if x<0 else 1)*(abs(x)//n)
        rem=[dict(live[0],scores=[a,b],ranking=div(3*div(a+b,2)+max(a,b),4),dropped=False)]
    else:rem=rerun(live,True)
    worst=max(r['ranking'] for r in rem if not r['dropped'])
    it=iter(rem)
    return [next(it) if d<=240 else dict(r,dropped=True,scores=r['scores'][:2],ranking=worst+2400000+min(d,99999))
            for d,r in zip(gap,rows)]

def seed(i):
    import hashlib
    return str(int.from_bytes(hashlib.sha256(f'DigKiwi/J2/paired/1/{i}'.encode()).digest()[:8],'big'))

def paired(root):
    results=[]
    for i in (0,1):
        logs=[]
        for mode in ('margin','pair'):
            p=root/f'{mode}{i}'
            job=json.loads(p.with_suffix('.json').read_text())
            assert job['status']==0 and job['args']==[seed(i),'uniform','161','on',mode,'baseline']
            h,*ts,end=map(json.loads,gzip.open(p.with_suffix('.gz')))
            assert h['panel']==mode and h['source']=='uniform' and h['seed']==seed(i) and h['limit']==161 and h['cache']=='on'
            assert end['status'] in ('excluded','finish','topout')
            stop=ts.pop()['stop'] if end['status']=='excluded' else None
            assert end['pieces']==len(ts)
            if stop: assert stop['remaining']==100-end['cleared']
            if end['status']=='finish': assert end['cleared']==100
            check_log([dict(t,panel=[[],None]) for t in ts]+([stop] if stop else []),161,True)
            for t in ts:
                rows,chosen=t['panel']
                if not rows:continue
                assert len({v['root'] for v in rows})==len(rows)
                assert (pair_rows(rows) if mode=='pair' else rerun(rows,True))==rows
                assert best(rows)['root']==chosen and best(rows)['action']==t['selected'][:5]
            results.append(dict(i=i,mode=mode,locks=len(ts),dug=end['cleared'],status=end['status'],cpu=job['cpu'],
                cells=sum(len(v['scores']) for t in ts for v in t['panel'][0]),nodes=sum(t['nodes'] for t in ts),
                digest=trajectory(ts)))
            logs.append((ts,stop))
        for x,y in zip(logs[0][0],logs[1][0]):
            assert public(x)==public(y)
            # New schedule may retain a row M removed, so compare only their intersection.
            for a,b in zip(x['panel'][0],y['panel'][0],strict=True):
                n=min(len(a['scores']),len(b['scores']))
                assert all(a[k]==b[k] for k in ('root','action','stage1')) and a['scores'][:n]==b['scores'][:n]
            if controls(x)!=controls(y):
                print('diverged',i,x['turn'],controls(x),controls(y))
                break
        else:
            assert len(logs[0][0])==len(logs[1][0]) and logs[0][1]==logs[1][1]
            print('identical actions',i,len(logs[0][0]))
    for r in results:print(r)
    for field in ['cells','nodes','cpu']:
        a,b=[sum(r[field] for r in results[i::2]) for i in range(2)]
        print(field,a,b,1-b/a)

if __name__=='__main__' and len(sys.argv)>2:
    for op in sys.argv[2:]:
        dict(stress=stress,paired=paired)[op](Path(sys.argv[1]))
