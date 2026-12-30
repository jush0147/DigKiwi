"""Check all landing witnesses with the independent movement implementation."""
from pathlib import Path
from collections import Counter
import csv,sys,json,gzip
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'attainable'))
from second import Replay

def regular(state):
    return [sum(v<<x for x,v in enumerate(row))for row in reversed(state.matrix[:-state.g])]
def check(o,steps):
    state=Replay(o)
    hold=o['hold']
    for p,s in zip([o['current'],*o['next']],steps):
        assert len(s['keys'])<=40
        hold=state.play(p,hold,s)
    cap=regular(state)
    while cap and not cap[-1]:cap.pop()
    return '/'.join(map(str,[o['remaining']-state.remaining,state.g,hold,*cap]))
def check_opening(dst):
    d=json.loads((dst/'diamond.json').read_bytes())
    state=Replay(d['o'])
    src=d['first']+d['second']
    j=0
    hold=None
    for s in d['prefix']:
        p=src[j]
        j+=1
        if s['keys'][0]=='Hold'and hold is None:
            hold=src[j]
            j+=1
        hold=state.play(p,hold,s)
    u=d['root']
    assert regular(state)==u['rows'][u['garbage_rows']:]
    assert state.g==u['garbage_rows']and state.remaining==u['remaining']
    assert hold==u['hold']and src[j:j+6]==u['current']+''.join(u['next'])
    for case in d['cases']:
        assert len({check(case['state'],p['steps'])for p in case['paths']})==1
    return len(d['prefix'])+4*len(d['cases'])

def run(raw,dst):
    # Both demonstrations have the same occupied cells column by column.
    m=json.loads((dst/'access.json').read_bytes())
    assert len({check(m['o'],[s])for s in m['examples']})==1
    data=json.loads(raw.read_bytes())
    assert len(data['rows'])==4662
    last=None
    count=0
    joint=Counter()
    for row,test in zip(data['rows'],data['proofs'],strict=True):
        i,t,target,paths=test
        assert row[:3]==test[:3]and row[7]==len(paths)
        if last!=i:
            game=[json.loads(x)for x in gzip.open(HERE.parent/'return_path/blind'/f'{i:02}.jsonl.gz')]
            last=i
        o=game[t]['observation']
        joint[row[3],row[4]]+=1
        for pair in paths:
            assert len(pair)==2
            g=o['garbage_rows']
            steps=[]
            for p,keys,pts,cap in pair:
                dig=int(min(y for y,x in pts)<g)
                steps.append(dict(piece=p,keys=keys,cells=pts,digs=dig,cap=cap))
                g-=dig # No first refill from nine garbage rows.
            assert check(o,steps)==target
            count+=1
    with (dst/'targets.csv').open('w')as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['i','t','endpoint','ordinary','digs','projected','supported','routes','firsts'])
        w.writerows(data['rows'])
    (dst/'paths.json.gz').write_bytes(gzip.compress(json.dumps(data['proofs'],separators=(',',':')).encode(),mtime=0))
    stats=dict(targets=len(data['rows']),routes=count,external_locks=count*2,synthetic_locks=2,opening_and_diamonds=check_opening(dst),
               joint=sorted(joint.items()))
    for n,k in enumerate(['casts','supported','solutions','firsts'],5):
        values=[row[n]for row in data['rows']]
        stats[k]=dict(total=sum(values),histogram=dict(sorted(Counter(values).items())))
    (dst/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(count,'route witnesses checked')
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
