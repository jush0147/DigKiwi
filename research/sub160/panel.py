"""Check the historical audit witness and the D159 distribution in 870 selected games."""
import argparse
from collections import Counter
import csv
import gzip
import io
import json
from pathlib import Path
import subprocess

from fit import source,PANEL
from score import stop,base
from draw import HERE


def audit(directory,out):
    rows=list(csv.DictReader(io.StringIO(source('games.csv').decode())))
    assert len(rows)==len({r['seed'] for r in rows})==870
    assert sum(int(r['pieces'])<=170 for r in rows)==31
    stats={'D159':Counter(r['d159'] for r in rows),
           'stage_at_95':Counter(r['stage'] for r in rows if int(r['d159'])>=95),
           'selection':Counter(r['selection'] or r['history'] for r in rows)}
    *ref,end=map(json.loads,gzip.decompress(subprocess.check_output(
        ['git','show',PANEL+'best-B.jsonl.gz'])).splitlines())
    assert end['seed']=='14235046517448194451' and end['pieces']==164
    games=[]
    for a in ['wide','carry']:
        *moves,result=map(json.loads,subprocess.check_output([
            directory/'digkiwi-play','--strategy',a,'--seed',end['seed'],'--trace']).splitlines())
        if a=='wide':
            assert len(moves)==len(ref)
            assert all(dict(x,wall_us=0)==dict(y,wall_us=0) for x,y in zip(moves,ref,strict=True))
        stats[a]=dict(pieces=result['pieces'],status=result['status'],bound159=stop(moves),
                      keys=sum(len(m['decision']['inputs']) for m in moves),
                      digs={t:100-moves[t]['observation']['remaining'] for t in (100,112,140,150,159)})
        games.append(moves)
    t=base.first(*games)
    stats['first_locked']=t
    stats['last_common']=max(i for i,(x,y) in enumerate(zip(*games)) if x['observation']==y['observation'])
    path=out/'carry-on-164.jsonl.gz'
    data=''.join(json.dumps({k:v for k,v in m.items() if k!='wall_us'},separators=(',',':'))+'\n'
                 for m in [*games[1],result])
    path.write_bytes(gzip.compress(data.encode(),mtime=0))
    (out/'panel.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('out',type=Path)
    audit(**vars(p.parse_args()))
