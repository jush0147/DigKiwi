"""Aggregate public opportunities. Every row is a reused decision, not a trial."""
from collections import Counter,defaultdict
from pathlib import Path
import json,gzip,sys
d=Path(sys.argv[1])
data=[json.loads(row) for row in open(d/'run')]
upper=[json.loads(row) for row in open(d/'upper')]
assert len(data)==len(upper)==1409
def kind(move):
    if move.startswith('1/'):return 'O'
    return 'D' if move.endswith('/-1') else 'P'
stats=Counter()
for a,b in zip(data,upper):
    assert (a['game'],a['t'],a['moves'])==(b['game'],b['t'],b['moves'])
    stats['actions']+=len(b['moves'])-1
    stats['O_actions']+=a['score']['O']['choices']
    stats['O_with_six']+=sum(m['six']!=0 and k.startswith('1/') for k,m in a['moves'].items())
routes=Counter()
lines=defaultdict(Counter)
for s in open(d/'checked'):
    game,t,x,y,n,letters,split,*steps,legal=s.split()
    n=int(n)
    key=int(game),int(t),n
    routes['geometry']+=1
    routes['geometry_'+str(n)]+=1
    assert int(legal) in [0,int(letters)]
    if int(legal):
        routes['replayed']+=1
        routes['replayed_'+str(n)]+=1
        status='before' if 0<=int(split)<n else 'final' if int(split)==n else 'never'
        lines[key][status]+=1
        routes[status]+=1
        routes['weighted']+=int(legal).bit_count()
answers={}
for n,k in [(5,'five'),(6,'six')]:
    c=Counter()
    group=Counter()
    positions=[]
    for v in data:
        if v['g']<n:continue
        c['eligible']+=1
        O,D,P=[v['score'][x][k] for x in 'ODP']
        best=max(O,D,P)
        w=v['moves'][v['move']][k].bit_count()
        m=kind(v['move'])
        c['wide_'+m]+=1
        c['O_possible']+=O>0
        c['D_possible']+=D>0
        c['P_possible']+=P>0
        if best:
            c['possible']+=1
            c['wide_best']+=w==best
            c['wide_class_best']+=v['score'][m][k]==best
            c['strict_D']+=D>max(O,P)
            c['strict_P']+=P>max(D,O)
            c['tied']+=[O,D,P].count(best)>1
            if n==6:
                c['improve_O_if_second_adapts']+=O>v['score']['O']['pair']
                c['improve_any_if_second_adapts']+=best>max(z['pair'] for z in v['score'].values())
                c['union_better_than_single']+=best< (v['score']['O']['union']|v['score']['D']['union']|v['score']['P']['union']).bit_count()
        if O<=max(D,P):continue
        c['strict_O']+=1
        c['O_only']+=max(D,P)==0
        c['strict_O_wide_O']+=m=='O'
        c['wide_O_best']+=w==best
        g=v['ghost'] if n==6 else v['ghost5']
        c['no_pass']+=not g
        paths=lines[v['game'],v['t'],n]
        if not (paths['final'] or paths['never']): c['all_touch_before_last']+=1
        if n==6:
            c['forced_new_type_at_best']+=v['same']<O
            c['no_old_type']+=not v['same']
            c['guarantee']+=O==len(v['pool'])
            group['old_'+str(bool(v['same']))+'_pass_'+str(bool(g))]+=1
            positions.append([v['game'],v['t'],v['X'],O,D,P,v['same'],g,dict(paths)])
    answers[n]=dict(counts=c,group=group,strict=positions)
print(json.dumps(dict(stats=stats,routes=routes,outcomes=answers),indent=2))
