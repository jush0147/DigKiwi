"""Single-entry factorial study, not an estimator over new entries."""
import gzip
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
from replicate import ARMS, HERE, old, validate
from trial import request, call, cpu

FILE=HERE/'data/cross16.json.gz'


def play(r,j,opening,rest):
    q = request(16,r['roll'],j,rest)
    q['world']=14527001001+j
    if opening!=rest:
        q['forced']=r['pairs'][0][opening]['finite'][0]['inputs']
    return call(q)


def checked(r,g):
    full = dict(screen=g['screen']['screen'], all=g['all']['all'])
    validate(r,[full],finite_only=True)
    costs = {}
    pieces = {}
    for a in ARMS:
        reference = full[a]['finite']
        assert reference[0]['inputs'][0]=='Hold' and reference[0]['after_empty_hold']['hold']=='O'
        assert reference[0]['dug']==reference[0]['lines']==0
        expected = ['....JJ....','.....J....','.....J....'] if a=='screen' else ['........JJ','.........J','.........J']
        assert reference[1]['before']['board_bottom_up'][9:]==expected
        costs[a] = {}
        for b in ARMS:
            ts=g[a][b]['finite']
            assert g[a][b]['entry']==full[a]['entry']
            if a!=b:
                assert ts[0]['before']==reference[1]['before']
                ts=[reference[0]]+ts
            assert sum(t['dug'] for t in ts)==9
            for t in ts:
                for obs in (t['before'],t['after_empty_hold']):
                    if obs is None:
                        continue
                    for j,p in enumerate(obs['current_and_next_five'],obs['revealed']-6):
                        assert pieces.setdefault(j,p)==p
            costs[a][b]=len(ts)
    return costs


def run():
    r=old(16)[0]
    assert r['i']==16
    games=[]
    start=cpu()
    with ThreadPoolExecutor(4) as pool:
        for j in range(4):
            if cpu()-start>=100: break
            jobs={(a,b):pool.submit(play,r,j,a,b) for a in ARMS for b in ARMS}
            g={a:{b:jobs[a,b].result() for b in ARMS} for a in ARMS}
            checked(r,g)
            games.append(g)
            print(j,cpu()-start,flush=True)
            if j==0 and cpu()-start>=40: break
    with gzip.open(FILE,'wt') as f:
        json.dump(games,f)


def assess():
    r=old(16)[0]
    with gzip.open(FILE) as f:
        costs=[checked(r,g) for g in json.load(f)]
    print('rows opening, columns continuation',ARMS)
    m=[]
    for a in ARMS:
        for b in ARMS:
            x=[c[a][b] for c in costs]
            print(a,b,x,mean(x))
            m.append(mean(x))
    ss,sa,cs,ca=m
    print('wall minus middle under screen, all',cs-ss,ca-sa)
    print('continuation all minus screen under middle, wall',sa-ss,ca-cs)
    print('interaction',ca-cs-sa+ss)


if __name__=='__main__':
    if sys.argv[1:]==['run']:
        run()
    else:
        assess()
