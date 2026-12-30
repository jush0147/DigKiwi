"""Cross-check the two examples and every change of accessibility with a forward engine."""
from entries import precursors
from pocket import describe
from rotations import prepare
from physical import parse,src,shapes,landings,replay,TYPES,LIFE
from verify import advance
from pathlib import Path
from itertools import product
from collections import Counter
import gzip,json,sys

def target(p,r,x,g):
    masks=shapes[TYPES.index(p),r,x]
    return tuple((g-1+i,j)for i,m in enumerate(masks)for j in range(10)if m>>j&1)

def move_case(folder):
    alt=json.loads((folder/'examples.json').read_bytes())
    t=137
    o=src['obs'][t-114]
    for i,step in enumerate(alt['steps']):
        if i==1:assert o==alt['branch']
        off=t-114+i
        assert step['piece']==(o['hold'] if step['keys'][0]=='Hold' else o['current'])
        o=advance(o,step['keys'],src['q'][off:],src['h'][30-o['remaining']:])
        assert [v for v in o['rows'][o['garbage_rows']:]if v]==step['cap']
    assert o['locked']==142 and o['remaining']==14
    sequences={}
    for k,r in parse(folder/'geometry.txt'):
        assert k in (136,137)
        for gravity in (False,True):assert replay(k,r,gravity)==(139,'motion')
        assert r[137-k:139-k]==((2,2,1,1),(3,1,1,-1))
        sequences.setdefault(k,[]).append(r)
    assert [r[1:] for r in sequences[136]]==sequences[137]
    assert len(set(sequences[137]))==len(sequences[137])==306
    assert all(r[0]==(6,2,7,-1)for r in sequences[136])
    c=describe()
    assert c['minimum']==[((1,2),(2,1))]
    counts=Counter(v['excluded']if isinstance(v['excluded'],str)else 'cap' for v in c['candidates'])
    pairs=0
    for p,dx in [('S',-1),('Z',1)]:
        for h in range(10):
            if not 0<=h+dx<10:continue
            blocks=(1<<(10+h))|(1<<(20+h+dx))
            masks=precursors(p,1,min(h,h+dx),h)
            assert all(m&blocks for m in masks)
            pairs+=1
    return dict(verified_per_root=306,rejected_at=139,entry_tests=counts,translations=pairs,
                alternative_locks=[138,142],remaining_after=o['remaining'])

def panel_case(folder):
    with gzip.open(LIFE.parent/'return_path/blind/00.jsonl.gz')as f:game=[json.loads(v)for v in f]
    before=game[109]['observation']
    after=game[110]['observation']
    added=[(j,k)for j,(a,b)in enumerate(zip(before['rows'],after['rows']))for k in range(10)if (a^b)>>k&1]
    assert added==[(10,6),(11,5),(11,6),(11,7)]
    goal=target('Z',1,8,9)
    costs=[]
    for subset in product([0,1],repeat=4):
        rows=before['rows'][:]
        for on,(y,x)in zip(subset,added):rows[y]|=on<<x
        cost=landings(tuple(rows),9,'Z',True).get(goal)
        assert cost==(7 if subset[-1]else None)
        costs.append([subset,cost])
    for t in (109,110):
        a,b=game[t]['observation'],game[t+1]['observation']
        q=a['current']+''.join(a['next'])+b['next'][-1]
        h=[(1023^m).bit_length()-1 for m in reversed(a['rows'][:9])]
        assert b==advance(a,game[t]['decision']['inputs'],q,h)
    changes=json.loads((folder/'pairs.json').read_bytes())['changes']
    worlds={}
    for i,t,p,r,x,old,new,playable in changes:
        if i not in worlds:
            with gzip.open(LIFE.parent/'return_path/blind'/f'{i:02}.jsonl.gz')as f:
                worlds[i]=[json.loads(v)for v in f]
        for j,expected in [(t,old),(t+1,new)]:
            o=worlds[i][j]['observation']
            g=o['garbage_rows']
            options=landings(tuple(o['rows']),g,p,True)
            assert (target(p,r,x,g)in options)==(expected is not None)
    return dict(positions_checked=2*len(changes),added=added,subset_costs=costs)
if __name__=='__main__':
    folder=Path(sys.argv[1])
    print(json.dumps(dict(closed=move_case(folder),opened=panel_case(folder)),indent=2))
