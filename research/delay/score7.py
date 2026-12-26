"""Recalculate the decisions with forward movement and only public prefixes."""
from trial7 import *
sys.path.insert(0,str(ROOT/"equal_time"))
from measure import estimate
from shape_trace import metrics
from audit import second_audit,TemporaryDirectory
import numpy as np

def progress(g,k):
    return 100-(g['trace'][k][0]['remaining'] if k<len(g['trace']) else g['remaining'])

def score(src,build,dst):
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    assert len(seeds)==len(set(seeds))
    verification=json.loads(subprocess.check_output(['node',HERE/'audit7.mjs',src,'pair']))
    names=['wide','single','guard']
    def one(i):
        *rows,end=[json.loads(r) for r in gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()]
        assert end['seed']==seeds[i] and end['source']=='reject' and end['strategy']=='wide' and end['bound'] is None
        ev=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        c=ev and ev['first']
        t=c['t'] if c else 0
        known=rows[:t+1] if c else rows
        assert first([dict(observation=r['observation'],decision=r['decision']) for r in known],build,True)==c
        a=dict(trace=[[o['observation'],o['decision']['inputs']] for o in rows],
               remaining=100-end['cleared'],status=end['status'],pieces=end['pieces'])
        b=h=a
        if c:
            def extend(k):
                return dict(ev[k],trace=a['trace'][:t]+ev[k]['trace'])
            b=extend('single')
            h=extend('kept') if ev['kept'] else b
            root=a['trace'][t][0]
            assert request(root,rows[t]['decision'])[5]==c['mask']
            for j,(d,m) in enumerate(ev['logs'],1):
                o=h['trace'][t+j][0]
                assert guard(c,root,o,d,build,True)==m
            last=t+1+len(ev['logs'])
            assert progress(h,last)-progress(h,t)==5 and progress(h,last-1)-progress(h,t)==4
        r=dict(i=i,seed=seeds[i],changed=int(bool(c)),t=t if c else None,
               origin=c and c['origin'],before=c and c['before'],mask=c and c['mask'],
               extra=sum(m['changed'] for _,m in ev['logs']) if ev else 0)
        for name,g in zip(names,(a,b,h)):
            r[name+'_status']=g['status']
            r[name]=g['pieces'] if g['status']=='finish' else 241
            assert len(g['trace'])==g['pieces']
            if c:
                old=progress(g,t+c['limit'])-progress(g,c['origin'])>=5
                new=progress(g,t+7)-progress(g,t)>=5
                if g is a:assert not old
                if g is h:assert old and new
                outcomes=[int(old),int(new),int(old and new)]
            else:outcomes=[None]*3
            for k,x in zip(['old','new','both'],outcomes):r[name+'_'+k]=x
            for j in range(1,13):
                r[name+f'_d{j}']=progress(g,t+j)-progress(g,t)
                r[name+f'_buried{j}']=metrics(g['trace'][t+j][0])[0] if t+j<len(g['trace']) else None
        pair=json.loads(json.dumps([a,b if c else None,h if ev and ev['kept'] else None]))
        for g in pair:
            if g:
                for o,keys in g['trace']:
                    if keys[0]=='Hold' and o['hold'] is None:o['hold']=o['next'][0]
        dump(Path(tmp)/f'{i:02}.json.gz',json.dumps([[0,pair]]).encode())
        return r

    with TemporaryDirectory(dir=build) as tmp:
        with ThreadPoolExecutor(4) as pool:games=list(pool.map(one,range(len(seeds))))
        second=second_audit(src,Path(tmp))
        assert verification['locks']==second['second_locks'] and verification['shifts']==second['shifts']
    verification.update(second)
    dst.mkdir(parents=True,exist_ok=True)
    table(dst/'games.csv',games)
    out=dict(verification=verification,extra=Counter(r['extra'] for r in games if r['changed']))
    for tag,sample in [('all',games),('changed',[r for r in games if r['changed']])]:
        group=out[tag]=dict(n=len(sample))
        if not sample:continue
        ids=[r['i'] for r in sample]
        for name in names:
            values=np.array([r[name] for r in sample])
            group[name]=dict(mean=float(values.mean()),median=float(np.median(values)),best=int(values.min()),
                outcomes=Counter(r[name+'_status'] for r in sample),
                hits={k:int(np.sum(values<=k)) for k in (175,170,165,159,156)},
                conversions={k:sum(r[name+'_'+k] or 0 for r in sample) for k in ('old','new','both')})
        for x,y in (('guard','wide'),('single','wide'),('guard','single')):
            pair=group[x+'-'+y]={}
            for k in ['']+[f'_{a}{j}' for a in ('d','buried') for j in range(1,13)]:
                if any(r[x+k]==None or r[y+k]==None for r in sample):continue
                v=np.array([r[x+k]-r[y+k] for r in sample])
                z=estimate(ids,v)
                pair[k[1:] or 'pieces']=dict(mean=z['mean'],ci=z['ci'],
                        signs=[int(np.sum(np.sign(v)==s)) for s in (-1,0,1)])
    out['zero_upper_one_sided_95']=1-0.05**(1/len(games))
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(verification,out['extra'])
    for k,p in out['all'].items():print(k,p if '-' not in k else [p[z] for z in ('d7','d12','pieces')])
if __name__=='__main__':score(*map(Path,sys.argv[1:]))
