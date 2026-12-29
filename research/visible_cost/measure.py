"""Paired analysis. No game generation and no strategy selection."""
import csv,sys,subprocess,json,gzip
from tempfile import TemporaryDirectory
from pathlib import Path
from collections import Counter
import numpy as np
from run_panel import HERE,s,read,save,window,N
from shifted import audit

# Exact 1/420 lock units, divisible by all pool sizes.
U=420
terms=['physical','supply','information','selection','surprise']
other=['expert_selection','expert_safe','safe','offered','positive','eligible','expert_eligible',
       'moves','clipped_posts','posts','clipped_root','questions','steps']

def event(record):
    v=record['v']
    n=len(v['pool'])
    scale=U//n
    assert n*scale==U and record['x'] in v['pool']
    c=np.array([a[1:]for a in v['costs']],dtype=np.int64)
    before=c[:,0]
    post=c[:,1:]
    assert post.shape[1]==n
    w=v['indices'][0]
    assert w>=0 and np.all(post>=before[:,None]) and before.min()>=v['root']
    m=post.sum(axis=1)*scale
    C=int(before.min())*U
    col=int(post.min(axis=0).sum())*scale
    actual=int(post[w,v['pool'].index(record['x'])])
    a=[C-v['root']*U,col-C,int(m.min())-col,int(m[w]-m.min()),actual*U-int(m[w])]
    assert min(a[:4])>=0 and sum(a)==(actual-v['root'])*U
    experts={k for k in v['indices'] if k>=0}
    ceiling=np.array([6+record['count']-int(z[0].endswith('/-1'))for z in v['costs']])
    assert np.all(post<=ceiling[:,None])
    safe=np.flatnonzero((post<=post[w]).all(1)&(post<ceiling[:,None]).all(1)&(m<m[w]))
    chosen=v['best']
    offered=experts.intersection(safe)
    assert bool(len(safe))==bool(v['pick'])==(chosen>=0)
    if chosen>=0:
        assert chosen in safe and bool(offered)==(v['pick']<=3)
        assert m[chosen]==min(m[k] for k in (offered or safe))
    result=dict(zip(terms,a))
    result.update(expert_selection=int(m[w]-min(m[k] for k in experts)),
                  expert_safe=int(m[w]-min([m[w]]+[m[k] for k in offered])),
                  safe=int(m[w]-min([m[w]]+[m[k] for k in safe])),
                  offered=int(len(experts)>1),positive=int(a[3]>0),eligible=int(len(safe)>0),
                  expert_eligible=int(bool(offered)),moves=len(c),clipped_posts=int((post==ceiling[:,None]).sum()),
                  posts=post.size,clipped_root=int(v['root']==5+record['count']),questions=1+c.size,steps=1)
    return result

def table(path,rows):
    with path.open('w') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def load(src,i):
    name=f'{i:02}'
    *rows,end=[json.loads(z) for z in gzip.decompress((src/(name+'.jsonl.gz')).read_bytes()).splitlines()]
    choice,alt=read(src/(name+'.json.gz'))
    log=read(src/(name+'.panel.gz'))
    clocks=read(src/(name+'.clock.gz'))
    a=dict(trace=[[r['observation'],r['decision']['inputs']] for r in rows],
           remaining=100-end['cleared'],status=end['status'],pieces=end['pieces'])
    b=dict(alt,trace=a['trace'][:choice['t']]+alt['trace']) if choice else a
    assert end['strategy']=='wide' and end['source']=='reject' and end['bound'] is None and end['limit']==240
    assert [r['t'] for r in log]==[o['locked'] for o,_,_ in window(rows)]
    first=next((r for r in log if r['v']['pick']),None)
    assert choice==(dict(t=first['t'],pick=first['v']['pick'],keys=first['v']['keys']) if first else None)
    return end['seed'],a,b,log,clocks,first

def left(game,t):
    return game['trace'][t][0]['remaining'] if t<len(game['trace']) else game['remaining']

def arrival(game,target):
    return next((j for j in range(len(game['trace'])+1) if left(game,j)<=target),241)

def measure(src,i,tmp):
    seed,a,b,log,clocks,first=load(src,i)
    start=log[0]['t'] if log else None
    changed=int(bool(first))
    game=dict(i=i,seed=seed,start=start,changed=changed,t=first and first['t'],pick=first and first['v']['pick'])
    for name,g in [('wide',a),('sub',b)]:
        game[name+'_status']=g['status']
        game[name]=g['pieces'] if g['status']=='finish' else 241
        game[name+'_six']=arrival(g,left(a,start)-6)-start if log else None
    game['finish_saved']=game['wide']-game['sub']
    game['saved']=game['wide_six']-game['sub_six'] if log else 0
    game['d24']=left(a,start+24)-left(b,start+24) if log else 0
    game['forecast']=game['realized_forecast']=0
    complete=bool(log) and game['wide_six']+start<241
    if first:
        t=first['t']
        v=first['v']
        x=first['x']
        assert left(a,t)==left(b,t)
        assert x==a['trace'][t+1][0]['next'][-1]==b['trace'][t+1][0]['next'][-1]
        w,p=[v['costs'][k] for k in [v['indices'][0],v['best']]]
        game['forecast']=(sum(w[2:])-sum(p[2:]))/len(v['pool'])
        j=2+v['pool'].index(x)
        game['realized_forecast']=w[j]-p[j]
        assert game['forecast']>0 and game['realized_forecast']>=0
        assert start+game['wide_six']-t>=w[j] and start+game['sub_six']-t>=p[j]
    game['residual_saved']=game['saved']-game['realized_forecast']
    game['complete']=int(complete)
    game['bound']=log[0]['v']['root'] if log else None
    game['gap']=game['wide_six']-game['bound'] if complete else None
    counts=Counter()
    events=[]
    if complete:
        assert len(log)==game['wide_six']
        for j,r in enumerate(log):
            t=r['t']
            v=r['v']
            assert t==start+j and r['x']==a['trace'][t+1][0]['next'][-1]
            successor=log[j+1]['v']['root'] if j+1<len(log) else 0
            assert v['costs'][v['indices'][0]][2+v['pool'].index(r['x'])]==1+successor
            row=event(r)
            counts.update(row)
            events.append(dict(i=i,t=t,d=r['count'],pool=len(v['pool']),B=v['root'],**row))
        assert sum(counts[k]for k in terms)==U*game['gap']
        assert counts['questions']==sum(r[2]for r in clocks['clocks'])
    for k in terms+other:game[k]=counts[k]/U if k in terms+other[:3] else counts[k]
    game['excess_quarter']=game['selection']-game['gap']/4 if complete else None
    # First Hold consumes Next[0]. Queue accounting is independently checked by JS.
    pair=[a,b if changed else None]
    for g in pair:
        if g:
            for o,keys in g['trace']:
                if keys[0]=='Hold' and o['hold'] is None:o['hold']=o['next'][0]
    save(tmp/f'{i:02}.json.gz',[[0,pair]])
    return game,events,clocks

def summarize(games,keys):
    n=len(games)
    if not n:return {'n':0}
    ix=np.random.default_rng(126124).integers(n,size=(10000,n))
    out={'n':n}
    for k in keys:
        x=np.array([g[k]for g in games])
        out[k]=dict(mean=float(x.mean()),ci=np.quantile(x[ix].mean(1),[.025,.975]).tolist(),
                    wins=int((x>0).sum()),ties=int((x==0).sum()),losses=int((x<0).sum()))
    return out

def main(dst):
    dst.mkdir(exist_ok=True,parents=True)
    seeds=json.loads((s/'draw.json').read_bytes())['seeds']
    assert len(seeds)==len(set(seeds))==N
    check=json.loads(subprocess.check_output(['node',HERE/'replay.mjs',s,'pair']))
    all_games,events,timing=[],[],[]
    with TemporaryDirectory()as tmp:
        for i,seed in enumerate(seeds):
            row,steps,clock=measure(s,i,Path(tmp))
            assert row['seed']==seed
            all_games.append(row)
            events.extend(steps)
            if clock:timing.append(clock)
        second=audit(s,Path(tmp))
        assert check['locks']==second['second_locks'] and check['shifts']==second['shifts']
        check.update(second)
    table(dst/'games.csv',all_games)
    table(dst/'steps.csv',events)
    complete=[g for g in all_games if g['complete']]
    switched=[g for g in all_games if g['changed']]
    keys=['saved','d24','finish_saved','forecast','realized_forecast','residual_saved']
    out=dict(verification=check,all=summarize(all_games,keys),changed=summarize(switched,keys),
             no_window=sum(g['start'] is None for g in all_games),source=dict(Counter(g['pick'] for g in switched)),
             ledger=summarize(complete,['wide_six','bound','gap',*terms,'excess_quarter',*other[:3]]),
             totals={k:sum(g[k] for g in complete) for k in other[3:]},zero_upper95=1-0.05**(1/N))
    for k in ['wide','sub']:
        x=np.array([g[k]for g in all_games])
        out[k]=dict(mean=float(x.mean()),median=float(np.median(x)),best=int(x.min()),failures=int(sum(x==241)),
                    hits={h:int(sum(x<=h))for h in [175,170,165,159,156]})
    clocks=[r for t in timing for r in t['clocks']]
    stats=out['timings_ms']={}
    for k,vals in [('wide',[json.loads(r)['wall_us']/1000 for i in range(N)
                    for r in gzip.decompress((s/f'{i:02}.jsonl.gz').read_bytes()).splitlines()[:-1]]),
                   ('compile',[r[0]for r in clocks]),('pricing',[r[1]for r in clocks]),
                   ('pricing_compile',[r[1]+r[0] for r in clocks]),
                   ('per_window_all_queries',[t['actions_ms']+t['offers_ms'] for t in timing])]:
        stats[k]=dict(n=len(vals),p50_p95_max=np.quantile(vals,[.5,.95,1]).tolist(),above_250=sum(x>250 for x in vals))
    (dst/'summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(check,out['totals'],out['all']['saved'],flush=True)

if __name__=='__main__':main(Path(sys.argv[1]))
