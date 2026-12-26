"""Recompute all public choices without future observations, then score both arms."""
from paired5 import *
from states import query as window_query
sys.path.insert(0,str(ROOT/"equal_time"))
from measure import estimate
from shape_trace import metrics
from audit import second_audit,TemporaryDirectory
import numpy as np

def score(src,build,dst):
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    assert len(seeds)==len(set(seeds))==64
    verification=json.loads(subprocess.check_output(['node',HERE/'blind_check.mjs',src,'pair']))
    games=[]
    with TemporaryDirectory(dir=build) as tmp:
        for i,seed in enumerate(seeds):
            *rows,end=[json.loads(r) for r in gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()]
            assert end['seed']==seed and end['source']=='reject' and end['strategy']=='wide' and end['bound'] is None
            choice,alt=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
            known=rows[:choice['t']+1] if choice else rows
            assert propose(history(known),build,True)==choice
            a=dict(trace=[[o['observation'],o['decision']['inputs']] for o in rows],
                   remaining=100-end['cleared'],status=end['status'],pieces=end['pieces'])
            b=a
            t=None
            if choice:
                t=choice['t']
                b=dict(alt,trace=a['trace'][:t]+alt['trace'])
                assert a['trace'][t][0]==b['trace'][t][0]
                x,y=[game['trace'][t+1][0] for game in (a,b)]
                for q,key in [(x,'base'),(y,'score')]:
                    g=q['garbage_rows']
                    h=(1023^q['rows'][g-1]).bit_length()-1
                    cap=q['rows'][g:]
                    while cap and not cap[-1]:cap.pop()
                    assert list(feature(tuple(cap),h))==choice[key]
                assert metrics(x)[0]-metrics(y)[0]==choice['saved']>=0
                assert metrics(x)[1]==metrics(y)[1] and x['rows']!=y['rows']
                assert window_query(x,5)[:3]==window_query(y,5)[:3]
                lo,hi=choice['before']
                v,w=choice['after']
                assert lo and subset(lo,hi) and subset(hi,v) and subset(v,w)
                assert C[envelope(v)][4]>C[envelope(hi)][4]>=3
                for name in ('locked','hold','garbage_rows','current','next','remaining'):
                    assert x[name]==y[name]
            r=dict(i=i,seed=seed,t=t,changed=int(bool(choice)),dig=choice['dig'] if choice else None,
                   saved=choice['saved'] if choice else 0)
            for name,g in [('wide',a),('sub',b)]:
                r[name+'_status']=g['status']
                r[name]=g['pieces'] if g['status']=='finish' else 241
                assert len(g['trace'])==g['pieces']
            for j in range(13):
                lock=t+1+j if choice else 0
                delta=digs(b,lock)-digs(a,lock)
                r[f'd{j}']=delta
                dc=None
                if lock<min(len(a['trace']),len(b['trace'])):
                    area=[metrics(g['trace'][lock][0])[1] for g in (a,b)]
                    assert (area[0]-area[1]-delta)%10==0
                    dc=(area[0]-area[1]-delta)//10
                r[f'c{j}']=dc
            games.append(r)
            # The parent second checker only needs the piece spawned by Hold.
            # On first use it is Next[0]. Queue consumption is checked by JS.
            pair=json.loads(json.dumps([a,b if choice else None]))
            for g in pair:
                if g:
                    for o,keys in g['trace']:
                        if keys[0]=='Hold' and o['hold'] is None:o['hold']=o['next'][0]
            dump(Path(tmp)/f'{i:02}.json.gz',json.dumps([[0,pair]]).encode())
        second=second_audit(src,Path(tmp))
        assert verification['locks']==second['second_locks'] and verification['shifts']==second['shifts']
    verification.update(second)
    table(dst/'games.csv',games)
    out=dict(verification=verification)
    for tag,sample in [('all',games),('changed',[r for r in games if r['changed']])]:
        group=out[tag]=dict(n=len(sample))
        if not sample:continue
        ids=[r['i'] for r in sample]
        def summarize(diffs):
            vals=np.array(diffs)
            return dict(**estimate(ids,vals),negative_zero_positive=[int(np.sum(np.sign(vals)==s)) for s in (-1,0,1)])
        for j in range(13):
            group[f'd{j}']=summarize([r[f'd{j}'] for r in sample])
            c=[r[f'c{j}'] for r in sample]
            if None not in c:group[f'c{j}']=summarize(c)
        group['pieces']=summarize([r['sub']-r['wide'] for r in sample])
        for name in ('sub','wide'):
            values=np.array([r[name] for r in sample])
            group[name]=dict(mean=float(values.mean()),median=float(np.median(values)),best=int(values.min()),
                outcomes=Counter(r[name+'_status'] for r in sample),
                hits={k:int(np.sum(values<=k)) for k in (175,170,165,159,156)})
    out['zero_upper_one_sided_95']=1-0.05**(1/len(games))
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    for k in ['n','wide','sub','pieces','d12','c4']:print(k,out['all'].get(k))
    print(verification)
if __name__=='__main__':score(*map(Path,sys.argv[1:]))
