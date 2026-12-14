"""Shadow veto on unchanged natural histories. Candidate generation sees only o and incumbent."""
from games import *
from collections import Counter
import csv
sys.path.insert(0,str(HERE.parent/'sol_root_cost'))
from attain import controls
from audit import apply, resource_margin, possible, BAG
from offline import obs


def batch(requests):
    if not requests:
        return []
    data=''.join(json.dumps(r)+'\n' for r in requests)
    raw=subprocess.check_output([BIN,'veto-check'],input=data,text=True)
    results=list(map(json.loads,raw.splitlines()))
    assert len(results)==len(requests)
    return results


def check_transition(o,cmd,nxt):
    post,h,d,l,z=apply(o,cmd)
    g=o['g']-d
    add=min(o['r']-o['g'],9-g if not l else int(d and g<3))
    assert nxt['rows'][add:]==post and nxt['g']==g+add and nxt['h']==h
    assert nxt['r']==o['r']-d and nxt['n']==o['n']+1
    assert all(a!=b for a,b in zip(nxt['rows'],nxt['rows'][1:nxt['g']]))
    assert all(a.bit_count()==9 for a in nxt['rows'][:nxt['g']])
    k=1+int(o['h'] is None and h is not None)
    assert nxt['q'][:-k]==o['q'][k:]
    mask=o['mask']
    for p in nxt['q'][-k:]:
        assert mask>>p&1
        mask=(mask^(1<<p)) or 127
    assert mask==nxt['mask']
    assert resource_margin(o)-z>=resource_margin(nxt)


def alternatives(o,inc):
    choices=[]
    for swap,p in enumerate((o['q'][0],o['h'])):
        for path in controls(o['rows'],BAG[p]).values():
            cmd=(['Hold'] if swap else [])+path
            post,h,d,l,z=apply(o,cmd)
            choices.append((-d,swap,len(cmd),cmd,(tuple(post),h)))
    post,h,*_=apply(o,inc)
    seen={(tuple(post),h)}
    keys=[]
    for *_,cmd,state in sorted(choices):
        if state not in seen:
            keys.append(cmd)
            seen.add(state)
    return keys


def verify_action(o,cmd,a,prove):
    if a['status']=='Skip':
        return
    post,h,d,l,z=apply(o,cmd)
    assert (a['post'],a['held'],a['d'],a['lines'],a['z'])==(post,h,d,l,z)
    assert a['nodes']<=50000
    if a['status']=='Unknown':
        assert a['nodes']==50000
    elif prove:
        child=dict(o,n=o['n']+1,h=h,rows=post,g=o['g']-d,q=o['q'][1:])
        can,_=possible(child,5,allowance=resource_margin(o)-z)
        assert can==(a['status']=='Open')


def historical():
    for r in map(json.loads,gzip.open(ROOT/'research/visible100_baseline/data/primary.jsonl.gz')):
        if r['scope']!='A':
            continue
        log=[]
        rem=100
        for n,t in enumerate(r['turns'][:162]):
            b=t['before']
            rows=[sum((x!='.')<<j for j,x in enumerate(row)) for row in b['board_bottom_up']]
            o=obs(n,rem,b['garbage'],rows,b['current_and_next_five'],b['hold'],bool(b['deadline'].strip()))
            assert o['mask']==b['bag_mask']
            log.append([o,resource_margin(o),t['inputs']])
            rem-=t['dug']
            if resource_margin(o)<0:
                break
        yield dict(seed=r['seed'],log=log)


def inputs(split):
    if split=='history':
        yield from historical()
    else:
        for i in range(1,N[split]+1):
            r=json.load(gzip.open(DATA/f'{split}{i:02}.json.gz'))
            assert r['seed']==(13972001000 if split=='dev' else 13972002000)+i
            yield r


def screen(r):
    log=r['log']
    for n,(o,s,cmd) in enumerate(log):
        assert n==o['n'] and s==resource_margin(o)
        if n+1<len(log):
            check_transition(o,cmd,log[n+1][0])
    checks={i:(v,k) for i,v,k in r.get('checks',[])}
    critical=[(o,cmd) for o,s,cmd in log if s<=2]
    answers=batch([dict(o=o,keys=[cmd] if cmd else []) for o,cmd in critical])
    events=[]
    for (o,cmd),a in zip(critical,answers,strict=True):
        assert a['s']==resource_margin(o)
        if 'checks' in r:
            assert checks[o['n']]==(a['state'],a['nodes'])
        event=dict(o=o,inc=cmd,check=a,replace=None)
        events.append(event)
        if a['state']=='Excluded':
            assert not possible(o,6)[0]
            if 'checks' in r:
                assert cmd is None and o['n']==r['locks']
            break
        if a['state']!='Open':
            assert not a['actions']
            continue
        inc=a['actions'][0]
        verify_action(o,cmd,inc,inc['status']=='Excluded')
        if inc['status']!='Excluded':
            continue
        t=time.process_time()
        keys=alternatives(o,cmd)
        event['bfs_cpu']=time.process_time()-t
        alt,=batch([dict(o=o,keys=keys)])
        event.update(keys=keys,alt=alt)
        for j,(k,v) in enumerate(zip(keys,alt['actions'],strict=True)):
            take=event['replace'] is None and v['status']=='Open'
            verify_action(o,k,v,take)
            if take:
                event['replace']=j
    return dict(seed=r['seed'],events=events)


def summarize(records):
    counts=Counter()
    table=[]
    for rec in records:
        events=rec['events']
        counts['sources']+=1
        entry=[]
        hits=[]
        for e in events:
            a=e['check']
            counts['state_'+a['state']]+=1
            counts['checks_ns']+=a['ns']
            if a['actions']:
                v=a['actions'][0]
                counts['inc_'+v['status']]+=1
                counts['inc_ns']+=v.get('ns',0)
            if 'keys' in e:
                hits.append(e['o']['n'])
                counts['extra_ns']+=e['alt']['ns']
                counts['bfs_ns']+=round(e['bfs_cpu']*1e9)
                for v in e['alt']['actions']:
                    counts['alt_'+v['status']]+=1
                if e['replace'] is not None:
                    counts['opportunity']+=1
                    entry.append(e['o']['n'])
        counts['hit_sources']+=bool(hits)
        counts['opportunity_sources']+=bool(entry)
        end=events[-1] if events else None
        table.append([rec['seed'],hits,entry,end['o']['n'] if end else None,end['check']['state'] if end else None])
    return dict(counts=counts,table=table)


def stable(x):
    if isinstance(x,dict):
        return {k:stable(v) for k,v in x.items() if k not in ('ns','bfs_cpu')}
    if isinstance(x,list):
        return list(map(stable,x))
    return x


if __name__=='__main__':
    assert __debug__
    split=sys.argv[1]
    records=[screen(r) for r in inputs(split)]
    assert len(records)==(8 if split=='history' else N[split])
    path=DATA/(split+'_screen.json.gz')
    summary=HERE/(split+'.json')
    if '--write' in sys.argv:
        write(path,records)
        summary.write_text(json.dumps(summarize(records),indent=2)+'\n')
    else:
        saved=json.load(gzip.open(path))
        assert stable(records)==stable(saved)
        assert summarize(saved)==json.loads(summary.read_text())
    print(summarize(records))
