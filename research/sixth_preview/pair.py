"""Reconstruct 15/137. Compare the two-hole predicate with native move searches."""
import json
import subprocess
import sys
from collections import defaultdict

from order import data

def rows(name):
    if redo:
        return map(json.loads, open('target/'+name))
    return data(name)

def generate():
    from examples import opening
    steps, pieces, holes, board = opening(15, 137, False)
    assert holes[-3:] == [6,3,7] and board == [927,23] and pieces[-6:] == 'JOSLTZ'
    assert sorted(set('IJLOSTZ') - set(pieces[-3:])) == list(us)
    steps.append([3,6,'T',True,board,False,z[2]])
    with open('target/pair-in','w') as out:
        for xy in ws:
            v = [str(xy),steps,'JOSLTZ',us,[6,3,7,*divmod(xy,10)],28]
            print(json.dumps(v,separators=(',',':')),file=out)
    run('witness','pair-in','pair-out')
    return pieces, holes

def run(binary, inp, out):
    with open('target/'+inp,'rb') as src, open('target/'+out,'wb') as dst:
        subprocess.run(['target/release/'+binary],stdin=src,stdout=dst,check=True)

def get(which):
    return next(v for v in data(which) if v[:2]==[15,137])

def trace(pieces, holes, xy, u, keys):
    rest = sorted(set('IJLOSTZ') - set(pieces[-3:]+u))
    pieces += u + ''.join(rest) + 'IJLOSTZ'
    assert all(len(set(pieces[i:i+7]))==7 for i in range(0,len(pieces),7))
    holes = holes + list(divmod(xy,10))
    while len(holes)<100:
        holes.append((holes[-1]+1)%10)
    assert len(holes)==100 and all(x!=y for x,y in zip(holes,holes[1:]))
    return dict(tag=f'{xy:02d}-{u}', pieces=pieces, garbage=''.join(map(str,holes)), keys=keys)

if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    redo = sys.argv[1:]==['deep']
    _,_,ws,us,mat = get('matrix')
    _,_,cards,roots,cost = get('routes')
    assert cards==us=='IJOS' and not cost['upper']
    assert ws==[10*x+y for x in range(10) if x!=7 for y in range(10) if x!=y]
    assert [i for i,r in enumerate(mat) if int(r[0],16).bit_count()>=112]==[60]
    z=roots[60]
    assert z[:3]==['T','J',[927,535,768,512]]
    if redo:
        pieces,holes=generate()
    else:
        sample=next(rows('pair-keys'))
        pieces=sample['pieces'][:143]
        holes=list(map(int,sample['garbage'][:75]))
    assert len(pieces)==143 and len(holes)==75
    left = ('O',(927,535,771,515))
    right = ('O',(927,535,768,512,768,768))
    yes = {47,57,67}
    wins=defaultdict(set)
    tasks={}
    total=0
    for xy,(tag,steps,found,nodes,visits) in zip(ws,rows('pair-out'),strict=True):
        assert str(xy)==tag and len(steps)==137
        identical=[]
        for moves,ends in found:
            first=(moves[0][0],tuple(moves[0][1]))
            identical.append([[[p,b] for p,b,key in moves],sum(1<<us.index(u) for u,key in ends)])
            for u,key in ends:
                wins[first].add((xy,u))
                if first==(left if xy in yes else right) and (xy,u) not in tasks:
                    keys=steps+[m[2] for m in moves]+([key] if key else [])
                    tasks[xy,u]=trace(pieces, holes, xy, u, keys)
        expected=[[route,m] for route,at,table in z[3] for w,m in table if w==xy]
        assert sorted(identical)==sorted(expected)
        total+=len(found)
    allwins=set.union(*wins.values())
    assert set(tasks)==allwins and len(tasks)==112
    assert len(wins[right])==108 and len(wins[left])==34
    assert allwins-wins[right]=={(47,'O'),(57,'O'),(57,'J'),(67,'J')}
    middle=('O',(927,535,816,560))
    for xy,allowed in ((47,{left}),(40,{right}),(7,{middle,right})):
        assert {a for a,w in wins.items() if (xy,'O') in w}==allowed
    print('new pairs',len(ws),'native paths',total,'first actions',len(wins))
    print('extra',sorted(allwins-wins[right]))
    results=[]
    for signal in (lambda w:(), lambda w:w[1], lambda w:(w[0]//10,w[1]), lambda w:(w[0]%10,w[1]),
                   lambda w:w[0] in yes):
        groups=defaultdict(set)
        for world in allwins:
            groups[signal(world)].add(world)
        results.append(sum(max(len(s & v) for v in wins.values()) for s in groups.values()))
    print('none U AU BU predicate',*results)
    assert results==[108,108,108,108,112]
    if redo:
        with open('target/pair-keys','w') as out:
            for v in tasks.values():
                print(json.dumps(v,separators=(',',':')),file=out)
        run('verify','pair-keys','pair-traces')
    locks=0
    for task,record,(tag,seq,end) in zip(tasks.values(),rows('pair-keys'),rows('pair-traces'),strict=True):
        assert task==record and tag==task['tag'] and len(seq)==len(task['keys'])==143
        assert seq[136][7]==0 and seq[137][1]==9 and seq[137][0]==72 and end[0]==77
        assert seq[137][2][:4]==z[2] and seq[137][6]=='O'
        assert seq[137][3:6]==['J','O',list('SLTZ'+tag[-1])]
        assert task['keys'][136:138]==['Hrrrr<r!', 'llll!' if int(tag[:2]) in yes else 'rrrr!']
        assert seq[137][7]==0 and all(step[8]==1 for step in seq[138:])
        b=list((left if int(tag[:2]) in yes else right)[1])
        assert seq[138][2]==b+[0]*(15-len(b))
        locks+=len(seq)
    print('verified from spawn',len(tasks),'locks',locks)
    for xy in (47,57,67,40,7):
        for u in us:
            if (xy,u) in tasks:
                print(xy,u,*tasks[xy,u]['keys'][136:])
