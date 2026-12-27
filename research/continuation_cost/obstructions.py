"""Antichains of deadlines and independently checked finite obstructions."""
from rank import R,Path,sys,job,encode,rules,cap,check,table,subprocess,json
from boards import pool
from itertools import combinations
import csv

def upper(b,queries,sky):
    raw=subprocess.check_output([b/'outer']+(['sky']if sky else []),text=True,
                                input=encode([*list(rules())[162:],*queries]))
    return [list(map(int,v.split())) for v in raw.splitlines()]

def bounds(goals,H):
    return [max([0]+[n for n,r in goals if r<=j])for j in range(H+1)]

def antichain(z):
    goals=[tuple(map(int,s.split('/')))for s in z.split()]
    return sorted((n,r) for n,r in goals if not any(
        (n,r)!=(m,t) and m>=n and t-m<=r-n for m,t in goals))

def sharp(b,d):
    examples=[(2,0,32),(3,12,40),(4,24,48),(4,36,90)]
    cases=[];jobs=[];tests=[]
    for k,i,t in examples:
        tape=R.tape(i);o=tape[t]['observation']
        h,q,held,g,*c=job(o)
        assert o['hold'] and o['remaining']>=15 and g>=k
        if k==4:
            assert t%7==6 and len(pool(o))==1
            assert tape[t+1]['observation']['next'][4]==pool(o)
            q+=pool(o)
        goals=[(j,2*j-1)for j in range(1,k+1)]
        jobs.append((k,h,q,held,g,*c))
        tests.append((h,q,held,*c,*bounds(goals,7)))
        cases.append(dict(k=k,i=i,t=t,observation=o,holes=h,sources=q,goals=goals))
    raw=subprocess.check_output([b/'stair'],text=True,input=encode([*rules(),*jobs]))
    for z,line,loose,sky in zip(cases,raw.splitlines(),upper(b,tests,False),upper(b,tests,True),strict=True):
        assert not loose[0] and not sky[0]
        z.update(teleport_visits=loose[1],sky_visits=sky[1])
        yes,*paths=line.split(' | ')
        assert yes=='+' and len(paths)==z['k']
        cert=[]
        for j,path in enumerate(reversed(paths)):
            moves=path.split()
            (steps,g,h),=check([(z['observation'],z['sources'][6:],moves)])
            times=[t+1 for t,s in enumerate(steps) if s['digs']]
            assert [sum(t<=r for t in times)>=n for n,r in z['goals']]==[a!=j for a in range(z['k'])]
            cert.append(dict(omit=j+1,moves=moves,keys=[s['keys']for s in steps],digs=times))
        z['certificates']=cert
    (d/'sharp.json').write_text(json.dumps(cases,indent=1)+'\n')
    for z in cases:print('witness',z['i'],z['t'],[r['digs'] for r in z['certificates']])

def rolling(b,d):
    old=R.BASE/'data'
    obs=[[v['observation'] for v in R.tape(i)]for i in range(64)]
    lookup={(int(x['i']),int(x['t'])):x['result']for x in csv.DictReader((old/'defer.csv').open())if x['group']=='live'}
    items=[];jobs=[];idx=[];queries=[]
    for row in csv.DictReader((old/'joint.csv').open()):
        if row['group']!='live' or row['grade']!='0':continue
        i,t=int(row['i']),int(row['t'])
        goals=antichain(row['targets'])
        assert 2<=len(goals)<=3
        items.append(dict(i=i,t=t,common=lookup[i,t],targets=row['targets'],
                          maximal=' '.join(f'{n}/{r}' for n,r in goals),pairs='',full='',sky=''))
        o=obs[i][t]
        h,q,p,g,*c=job(o)
        for sub in [*combinations(goals,2)]+([goals] if len(goals)==3 else []):
            idx.append((len(items)-1,o,sub))
            jobs.append((*job(o),*bounds(sub,6)))
            queries.append((h,q,p,*c,*bounds(sub,7)))
    lines=subprocess.check_output([b/'joint'],text=True,input=encode([*rules(),*jobs])).splitlines()
    cert=[];todo=[];meta=[]
    for (j,o,sub),line,sky in zip(idx,lines,upper(b,queries,True),strict=True):
        status,*path=line.split()
        assert status in ('0','2') and int(status)//2<=sky[0]
        r=items[j]
        if len(sub)==2:r['pairs']+=status
        if len(sub)==3 or len(r['maximal'].split())==2:
            assert status=='0'
            r['full']=status
        r['sky']+=str(sky[0])
        if path:
            todo.append((o,'',path))
            meta.append([r['i'],r['t'],sub,path])
    for j in range(0,len(todo),128):
        for z,(steps,g,h) in enumerate(check(todo[j:j+128]),j):
            assert all(sum(a['digs']for a in steps[:r])>=n for n,r in meta[z][2])
            cert.append(meta[z]+[[s['keys']for s in steps]])
    triples=[r for r in items if r['pairs']=='222']
    print('irreducible triples',len(triples),[(r['i'],r['t'],r['common'],r['sky'])for r in triples])
    print('independent sky differences',sum(r['sky']!=(''.join(str(int(x)//2) for x in r['pairs'])+('0'if len(r['pairs'])==3 else ''))for r in items))
    assert len(cert)==len(todo) and len(items)==732 and len(triples)==5
    table(d/'conflicts.csv',items)
    R.write(d/'pairs.gz',cert)
if __name__=='__main__':
    b,d=map(Path,sys.argv[1:3])
    d.mkdir(parents=True,exist_ok=True)
    sharp(b,d)
    rolling(b,d)
