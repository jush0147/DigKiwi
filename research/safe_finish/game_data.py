"""Same 160 starts for every policy. No opening exclusions after the draw."""
import json,gzip
from pathlib import Path
src=Path("blind")

def games(folder=src,ids=None):
    seeds=json.load(open(src/'draw.json'))['seeds']
    assert len(seeds)==len(set(seeds))==160
    for i in (range(len(seeds)) if ids is None else ids):
        *rows,end=map(json.loads,gzip.open(folder/f'{i:02d}.jsonl.gz'))
        data=json.load(gzip.open(folder/f'{i:02d}.json.gz'))
        assert end['strategy']=='wide'and end['source']=='reject'and end['bound']is None
        assert end['limit']==240 and end['pieces']==len(rows)
        if folder==src:assert end['seed']==seeds[i]
        selected=[]
        for t,row in enumerate(rows):
            o=row['observation']
            assert o['locked']==t
            if (o['hold'] and 3<=o['remaining']==o['garbage_rows']<=8 and t+o['remaining']<=240
                and row['decision']['action']=='play'):selected.append(t)
        assert selected==[v['t']for v in data]
        yield i,end['seed'],rows,end,data
