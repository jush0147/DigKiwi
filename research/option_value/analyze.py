"""Paired interventions. Equal weight to each game, then each ab within a game."""
from collections import defaultdict,Counter
from itertools import permutations
import csv,json,gzip,sys
from pathlib import Path
import numpy as np

def table(file,rows):
    if not rows:return
    with file.open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def interval(v):
    x=np.asarray(v,dtype=float)
    ids=np.random.default_rng(160161).integers(len(x),size=(10000,len(x)))
    return dict(n=len(v),mean=float(np.mean(x)),
                ci95=np.quantile(x[ids].mean(axis=1),[.025,.975]).tolist())

def cost(game):
    return game['pieces'] if game['status']=='finish' else 241

def digs(game,n):
    trace=game['trace']
    remaining=trace[n][0]['remaining'] if n<len(trace) else game['remaining']
    return trace[0][0]['remaining']-remaining

def measures(g):
    v={f'd{j}':digs(g,j) for j in (8,10,16,24)}
    return dict(joint=int(v['d8']>=6 and v['d10']>=7),**v,
                ge15=int(v['d24']>=15),ge16=int(v['d24']>=16))

def analyze(src,dst):
    seeds=json.loads((src/'draw.json').read_bytes())['seeds']
    paired=[]
    outcome=[]
    diagnostics=[]
    for i,seed in enumerate(seeds):
        *tape,end=[json.loads(x) for x in gzip.decompress((src/f'{i:02}.jsonl.gz').read_bytes()).splitlines()]
        assert end['seed']==seed and end['bound'] is None and end['source']=='reject'
        event=json.loads(gzip.decompress((src/f'{i:02}.json.gz').read_bytes()))
        t,m=event['t'],event['menu']
        w=cost(end)
        obs=dict(i=i,seed=seed,t=t,eligible=len(event['eligible']),gate=0,
                 wide=w,match=w,reverse=w,blind=w,gated=w,status=end['status'],
                 actual_ab=None,match_arm=None,matched=None,reverse_ideal=None,
                 global_fixed=None,better_of_two=None,wide24=None,match24=None,
                 reverse24=None,wide_joint=None,match_joint=None,reverse_joint=None)
        outcome.append(obs)
        if t is None:continue
        gate=m['matched']>=m['global_fixed']
        obs.update(gate=int(gate),matched=m['matched'],reverse_ideal=m['reverse'],global_fixed=m['global_fixed'],
                   better_of_two=max(map(sum,m['counts'])))
        assert sum(m['match'].values())==6
        wide=dict(trace=[[r['observation'],r['decision']['inputs']] for r in tape[t:]],remaining=100-end['cleared'])
        base=measures(wide)
        words=[''.join(a) for a in permutations(m['bag'])]
        group=[]
        for j,(index,arms) in enumerate(event['worlds']):
            ab=''.join(arms[0]['trace'][2][0]['next'][3:])
            pick=m['match'][ab]
            word=''.join(arms[0]['trace'][4][0]['next'][1:])
            assert word[:2]==ab
            bit=words.index(word)
            r=dict(i=i,t=t,world=j,draw=index,ab=ab,word=word,match_arm=pick,
                   delta=m['counts'][pick][bit//2]-m['counts'][1-pick][bit//2])
            assert r['delta']>=0
            for name,k in [('match',pick),('reverse',1-pick)]:
                arm=arms[k]
                ideal=(m['masks'][k]>>bit)&1
                assert word==''.join(arm['trace'][4][0]['next'][1:])
                scores=measures(arm)
                assert scores['joint']<=ideal,(i,j,k)
                r.update({name+'_'+a:b for a,b in dict(ideal=ideal,**scores,status=arm['status'],locks=arm['pieces']-t).items()})
            for v in ('ideal','joint','d8','d10','d16','d24','ge15','ge16'):
                r['gain_'+v]=(r['match_'+v]-r['reverse_'+v])/2
            if j==0:
                a,b=cost(arms[pick]),cost(arms[1-pick])
                obs.update(match=a,reverse=b,blind=(a+b)/2,gated=a if gate else w,actual_ab=ab,match_arm=pick,
                           wide24=base['d24'],match24=r['match_d24'],reverse24=r['reverse_d24'],
                           wide_joint=base['joint'],match_joint=r['match_joint'],reverse_joint=r['reverse_joint'])
            else:group.append(r)
            paired.append(r)
        assert len(group)==len({r['ab'] for r in group})==12 and sum(r['match_arm'] for r in group)==6
        d=dict(i=i,t=t)
        for v in ('ideal','joint','d8','d10','d16','d24','ge15','ge16'):
            for name in ('match','reverse','gain'):
                k=name+'_'+v
                d[k]=float(np.mean([r[k] for r in group]))
        diagnostics.append(d)
    table(dst/'games.csv',outcome)
    table(dst/'worlds.csv',paired)
    table(dst/'probes_by_game.csv',diagnostics)
    selected=[r for r in outcome if r['t'] is not None]
    n=len(selected)
    raw=[r for r in paired if r['world']]
    report=dict(starts=len(seeds),triggered=n,eligible=sum(r['eligible'] for r in outcome),
                gate=sum(r['gate'] for r in outcome),probe_pairs=len(raw),
                full={},full_contrasts={},target_95_upper_if_zero=1-.05**(1/len(seeds)))
    for a in ('wide','match','reverse','blind','gated'):
        scores=[r[a] for r in outcome]
        hits={f'le{j}':sum(x<=j for x in scores) if a!='blind' else
              sum((int(r['match']<=j)+int(r['reverse']<=j))/2 for r in outcome) for j in (175,170,165,159,156,240)}
        report['full'][a]=dict(mean=float(np.mean(scores)),hits=hits)
        if a!='blind':
            report['full'][a].update(best=min(scores),median=float(np.median(scores)))
    for a,b in [('match','wide'),('match','blind'),('match','reverse'),('gated','wide')]:
        gains=[r[b]-r[a] for r in outcome]
        report['full_contrasts'][a+'_vs_'+b]=dict(**interval(gains),
            wins=sum(x>0 for x in gains),losses=sum(x<0 for x in gains),ties=gains.count(0))
    if n:
        report['primary']=interval([d['gain_d24'] for d in diagnostics])
        report['all_starts_d24']=interval([d['gain_d24'] for d in diagnostics]+[0]*(len(seeds)-n))
        report['conditional']={}
        for v in ('ideal','joint','d8','d10','d16','d24','ge15','ge16'):
            report['conditional'][v]={name:float(np.mean([d[name+'_'+v] for d in diagnostics]))
                                      for name in ('match','reverse')}
            report['conditional'][v]['gain']=interval([d['gain_'+v] for d in diagnostics])
        report['trigger_summary']={k:float(np.mean([r[k] for r in selected]))
                                   for k in ('matched','reverse_ideal','better_of_two','global_fixed',
                                             'wide_joint','match_joint','reverse_joint','wide24','match24','reverse24')}
        report['strict_strata']=sum(r['delta']>0 for r in raw)
        report['probe_status']=dict(Counter(r[arm+'_status'] for arm in ('match','reverse') for r in raw))
    (dst/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report.get('primary'),report['full'])

if __name__=='__main__':analyze(Path(sys.argv[1]),Path(sys.argv[2]))
