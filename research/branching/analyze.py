"""Opening-level comparisons and diagnostics. Conditional worlds stay grouped."""
import argparse,csv,gzip,json,subprocess,tempfile
from pathlib import Path
from zipfile import ZipFile
from functools import reduce
from operator import or_
from io import StringIO
import numpy as np
from scipy.stats import binomtest
from draw import HERE,ARMS,N,name,jobs
from study import PIECES
from rule import proposal

def write(path,rows):
    with path.open('w') as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def interval(x):
    x=np.asarray(x,float)
    boot=np.random.default_rng(15608).choice(x,(10000,len(x)),replace=True).mean(axis=1)
    return [float(x.mean()),*np.quantile(boot,[.025,.975]).tolist()]

def compare(a,b):
    a,b=np.asarray(a,float),np.asarray(b,float)
    w,l=int(sum(b>a)),int(sum(b<a))
    return dict(n=len(a),wide=float(a.mean()),branch=float(b.mean()),diff=interval(b-a),
                higher=w,lower=l,equal=len(a)-w-l,sign_p=float(binomtest(w,w+l).pvalue) if w+l else 1.)

def options(v):
    m=v['moves']
    n=v['valid'].bit_count()
    fixed,live,leak=[max(k[j].bit_count() for k in m) for j in (6,7,8)]
    oracle=reduce(or_,[k[8] for k in m]).bit_count()
    ref=next(k[7].bit_count() for k in m if k[-1])
    assert ref<=live<=leak<=oracle<=n and fixed<=live
    return dict(n=n,fixed=fixed/n,live=live/n,leak=leak/n,oracle=oracle/n,ref=ref/n)

def pilot(folder):
    cases=[json.loads(line) for line in gzip.open(folder/'pilot.jsonl.gz')]
    measures=[]
    cases2=[]
    for c in cases:
        for t,v in c['scans']:
            row=options(v)
            measures.append(dict(i=c['i'],t=t,**row,matched=v['matched'],us=v['us'],nodes=v['nodes']))
        if 'grid' in c: cases2.append(c)
    write(folder/'opportunities.csv',measures)
    d=sorted({r['n'] for r in measures})
    def sample(rows):
        a={k:np.array([r[k] for r in rows]) for k in ('fixed','live','leak','oracle','ref')}
        out=dict(eligible=len(rows),values={k:float(v.mean()) for k,v in a.items()})
        for k,j in (('live','fixed'),('leak','live'),('oracle','leak'),('live','ref')):
            out[f'{k}_beats_{j}']=int(sum(a[k]>a[j]))
        out['solvable']=int(sum(a['live']>0))
        out['wide_direct']=sum(r['matched'] for r in rows)
        return out
    out={'all':sample(measures),'by_worlds':{k:sample([r for r in measures if r['n']==k]) for k in d}}
    data=np.array([[[[r[1] for r in side] for side in pair] for pair in c['grid']] for c in cases2])
    assert data.shape==(33,4,2,20)
    out['one_action']={}
    for t in (6,8,10,15,20):
        m=data[:,:,:,t-1]
        a,b=m.mean(axis=1).T
        out['one_action'][t]=compare(a,b)
        if t==8:out['one_action']['ge6']=(m>=6).sum(axis=(0,1)).tolist()
    return out

def load(folder):
    with ZipFile(folder/'games.zip') as z:
        for i,arm in jobs():
            f=name(i,arm)
            *g,end=[json.loads(l) for l in gzip.decompress(z.read(f)).splitlines()]
            if end['status']=='no_move':g.pop()
            notes=json.loads(gzip.decompress(z.read('path-'+f)))
            assert len(notes)==len(g)==end['pieces']
            yield g,end,notes

def combo(data,folder,binary):
    if binary:
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'combo.jsonl'
            with src.open('w') as f:
                for g,end,_ in data:
                    turns=[dict(obs=t['observation'],ms=0,
                          play=[t['decision'][k] for k in ('piece','row','column','rotation')],
                          swap=t['decision']['inputs'][0]=='Hold') for t in g]
                    print(json.dumps(dict(group='sim-'+end['strategy'],startup=0,end=len(g),turns=turns)),file=f)
            raw=subprocess.check_output([binary,src,'156,finish','combo','2','8192','14'])
        out=folder/'proof.csv'
        if not out.exists():out.write_bytes(raw)
        def stable(data):
            return [{k:v for k,v in r.items() if k not in ('us','peak_us')}
                    for r in csv.DictReader(StringIO(data.decode()))]
        assert stable(raw)==stable(out.read_bytes())
    proof=list(csv.DictReader((folder/'proof.csv').open()))
    assert len(proof)==4*N
    for j,(g,end,_) in enumerate(data):
        a,b=proof[2*j:2*j+2]
        assert int(a['id'])==j and int(a['target'])==156
        if end['status']=='finish': assert int(b['new'])==len(g)
    return proof[::2]

def windows(data,cuts,arm,charged):
    out=[]
    for group in range(0,N,4):
        left=180.0
        starts=full=success=0
        for i in range(group,group+4):
            if left<10+100/3.7:break
            j=2*i+ARMS.index(arm)
            g,end,notes=data[j]
            left-=10
            starts+=1
            full+=int(left>=156/3.7)
            if charged: left-=float(cuts[j]['us'])/1e6
            d=int(cuts[j]['new'])
            for t in range(d):
                left-=1/3.7
                if charged:
                    left-=max(0,(g[t]['wall_us']+notes[t][5])/1e6-.100)
            if left<0:
                left=0
                break
            if d==len(g) and end['status']=='finish' and len(g)<=156:
                success=1
                break
        out.append(dict(arm=arm,charged=charged,group=group//4,starts=starts,full_at_entry=full,
                        seconds=round(180-left,6),hit=success))
    return out

def completed(row):
    g,end,_=row
    return [100-t['observation']['remaining'] for t in g]+[end['cleared']]

def prefixes(g):
    return np.concatenate(([0],np.cumsum([x['decision']['piece']!='O' for x in g])))

def fixed(row,t):
    g,end,_=row
    prog=completed(row)
    non_o=prefixes(g)
    # Event-time readouts. Every analyzed pair must have these observations.
    assert len(g)>t+20 and prog[-1]>=prog[t]+12
    ds=lambda k: prog[t+k]-prog[t]
    result={}
    for k in (6,8,10,12,15,20):
        result[f'dig{k}']=ds(k)
        result[f'prep{k}']=int(non_o[t+k]-non_o[t]-ds(k))
    result['hit8']=int(ds(8)>=6)
    result['hit20']=int(ds(20)>=13)
    for k in (6,7,8,9,10,12):
        i=prog.index(prog[t]+k)
        result[f'cost{k}']=i-t
        result[f'nonO{k}']=int(non_o[i]-non_o[t]-k)
        if k==6:
            o=g[i]['observation']
            a=o['garbage_rows']
            cap=o['rows'][a:]
            hole=1023^o['rows'][a-1]
            result['sealed']=int(bool(cap[0]&hole))
            result['mass']=sum(r.bit_count() for r in cap)
            result['height']=max((i+1 for i,r in enumerate(cap) if r),default=0)
            sky=0
            voids=0
            for r in cap[::-1]:
                sky|=r
                voids+=(sky^r).bit_count()
            result['voids']=voids
    result['next2']=result['cost8']-result['cost6']
    result['next6']=result['cost12']-result['cost6']
    result['piece_score']=len(g) if end['status']=='finish' else 241
    return result

def pairs(data,events,proof,folder):
    records=[]
    cdf=[]
    for i,log in enumerate(events):
        a,b=data[2*i:2*i+2]
        g,u=a[0],b[0]
        chosen=next(((t,v,act) for t,v,act in log['events'] if act),None)
        assert a[1]['seed']==b[1]['seed']
        t=next((n for n,(x,y) in enumerate(zip(g,u)) if x['decision']!=y['decision']),None)
        if chosen is None:
            assert t is None and len(g)==len(u)
            continue
        assert t==chosen[0] and g[t]['observation']==u[t]['observation']
        v=chosen[1]
        m=proposal(v)
        assert m[:4]==chosen[2]
        x=options(v)
        # Read revealed pieces only for retrospective certificate checks.
        first,second=[PIECES.index(u[t+j]['observation']['next'][-1]) for j in (1,2)]
        bit=1<<(7*first+second)
        assert v['valid']&bit
        w,z=[fixed(d,t) for d in (a,b)]
        second_event=next(r for r in log['events'] if r[0]==t+1)
        support=0
        if second_event[2]:
            support=next(r[7] for r in second_event[1]['moves'] if r[:4]==second_event[2])
        mask=127<<(7*first)
        assert support.bit_count()==(m[7]&mask).bit_count()
        certified=int(bool(support&bit))
        assert not certified or z['hit8']
        r=dict(i=i,t=t,prior_g=g[t]['observation']['garbage_rows'],before_stop=int(t<int(proof[2*i]['new'])),
               **x,certified=certified)
        for k in w:
            r['w_'+k]=w[k]
            r['b_'+k]=z[k]
        records.append(r)
        for n in range(1,31):
            cdf.append([i,n,*[completed(d)[t+n]-completed(d)[t] for d in (a,b)]])
    write(folder/'interventions.csv',records)
    with (folder/'horizon.csv').open('w') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(('i','offset','wide','branch'))
        writer.writerows(cdf)
    def counts(rows):
        def diff(k):
            return compare([r['w_'+k] for r in rows],[r['b_'+k] for r in rows])
        return dict(n=len(rows),expected=sum(r['live'] for r in rows),certified=sum(r['certified'] for r in rows),
                    mean_wide_coverage=np.mean([r['ref'] for r in rows]),
                    metrics={k[2:]:diff(k[2:]) for k in rows[0] if k.startswith('w_')})
    out={'changed':counts(records),'before_stop':sum(r['before_stop'] for r in records)}
    for split,group in [('certified',[r for r in records if r['certified']]),
                        ('not_certified',[r for r in records if not r['certified']]),
                        ('seventh_visible',[r for r in records if r['prior_g']>=7])]:
        if group:out[split]=counts(group)
    return out

def load_events(folder,raw):
    path=folder/'decisions.jsonl.gz'
    if raw:
        events=[json.loads((raw/f'{i:03}.json').read_bytes()) for i in range(N)]
        path.write_bytes(gzip.compress(b''.join(json.dumps(r,separators=(',',':')).encode()+b'\n'
                                             for r in events),mtime=0))
    records=[json.loads(s) for s in gzip.open(path)]
    assert len(records)==N
    return records

def compare_streams(g,k):
    def extract(turns):
        q,h={},{}
        for t,r in enumerate(turns):
            o=r['observation']
            assert t==o['locked']
            for n,x in enumerate([o['current'],*o['next']],t+int(o['hold'] is not None)):
                assert q.setdefault(n,x)==x
            for i,x in enumerate(reversed(o['rows'][:o['garbage_rows']]),100-o['remaining']):
                assert h.setdefault(i,x)==x
        assert len(h)==100
        return q,h
    q,h=extract(g)
    u,v=extract(k)
    assert h==v and all(q[i]==u[i] for i in q.keys()&u.keys())

def quant(values):
    return dict(zip(('p50','p95','p99','max'),np.percentile(values,[50,95,99,100]).tolist()))

def full(data,proof,folder):
    for i in range(N): compare_streams(data[2*i][0],data[2*i+1][0])
    rows=[]
    for j,((g,e,notes),cut) in enumerate(zip(data,proof,strict=True)):
        assert not any(isinstance(z,dict) for z in notes)
        score=e['pieces'] if e['status']=='finish' else 241
        prog=completed((g,e,notes))
        rows.append(dict(i=j//2,arm=e['strategy'],status=e['status'],score=score,
                         dig156=prog[min(len(g),156)],prep=len(g)-sum(t['decision']['piece']=='O' for t in g)-e['cleared'],
                         stop=int(cut['new']),wall_s=sum(t['wall_us'] for t in g)/1e6,
                         **{f'le{k}':int(score<=k) for k in (156,159,165,170,175)},
                         ge90=int(prog[min(len(g),156)]>=90)))
    write(folder/'paired.csv',rows)
    out={k:compare([r[k] for r in rows[::2]],[r[k] for r in rows[1::2]])
         for k in ('score','dig156','prep','stop','wall_s','le156','le159','le165','le170','le175','ge90')}
    sessions=[]
    for arm in ARMS:
        a=[r for r in rows if r['arm']==arm]
        times=[r['wall_us']/1000 for g,e,_ in data if e['strategy']==arm for r in g]
        out[arm]=dict(n=len(a),finished=sum(r['status']=='finish' for r in a),
                      median=float(np.median([r['score'] for r in a])),best=min(r['score'] for r in a),
                      latency_ms=quant(times),over250=sum(ms>250 for ms in times),
                      **{k:sum(r[k] for r in a) for k in ('le156','le159','le165','le170','le175','ge90')})
        for charged in (False,True):
            z=windows(data,proof,arm,charged)
            sessions.extend(z)
            out[arm]['charged' if charged else 'sessions']={k:sum(r[k] for r in z)
                                                            for k in ('starts','full_at_entry','hit')}
    write(folder/'sessions.csv',sessions)
    out['zero_hit_95_upper']={str(n):1-.05**(1/n) for n in (N,N//4)}
    return out

if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('--raw',type=Path)
    p.add_argument('--combo',type=Path)
    p.add_argument('--pilot',action='store_true')
    a=p.parse_args()
    if a.pilot:
        stats=pilot(a.folder)
    else:
        data=list(load(a.folder))
        logs=load_events(a.folder,a.raw)
        proofs=combo(data,a.folder,a.combo)
        stats=pairs(data,logs,proofs,a.folder)
        stats['full']=full(data,proofs,a.folder)
        stats['solver_us']=quant([v['us'] for log in logs for _,v,_ in log['events']])
        stats['policy_us']=quant([v for log in logs for v in log['costs'].values()])
    (a.folder/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
