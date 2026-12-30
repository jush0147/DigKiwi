"""Replay with the separate movement implementation. No policy queries."""
from pathlib import Path
from collections import defaultdict
from trial import OUT,HERE,sample,letters,choices,blocks
import sys,csv,json,gzip
sys.path.insert(0,str(HERE.parent/'attainable'))
from second import Game,sim
from check import ids

def advance(o,keys,q,h):
    e=Game(o)
    p=o['current']
    assert e.g and o['hold'] and len(keys)<=40 and keys[-1]=='HD'
    e.start(p)
    assert e.active_y==sim.PIECE_DEFS[e.active_piece_id]['spawn'][1]
    hold=o['hold']
    if keys[0]=='Hold':
        p,hold=hold,p
        e.start(p)
        assert e.active_y==sim.PIECE_DEFS[e.active_piece_id]['spawn'][1]
        keys=keys[1:]
    assert ids[p]==e.active_piece_id and 'HD'not in keys[:-1]
    for k in keys:
        if k in ('SD','HD'):
            e.update_ghost_piece()
            e.active_y,e.active_x=e.ghost_y,e.ghost_x
        elif k in ('Left','Right'):
            assert e.move_current_block(1 if k=='Right' else -1)
        else:
            assert e.rotate_current_block(dict(CCW=-1,CW=1,Rot180=2)[k])
    rows=o['rows'].copy()
    for y,row in enumerate(sim.PIECE_DEFS[e.active_piece_id]['blocks'][e.active_rot]):
        for x,hit in enumerate(row):
            if not hit:continue
            r,c=19-y-e.active_y,x+e.active_x
            assert 0<=r<20 and 0<=c<10 and not (rows[r]>>c&1)
            rows[r]|=1<<c
    dug=rows[:e.g].count(1023)
    rem=o['remaining']-dug
    g=e.g-dug
    assert dug in [0,1]
    target=min(rem,9 if 1023 not in rows else max(3,g)if dug else g)
    kept=[r for r in rows if r!=1023]+[0]*rows.count(1023)
    cut=target-g
    assert cut>=0 and not any(kept[20-cut:])
    kept=kept[:20-cut]
    assert q[:6]==o['current']+''.join(o['next'])
    assert o['rows'][:e.g]==[1023^(1<<i)for i in reversed(h[:e.g])]
    result=[1023^(1<<i)for i in reversed(h[dug:dug+target])]
    assert len(result)==target and result[cut:]==kept[:g]
    return dict(rows=result+kept[g:],garbage_rows=target,remaining=rem,hold=hold,
                locked=o['locked']+1,current=q[1],next=list(q[2:7]))

def check_keys(o,keys,x=''):
    # Dummy newly visible rows lie below every dig of these short witnesses.
    h=[(1023^r).bit_length()-1 for r in reversed(o['rows'][:9])]
    while len(h)<o['remaining']:h.append((h[-1]+1)%10)
    q=o['current']+''.join(o['next'])+x+letters*2
    state=o
    for j,k in enumerate(keys):
        state=advance(state,k,q[j:],h[o['remaining']-state['remaining']:])
    return o['remaining']-state['remaining']

def check_archive(folder):
    r=choices()
    assert r==json.loads((folder/'choices.json').read_bytes())
    cases={v['t']:v for v in r}
    n=0
    for v in json.loads((folder/'reveal.json').read_bytes()):
        root=cases[v['t']]
        for x,f in v['paths'].items():
            assert check_keys(root['o'],f['keys'],x)==f['scores'][-1]
            assert f['keys'][:2]==root['arms'][v['i']]['keys']
            n+=len(f['keys'])
    for root,group in zip(r,json.loads((folder/'visible.json').read_bytes()),strict=True):
        for arm,z in zip(root['arms'],group,strict=True):
            for row in z['rows']:
                if row['success']:
                    assert check_keys(root['o'],row['keys'])==z['digs'][0]+row['m']
                    assert len(row['keys'])==row['k']+2
                    n+=len(row['keys'])
    game=None
    for v in json.loads((folder/'panel.json').read_bytes()):
        if game!=v['i']:
            game=v['i']
            gs=[json.loads(l)for l in gzip.open(HERE.parent/'return_path/blind'/f'{game:02}.jsonl.gz')]
        o=gs[v['t']]['observation']
        for a,col in zip(v['example'],['actual','best']):
            assert check_keys(o,a['keys'])==v[col][-1]
            assert len(a['keys'])<=6
            n+=len(a['keys'])
    return n

def check_runs(partial=False):
    m=json.loads((OUT/'manifest.json').read_bytes())
    assert m['cases']==sample(m['master'])
    total=0
    games=[]
    for case in m['cases']:
        root=case['root']
        t=root['t']
        o=root['o']
        arms=root['arms']
        scripts={'P'+str(i):a['keys'] for i,a in enumerate(arms)}
        used=set()
        for j,a in enumerate(arms):
            if a['first']not in used:scripts['F'+str(j)]=a['keys'][:1]
            used.add(a['first'])
        scripts['W']=[]
        for j in range(0,blocks,2):
            f=OUT/f'{t}-{j:02}.json.gz'
            if partial and not f.exists():continue
            tests=sum(case['runs'][j:j+2],[])
            seen=set()
            for run in json.load(gzip.open(f)):
                i,a=run['i'],run['arm']
                assert (i,a)not in seen and a in scripts
                seen.add((i,a))
                q,h=tests[i]['q'],tests[i]['h']
                tail=q[6:6+len(root['pool'])]
                assert sorted(tail)==sorted(root['pool'])
                assert all(sorted(q[k:k+7])==sorted(letters)for k in range(6+len(tail),len(q),7))
                assert len(h)==o['remaining']and all(x!=y for x,y in zip(h,h[1:]))
                trace=run['trace']
                assert scripts[a]==trace[:len(scripts[a])]
                state=o
                progress=[0]
                for k,keys in enumerate(trace):
                    assert state['remaining']>0
                    state=advance(state,keys,q[k:],h[progress[-1]:])
                    progress.append(o['remaining']-state['remaining'])
                assert state==run['final']
                assert (state['remaining']==0)==(run['status']=='finish')
                if run['status']=='limit':assert state['locked']==210
                total+=len(trace)
                score=state['locked']if not state['remaining']else 211
                games.append([t,j+i//4,i//2%2,i%2,a,run['status'],score,len(trace),sum(map(len,trace)),
                              *[progress[min(k,len(trace))]for k in [2,6,8,12,18]]])
            assert seen=={(i,a)for i in range(8)for a in scripts}
    return total,games

if __name__=='__main__':
    total,games=check_runs(sys.argv[1]=='partial')
    if sys.argv[1]!='partial':
        folder=Path(sys.argv[1])
        with (folder/'games.csv').open('w')as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow('t block pieces holes arm status score length keys d2 d6 d8 d12 d18'.split())
            w.writerows(games)
        print('Other witness locks',check_archive(folder))
    print('Conditional continuations',len(games),'locks',total)
