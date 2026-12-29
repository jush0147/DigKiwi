"""Registered paired comparisons and two archive replays."""
import json,gzip,csv,sys,subprocess
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
import numpy as np
from register_exits import src,HERE,N,read,save
from shifted import audit

arms=['wide','one','minus','plus','follow']
pairs=[(x,'wide')for x in arms[1:]]+[('plus','one'),('plus','minus'),('follow','plus')]
fields=['d7','d12','d24','target','finish']

def load(i):
    *rows,end=[json.loads(r)for r in gzip.open(src/f'{i:02}.jsonl.gz')]
    f,data=read(src/f'{i:02}.json.gz')
    assert end['strategy']=='wide' and end['limit']==240 and end['bound'] is None and end['source']=='reject'
    a=dict(trace=[[r['observation'],r['decision']['inputs']]for r in rows],pieces=end['pieces'],
           status=end['status'],remaining=100-end['cleared'])
    games=[a]
    if f:
        for g in data['arms']:games.append(dict(g,trace=a['trace'][:f['t']]+g['trace']))
    for game in games:
        assert len(game['trace'])==game['pieces']
    return end['seed'],f,data,rows,games

def left(game,t):return game['trace'][t][0]['remaining'] if t<len(game['trace']) else game['remaining']
def arrive(game,goal):return next((j for j in range(len(game['trace'])+1)if left(game,j)<=goal),241)
def area(o):return sum(r.bit_count()for r in o['rows'][o['garbage_rows']:])
def progress(g,t):return left(g,t)-left(g,t+3)
def converted(g,t):
    return int(progress(g,t)>=2 and area(g['trace'][t+3][0])<=area(g['trace'][t][0]))

def score(i,tmp,clocks):
    seed,f,data,rows,played=load(i)
    games=played+[played[-1]]*(5-len(played))
    active=bool(f)
    r=dict(i=i,seed=seed,trigger=int(active),extra=int(len(played)==5))
    costs=read(src/f'{i:02}.clock.gz')
    times=[x['wall_us']/1e3 for x in rows]
    clocks['Wide'].extend(times)
    clocks['policy'].extend(costs)
    eligible=[x for x in rows if 16<=x['observation']['remaining']<=93][:len(costs)]
    clocks['paired_sum'].extend([x['wall_us']/1e3+y for x,y in zip(eligible,costs,strict=True)])
    clocks['window_total'].append(sum(costs))
    if active:
        clocks['trigger'].append(costs[-1])
        p=f['pair']
        t=f['t']
        D=p['D']
        L=D+1
        goal=left(games[0],t)-D
        idx=p['W'].index(data['word'])
        pos,neg=[p[k]['labels'] for k in ('pos','neg')]
        r.update(t=t,D=D,remaining=goal+D,area=area(games[3]['trace'][t+L][0]),word=data['word'],
                 words=len(pos),strict=p['n'],prob=p['n']/len(pos),pos=pos[idx],neg=neg[idx],
                 actual=int(pos[idx]=='Y' and neg[idx]=='N'),
                 plus_chance=pos.count('Y')/len(pos),minus_chance=neg.count('Y')/len(pos),
                 plus_buried=p['pos']['s'][0],minus_buried=p['neg']['s'][0])
        assert r['extra']==int(pos[idx]=='Y')
        assert len(data['word'])==D-2
        assert data['word']==''.join(z['observation']['next'][-1] for z in rows[t+1:t+1+D-2])
        for name,g in zip(arms[2:],games[2:]):
            r[name+'_cycle']=converted(g,t+L)
            if name!='follow' and r['pos' if name=='plus' else 'neg']=='N':
                assert r[name+'_cycle']==0
        assert not r['extra'] or r['follow_cycle']
        r['one_hits']=int(arrive(games[1],goal)==t+L)
        assert arrive(games[0],goal)>t+L and arrive(games[1],goal)>=t+L
        assert all(arrive(g,goal)==t+L for g in games[2:])
    else:
        r.update({k:None for k in ['t','D','remaining','area','word','words','strict','prob','pos','neg','actual',
                    'plus_chance','minus_chance','plus_buried','minus_buried','minus_cycle','plus_cycle',
                    'follow_cycle','one_hits']})
    for name,g in zip(arms,games,strict=True):
        r[name+'_status']=g['status']
        r[name+'_finish']=g['pieces'] if g['status']=='finish' else 241
        r[name+'_target']=arrive(g,goal)-t if active else None
        for j in [7,12,24]:
            r[f'{name}_d{j}']=left(g,t)-left(g,t+j) if active else None
    for a,b in pairs:
        for k in fields:
            sign=1 if k.startswith('d')else -1
            r[f'{a}_{b}_{k}']=sign*(r[a+'_'+k]-r[b+'_'+k]) if active else 0
    # The external lock verifier expects the source used after an empty Hold.
    # Use a private copy. JS verifies the actual Hold and preview transitions.
    copy=json.loads(json.dumps(played))
    for g in copy:
        for o,keys in g['trace']:
            if keys[0]=='Hold' and o['hold'] is None:o['hold']=o['next'][0]
    save(tmp/f'{i:02}.json.gz',[[0,copy]])
    return r

def table(path,rows):
    with path.open('w')as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def compare(rows,names):
    n=len(rows)
    ix=np.random.default_rng(126125).integers(n,size=(10000,n))
    r={'n':n}
    for key in names:
        v=np.array([g[key] for g in rows])
        r[key]=dict(mean=float(v.mean()),ci=np.quantile(v[ix].mean(1),[.025,.975]).tolist(),
                  positive_zero_negative=[int((np.sign(v)==z).sum())for z in [1,0,-1]])
    return r

def report(dst):
    dst.mkdir(parents=True,exist_ok=True)
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    assert len(seeds)==len(set(seeds))==N
    verified=json.loads(subprocess.check_output(['node',HERE/'replay.mjs',src,'pair']))
    clocks={k:[]for k in ('Wide','policy','trigger','paired_sum','window_total')}
    with TemporaryDirectory()as tmp:
        rows=[score(i,Path(tmp),clocks)for i in range(N)]
        assert [r['seed']for r in rows]==seeds
        second=audit(src,Path(tmp))
        assert verified['locks']==second['second_locks'] and verified['shifts']==second['shifts']
        verified.update(second)
    table(dst/'games.csv',rows)
    changed=[g for g in rows if g['trigger']]
    keys=[f'{a}_{b}_{k}'for a,b in pairs for k in fields]
    stats=dict(verification=verified,all=compare(rows,keys),triggered=compare(changed,keys),
               zero_upper95=1-.05**(1/N))
    stats['distributions']={}
    for arm in arms:
        x=np.array([r[arm+'_finish']for r in rows])
        stats['distributions'][arm]=dict(mean=float(x.mean()),median=float(np.median(x)),best=int(x.min()),
           outcomes=dict(Counter(r[arm+'_status']for r in rows)),hits={v:int((x<=v).sum())for v in (175,170,165,159,156)})
    stats['availability']=dict(D=dict(Counter(r['D'] for r in changed)),equal_buried=sum(
        r['minus_buried']==r['plus_buried'] for r in changed),labels=dict(Counter(r['pos']+r['neg']for r in changed)),
        **{k:sum(r[k]for r in changed)for k in ['one_hits','actual','prob','plus_chance','minus_chance','extra',
                                                  'plus_cycle','minus_cycle','follow_cycle']})
    stats['timing_ms']={k:dict(n=len(x),p50_p95_p99_max=np.quantile(x,[.5,.95,.99,1]).tolist(),
                        above250=sum(t>250 for t in x))for k,x in clocks.items()}
    (dst/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(verified,stats['availability'],stats['all']['plus_minus_d12'])
if __name__=='__main__':report(Path(sys.argv[1]))
