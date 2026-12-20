"""Replay the public fallback certificate on every admissible draw pair.
This is a finite movement check on the triggered states, not additional games.
"""
import csv,gzip,json,sys,time
from zipfile import ZipFile
from pathlib import Path
from forms import geometry,PIECES
from study import player,unseen
from rule import Policy,proposal,decision
from draw import N,name

def advance(o,act,draw):
    pieces=[o['current'],*o['next']]
    p=pieces.pop(0)
    h=o['hold']
    if act['inputs'][0]=='Hold':p,h=h,p
    assert p==act['piece']
    cells=geometry(p,act['rotation'])
    col=act['column']
    rows=o['rows'].copy()
    def free(y):
        return all(y+i>=0 and (y+i>=20 or not (rows[y+i]>>(col+j)&1)) for i,j in cells)
    y=20
    while free(y-1):y-=1
    assert y==act['row'] and y+max(i for i,j in cells)<20
    for i,j in cells: rows[y+i]|=1<<(col+j)
    g=o['garbage_rows']
    d=rows[:g].count(1023)
    n=rows.count(1023)
    g-=d
    rem=o['remaining']-d
    rows=[m for m in rows if m!=1023]+[0]*n
    after=min(rem,9 if not n else max(g,3))
    # Fill any extra rows with an arbitrary legal suffix. The solver uses
    # only the six holes that were public at the root.
    while g<after:
        assert rows.pop()==0
        rows.insert(0,1021 if rows[0]==1022 else 1022)
        g+=1
    assert unseen(o)&(1<<PIECES.index(draw))
    return dict(rows=rows,remaining=rem,locked=o['locked']+1,garbage_rows=g,hold=h,
                current=pieces[0],next=pieces[1:]+[draw])

def exercise(o,v,ask):
    pick=proposal(v)
    assert pick
    start=decision(o,pick)
    second={}
    hits=count=0
    for a in range(7):
        mask=v['valid']>>(7*a)&127
        if not mask: continue
        after=advance(o,start,PIECES[a])
        for b in range(7):
            if not mask>>b&1: continue
            count+=1
            policy=Policy(ask)
            policy.initial=o
            policy.valid=v['valid']
            z=after
            for t in range(1,8):
                # Disable incumbent tie preference. No private tape is passed.
                act=policy.respond(z,{'piece':'-', 'column':0,'row':0,'rotation':0})
                if t==1: assert second.setdefault(a,act)==act
                if act is None:break
                draw=PIECES[b] if t==1 else PIECES[(unseen(z)&-unseen(z)).bit_length()-1]
                z=advance(z,act,draw)
                if o['remaining']-z['remaining']==6:
                    hits+=1
                    break
    assert count==v['valid'].bit_count() and hits==pick[7].bit_count()
    return count,hits

def main(folder,solver,raw):
    rows=[]
    with player(solver) as ask:
        z=None if raw else ZipFile(folder/'games.zip')
        logs=None if raw else [json.loads(r) for r in gzip.open(folder/'decisions.jsonl.gz')]
        for i in range(N):
            if raw:
                f=raw/f'{i:03}.json'
                while not f.exists():time.sleep(2)
                log=json.loads(f.read_bytes())
                blob=(raw/name(i,'wide')).read_bytes()
            else:
                log=logs[i]
                blob=z.read(name(i,'wide'))
            g=[json.loads(r) for r in gzip.decompress(blob).splitlines()[:-1]]
            for t,v,m in log['events']:
                if not m: continue
                o=g[t]['observation']
                same=ask(o,g[t]['decision'])
                assert dict(same,us=0)==dict(v,us=0)
                count,hits=exercise(o,v,ask)
                rows.append(dict(i=i,t=t,pairs=count,success=hits))
                break
        if z:z.close()
    with (folder/'witness.csv').open('w') as f:
        writer=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),sum(r['pairs'] for r in rows),sum(r['success'] for r in rows))

if __name__=='__main__':
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]) if len(sys.argv)>3 else None)
