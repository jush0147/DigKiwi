"""Derive decision inputs, isolated from the actual continuation. Pre-filter only for the archive study."""
import json,lzma,sys
from pathlib import Path
from collections import Counter

def extract(files,tag):
    stats=Counter()
    rows=[]
    for file in files:
        count=0
        with lzma.open(file,'rt') as fp:
            for line in fp:
                d=json.loads(line)
                if "status" in d:
                    assert d["status"] in ("finish","limit","topout","no_move")
                    count+=1
                    stats['games']+=1
                    continue
                o=d['observation']
                stats['positions']+=1
                if o['locked'] and last["garbage_rows"]<9==o['garbage_rows']:
                    assert last['remaining']==o['remaining']
                    stats['returns']+=1
                    g=last['garbage_rows']
                    if g in (3,4,5):
                        stats['window']+=1
                        if any(last["rows"][g+5:]):
                            stats["too_high"]+=1
                        elif last["hold"] is None:
                            stats['empty_hold']+=1
                        else:
                            assert not any(last['rows'][g+5:])
                            holes=[1023^r for r in reversed(last['rows'][:g])]
                            assert all(h.bit_count()==1 for h in holes)
                            holes=''.join(str(h.bit_length()-1) for h in holes)
                            tape=last['hold']+last['current']+''.join(last['next'])
                            n=last['locked']
                            k=(n+7)%7
                            q=''.join(sorted(set('IOTSZJL')-set(tape[7-k:])))
                            assert len(q)==7-k
                            stats['eligible']+=1
                            stats['g'+str(g)]+=1
                            rows.append(dict(id=f"{file.stem}.{count}.{n}",holes=holes,
                                     pile=last['rows'][g:g+5],tape=tape,q=q))
                last=o
    Path('target').mkdir(exist_ok=True)
    Path('target/'+tag+'.jsonl').write_text(''.join(json.dumps(x,separators=(',',':'))+'\n' for x in rows))
    print(tag,dict(stats))
if __name__=='__main__':
    if len(sys.argv)==1:extract([Path('../bag_certificates/'+x+'.xz') for x in ('trial','obs')],'old')
    else:extract([Path(sys.argv[1])],sys.argv[2])
