"""Reconstruct the structural tables and check joint claims about witnesses."""
from pathlib import Path
from itertools import permutations
from collections import Counter
from statistics import mean
import json,sys,csv
from verify import HERE,check_keys
from second import Replay

def summarize(folder):
    def read(name):
        return json.loads((folder/(name+'.json')).read_bytes())
    p=read('panel')
    with (HERE.parent/'separate/results/panel.csv').open()as f:
        base=[(int(x['game']),int(x['t']),int(x['dig6']),int(x['hit'])) for x in csv.DictReader(f) if x['mode']=='clean']
    assert base==[(v['i'],v['t'],v['dug'],v['rejoin'])for v in p]
    assert len(base)==432 and len(set(base))==432
    def curve(j):
        a=[v['actual'][j]for v in p]
        b=[v['best'][j]for v in p]
        d=[x-y for x,y in zip(a,b)]
        return dict(lock=j+2,actual=round(mean(a),6),gated=round(mean(b),6),
                    ahead=sum(x>0 for x in d),equal=d.count(0),behind=sum(x<0 for x in d),
                    differences=dict(sorted(Counter(d).items())))
    lost={(x['i'],x['t']):x['dug']-x['best'][-1]for x in p if x['dug']>x['best'][-1]}
    assert len(lost)==167
    ch,exc=read('challenge'),read('exceptions')
    assert list(lost)==[(x['i'],x['t'])for x in ch]
    assert [(x['i'],x['t'])for x in ch if x['possible']]==[(x['i'],x['t'])for x in exc]
    panel=dict(windows=len(p),games=len({x['i']for x in p}),rejoins=sum(x['rejoin'] for x in p),
               curve=[curve(j)for j in range(5)],strict=len(lost),strictGames=len({i for i,t in lost}),
               losses=dict(sorted(Counter(lost.values()).items())),
               largest=[k for k,v in lost.items()if v==max(lost.values())],
               excludedByRelaxation=len(ch)-len(exc),visits=sum(x['visited']for x in ch),
               relaxedNeedsIllegalPair=sum(not any(y['ok']for y in x['optimistic']) for x in exc))
    roots,visible=read('choices'),read('visible')
    data={(x['t'],x['i']):x['paths']for x in read('reveal')}
    delay={(x['t'],x['i']):x['out']for x in read('delay')}
    upper={}
    flux=[]
    n=0
    for root,group,i in zip(roots,visible,[5,1,2,1],strict=True):
        o,t,arms=root['o'],root['t'],root['arms']
        assert i==max(range(1,len(group)),key=lambda j:group[j]['digs'][::-1])
        assert len(arms)==len(group)
        pairs={''.join(x)for x in permutations(root['pool'],2)}
        for j,z in enumerate(group):
            assert set(data[t,j])==pairs
            for xy in pairs:
                scores=data[t,j][xy]['scores']
                assert scores[:5]==z['digs']
                b=data[t,i if j else 0][xy]['scores']
                assert len(b)==len(scores)==7 and all(x<=y for x,y in zip(scores,b))
                for k in (6,7,8):
                    id=(t,j,xy[:k-6],k)
                    assert upper.setdefault(id,b[k-2])==b[k-2]
        shared=[]
        for j in [0,i]:
            tries=delay[t,j]
            assert [u['k']for u in tries]==list(range(6,tries[-1]['k']-1,-1))
            assert all('policies'not in u for u in tries[:-1])
            k=tries[-1]['k']
            shared.append(k)
            paths=tries[-1]['policies']
            assert set(paths)==pairs
            common=next(iter(paths.values()))[:k]
            assert len(common)==k and common[:2]==arms[j]['keys']
            for xy,path in paths.items():
                assert path[:k]==common and k<=len(path)<=8
                assert check_keys(o,path,xy)==data[t,j][xy]['scores'][-1]
                n+=len(path)
        a=b=wins=0
        for xy in sorted(pairs):
            u=data[t,0][xy]['scores'][-1]
            v=data[t,i][xy]['scores'][-1]
            x,y=xy
            assert u=={88:5,100:5+int(x in 'ITJ'or y in 'IJ'),
                       114:4+(2 if x in 'IL' else int(y in 'IL')),133:4+int(x in 'OJL')}[t]
            assert u>=v
            a+=u
            b+=v
            wins+=int(u>v)
        flux.append(dict(t=t,gate=i,worlds=len(pairs),ahead=wins,equal=len(pairs)-wins,
                         p0Sum=a,gateSum=b,commonPrefix=shared,
                         bySix=[group[j]['digs']for j in [0,i]]))
    checks=read('upper')
    for t,j,xy,k,exceeds,visits,bound in checks:
        assert not exceeds and upper.pop((t,j,xy[:k-6],k))==bound
    assert not upper and len(checks)==290
    wall,c=read('wall'),read('split')
    assert c['o']==c['historical'][0] and c['o']['locked']==23
    assert c['gate'][1]['cap']==[391,4,4] and lost[50,23]==4
    assert set(wall)==set(c['data'])=={''.join(p)for p in permutations('IOSJL',2)}
    assert check_keys(c['o'],[v['inputs'] for v in c['baseline']])==5
    assert check_keys(c['o'],[v['keys']for v in c['gate']])==1
    good=[]
    for xy,v in wall.items():
        hit='O'in xy
        assert bool(c['data'][xy]['free']['answer'])==bool(c['data'][xy]['ordered']['answer'])==hit
        assert ('steps'in v)==hit
        if not hit:continue
        good.append(xy)
        steps=v['steps']
        assert len(steps)==8 and steps[:2]==c['gate'] and sum(s['digs']for s in steps)==1
        assert sum(r.bit_count()for r in steps[-1]['cap'])==1
        game=Replay(c['o'])
        hold='S'
        for p,step in zip('IZTJTZ'+xy,steps,strict=True):
            hold=game.play(p,hold,step)
    return dict(panel=panel,flux=flux,relaxedTests=len(checks),relaxedVisits=sum(row[5] for row in checks),
                sharedWitnessLocks=n,split=dict(success=good,witnessLocks=len(good)*8+2+6))

if __name__=='__main__':
    print(json.dumps(summarize(Path(sys.argv[1])),indent=2))
