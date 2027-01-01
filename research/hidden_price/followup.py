"""Descriptive follow-up. Use all 49 first conflicts and preserve pairing."""
from game_data import games
from statistics import mean
from collections import Counter
from pathlib import Path
import csv,sys,json

out=Path(sys.argv[1])
data=[v for v in map(json.loads,open(out/'extra.jsonl'))if v['first']]
metrics=['ELN','LEN','NEL','ENL','LNE','NLE']
alarms=[]
curve=[]
programs=Counter()
for i,tr,end,rows,t in games():
    if t is None:continue
    v=next(x for x in data if x['i']==i)
    r=next(x for x in rows if x['t']==t)
    assert v['t']==t
    s=v['scores']
    assert s['NEL'][2]==s['NLE'][2]
    for order in metrics:
        assert all(s[order][2]<=s[a][2]for a in ('NEL','NLE'))
    e,l=s['NEL'][0],s['NLE'][1]
    strict=[[x,y]for x,y in r['pairs']if 272*x>e and 272*y>l]
    if strict:alarms.append(dict(i=i,t=t,E=e,L=l,unit=v['unit'],strict=strict,den=r['unit']))
    base=tr[t]['observation']['remaining']
    histories=[[x['observation']['remaining']for x in tr[t:]]+[100-end['cleared']]]
    for p in r['policies']:
        f=p['fork']
        histories.append([a['remaining']for a,_ in f['trace']]+[f['remaining']])
    x,y=r['policies']
    a,b=x['fork']['trace'],y['fork']['trace']
    programs['sameFull']+=int(a==b)
    programs['sameStart']+=a[0][1]==b[0][1]
    programs['samePlacement']+=x['worlds'][0][1][0]==y['worlds'][0][1][0]
    for h in range(17):
        j=h+v['g']+3
        digs=[base-s[min(j,len(s)-1)]for s in histories]
        curve.append(dict(i=i,t=t,lag=h,j=j,wide=digs[0],early=digs[1],late=digs[2]))
assert len(data)==49 and len(curve)==49*17
with (out/'progress.csv').open('w')as fd:
    w=csv.DictWriter(fd,curve[0].keys(),lineterminator='\n')
    w.writeheader()
    w.writerows(curve)
sums=[]
for h in range(17):
    group=[r for r in curve if r['lag']==h]
    sums.append({k:sum(r[k]for r in group)for k in ('wide','early','late')})
summary={}
for order in metrics:
    summary[order]=dict(rates=[mean(v['scores'][order][j]/v['unit']for v in data)for j in range(3)],
        lostN=sum(v['scores'][order][2]<v['scores']['NEL'][2]for v in data))
for j,order in enumerate(['ELN','LEN']):
    summary[order]['fixed']=mean(v['fixed'][j]/v['unit']for v in data)
    summary[order]['fixedWorse']=sum(v['fixed'][j]<v['scores'][order][2]for v in data)
summary.update(nonzeroN=sum(v['scores']['NEL'][2]>0 for v in data),
    belowBoth=sum(max(v['scores'][a][2]for a in ('ENL','LNE'))<v['scores']['NEL'][2]for v in data),
    strict=alarms,programs=programs,sums=sums)
print(json.dumps(summary,indent=2))
