"""Only the observed zero-clear outcome, no revealed hole or piece."""
from pathlib import Path
from collections import Counter
import json,lzma,sys

def rows(files):
    stats=Counter()
    for f in files:
        index=0
        with lzma.open(f) as src:
            for line in src:
                x=json.loads(line)
                if "status" in x:
                    index+=1
                    stats['games']+=1
                    continue
                o=x['observation']
                stats['locks']+=1
                if o['locked'] and old['garbage_rows']<9==o['garbage_rows']:
                    stats['returns']+=1
                    assert old['remaining']==o['remaining']
                    g=old['garbage_rows']
                    if g in (3,4,5):
                        stats['window']+=1
                        if old['hold']==None:stats['hold']+=1
                        elif any(old['rows'][g+5:]):stats['high']+=1
                        else:
                            t=old['locked']
                            tape=old['hold']+old['current']+''.join(old['next'])
                            q=''.join(sorted(set('IJLOSTZ')-set(tape[7-t%7:])))
                            assert len(q)==7-t%7
                            hs=''.join(str((1023^z).bit_length()-1) for z in old['rows'][:g][::-1])
                            assert len(hs)==g and all((1023^z).bit_count()==1 for z in old['rows'][:g])
                            assert not any(o['rows'][18:])
                            stats[g]+=1
                            yield dict(id=f'{f.stem}.{index}.{t}',holes=hs,pile=old['rows'][g:g+5],tape=tape,q=q,
                                       remaining=o['remaining'],actual=o['rows'][9:18],carry=o['hold'])
                old=o
    print(dict(stats),file=sys.stderr)
if __name__=='__main__':
    for r in rows([Path(f) for f in sys.argv[1:]]):print(json.dumps(r,separators=(',',':')))
