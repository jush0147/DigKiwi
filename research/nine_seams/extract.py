"""Extract public decisions, keeping retrospective labels in a separate file."""
import gzip, json, sys
from pathlib import Path

def games():
    for i in range(12):
        for arm in 'ADFR':
            yield f'{i:02}{arm}', Path(f'../nine/refill/raw/{i:02}-{arm}.gz')
    yield '159', Path('../flux/evidence/15818451016100473251.jsonl.gz')


if __name__=='__main__':
    tmp = Path(sys.argv[1])
    with (tmp/'public').open('w') as out, (tmp/'labels').open('w') as lab:
        idx = 0
        for name,file in games():
            _,*game,end = map(json.loads,gzip.open(file))
            assert end['status']=='finish' and end['pieces']==len(game)
            visits = {}
            for t,s in enumerate(game):
                r,g=s['remaining'],s['g']
                assert s['turn']==t and len(s['q'])==5
                if r<3:
                    continue
                assert 3<=g<=9 and not any(c!=' ' for c in s['deadline'])
                assert all(x.bit_count()==9 for x in s['rows'][:g])
                # Solver never receives historical actions or the hidden seed.
                print(idx,r,g,s['hold'] or '-',s['cur']+''.join(s['q']),*s['rows'],file=out)
                visits.setdefault(r,t)
                future = game[t+1:]+[{'remaining':0}]
                times = [next(k for k,a in enumerate(future,1) if r-a['remaining']==d)
                         for d in (1,2,3)]
                print(idx,name,t,100-r,int(t==visits[r]),*times,file=lab)
                idx+=1

    # Replay-only inputs. Supply and actions are never sent to the optimizer.
    keys={'Left':'l','Right':'r','CCW':'<','CW':'>','Rot180':'2','Hold':'H','SD':'d','':''}
    with (tmp/'past').open('w') as replay:
        for name,file in games():
            _,*game,end=map(json.loads,gzip.open(file))
            tape={}
            rows=[]
            for t,s in enumerate(game):
                start=t+int(s['hold'] is not None)
                for k,p in enumerate([s['cur']]+s['q'],start):
                    assert tape.setdefault(k,p)==p
                act=''.join(keys[x] for x in s['path'][1:-1].split(', '))+'!'
                rows.append((s['remaining'],s['g'],s['hold'] or '-',*s['rows'],act))
            print(name,len(rows),''.join(tape[i] for i in range(len(tape))),file=replay)
            for row in rows:
                print(*row,file=replay)
    from itertools import permutations
    with (tmp/'cases').open('w') as out:
        for tail in permutations('IJOZ'):
            for a in '0123456789':
                for b in '0123456789':
                    if '4'!=a and a!=b:
                        print('024793724'+a+b,'ISZTLJOSLT'+''.join(tail),file=out)

    # The two archived 9L controllers on paired sources. The replay
    # evaluator advances both versions with the original keys.
    with (tmp/'finite').open('w') as out:
        for i in range(160):
            pair={}
            for label,arm in [('A','base'),('D','prior_deep')]:
                _,*log,end=map(json.loads,gzip.open(f'../nine/self/confirm/test/{i:03}-{arm}.gz'))
                assert end['status']=='finish' and end['pieces']==len(log)
                print(f'{i:03}{label}',len(log),file=out)
                for t,s in enumerate(log):
                    assert s['remaining']==s['g'] and s['turn']==t
                    q=s['cur']+''.join(s['q'])
                    for j,p in enumerate(q,t+int(s['hold'] is not None)):
                        assert pair.setdefault(j,p)==p
                    if t==0:
                        assert pair.setdefault('start',s['rows'])==s['rows']
                    act=''.join(keys[x] for x in s['path'][1:-1].split(', '))+'!'
                    print(s['g'],s['hold'] or '-',q,*s['rows'],act,file=out)
