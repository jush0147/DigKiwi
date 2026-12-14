"""Verify public reveal histories and archived decisions. No new game generation."""
from certificates import *
from collections import Counter


def hand(o):
    q=o['current_and_next_five']
    assert len(q)==6 and set(q)<=set(BAG)
    tail=q[6-o['revealed']%7:]
    assert len(tail)==len(set(tail))
    assert o['bag_mask']==127-sum(1<<BAG.index(c) for c in tail)


def reveal(a,b):
    hand(a)
    hand(b)
    c=b['current_and_next_five'][-1]
    assert a['bag_mask'] & (1<<BAG.index(c))
    assert b['current_and_next_five']==a['current_and_next_five'][1:]+c
    assert b['revealed']==a['revealed']+1


def history(g,end):
    ts=g['roll_in']+g['turns'][:end+1]
    empty=0
    for t,u in zip(ts,ts[1:]):
        o=t['before']
        b=u['before']
        swap=t['inputs'][0]=='Hold'
        if swap and not o['hold']:
            empty+=1
            e=t['after_empty_hold']
            reveal(o,e)
            assert e['hold']==o['current_and_next_five'][0]
            assert all(e[k]==o[k] for k in ('board_bottom_up','garbage','deadline','spawned'))
            o=e
            swap=False
        else:
            assert not t['after_empty_hold']
        reveal(o,b)
        assert b['hold']==(o['current_and_next_five'][0] if swap else o['hold'])
    return empty


def archived(group):
    ledger=[]
    for g,r,t in load(group):
        assert g['seed']==r['seed']==t['seed']
        i=r['prefix']
        o=g['turns'][i]['before']
        worlds=support(o)
        n=len(worlds)
        assert n==r['n'] and set(worlds)==set(r['free']['lower'])
        nodes=compile_tree(worlds,t['tree'])
        for s,path in t['tree'].items():
            run=replay(o,nodes,s)
            assert run['success'] and run['commands']==path
        L=len(t['tree'])
        U=sum(v<=8 for v in r['free']['lower'].values())
        assert L<=U==r['hi']
        F=r.get('fhi',n)
        if 'forced' in r:
            assert F==sum(v<=7 for v in r['forced']['lower'].values())
        gate=L==n
        assert gate or r['baseline']==t['played']
        ledger.append(dict(seed=g['seed'],worlds=n,empty=history(g,i),L=L,U=U,
                           fixed_U=F if 'forced' in r else None,strict=L>F,gate=gate,
                           stop=r['free']['stop'],cap=len(o['board_bottom_up'])-6,
                           witnesses=len(r['free']['routes']),compatible=r['lo']))
    return ledger


def projection():
    # Recover the common source stream from public histories for replay only.
    rows=list(records(R/'route_review/data/projection.jsonl.gz'))[-2:]
    g=next(games('development'))
    c=json.loads((DATA/'13462831001.json').read_text())
    out=[]
    stream={}
    holes={}
    for row in rows:
        assert row['seed']==g['seed']==c['source']
        assert row['entry']==g['turns'][0]['before']
        assert row['turns'][0]['before']==row['exit']
        for b in [t['before'] for t in g['turns']+row['turns']]:
            hand(b)
            for pos,p in enumerate(b['current_and_next_five'],b['revealed']-6):
                assert stream.setdefault(pos,p)==p
            for j,s in enumerate(b['board_bottom_up'][:b['garbage']]):
                assert holes.setdefault(b['spawned']-j,s)==s
    for row in rows:
        o=row['entry']
        q=''.join(stream[i] for i in range(o['revealed']-6,max(stream)+1))
        board,h=o['board_bottom_up'],o['hold']
        spawned=o['spawned']
        n=len(row['keys'])
        if row['arm']=='witness':
            assert row['keys'][6:]==replay(c['entry'],c['free']['nodes'],q[12:14])['commands']
        else:
            assert row['keys']==[t['inputs'] for t in g['turns']]
        finite=board
        extra=[]
        for i,keys in enumerate(row['keys']+[t['inputs'] for t in row['turns']]):
            if i>=n:
                t=row['turns'][i-n]
                b=t['before']
                assert (board,h,q[i:i+6],spawned)==(b['board_bottom_up'],b['hold'],
                                                  b['current_and_next_five'],b['spawned'])
            old=sum('G' in r for r in board)
            after,held=lock(board,h,q[i],keys)
            live=sum('G' in r for r in after)
            dug=old-live
            lines=(4+sum(10-r.count('.') for r in board)-sum(10-r.count('.') for r in after))//10
            added=min(100-spawned,9-live if not lines else int(dug and live<3))
            if i<n:
                assert added==row['additions'][i]
                finite,fh=lock(finite,h,q[i],keys)
                assert fh==held and after[spawned-o['spawned']:]==finite
            else:
                assert (dug,added,lines)==(t['dug'],t['added'],t['lines'])
                if dug:
                    extra.append(i+1)
            if i+1==n+len(row['turns']):
                break  # no observed post-lock preview after final dig
            board=[holes[j] for j in range(spawned+added,spawned,-1)]+after
            h=held
            spawned+=added
        assert len(extra)==10 and not any('G' in r for r in finite)
        out.append(dict(arm=row['arm'],checkpoints=[n,extra[0],extra[2],extra[9]],
                        exit=row['exit'],keys=row['keys'],additions=row['additions'],
                        continuation=[t['inputs'] for t in row['turns']]))
    assert [a['checkpoints'] for a in out]==[[16,20,24,36],[14,22,26,40]]
    return dict(scope='one realized live 9/3 projection with screen continuation',
                entry=rows[0]['entry'],source=rows[0]['seed'],observed_stream=stream,
                observed_holes=holes,paths=out)


if __name__=='__main__':
    panel={g:archived(g) for g in ('development','validation')}
    assert list(map(len,panel.values()))==[120,32]
    assert {r['seed'] for rows in panel.values() for r in rows if r['strict']}==set(SEEDS)
    assert len({r['seed'] for rows in panel.values() for r in rows})==152
    for g,rows in panel.items():
        print(g,len(rows),sum(x['empty'] for x in rows),
              sum(x['L'] for x in rows),sum(x['witnesses']>x['compatible'] for x in rows),
              sum(x['L']<x['U'] for x in rows),Counter(x['stop'] for x in rows))
    for name,obj in [('panel',panel),('projection',projection())]:
        (DATA/(name+'.json')).write_text(json.dumps(obj,indent=2)+'\n')
