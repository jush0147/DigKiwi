"""Read all registered paired games and require every eligible window."""
import json,gzip
from pathlib import Path

def eligible(o,k):
    g=o['garbage_rows']
    return o['hold']and 3<=g<=5 and o['remaining']>=10 and o['locked']+g+3<=240 and k['action']=='play'

def games(folder=Path('blind'),ids=None):
    seeds=json.load(open('blind/draw.json'))['seeds']
    assert len(set(seeds))==len(seeds)==128
    for i in range(len(seeds)) if ids is None else ids:
        *tr,end=map(json.loads,gzip.open(folder/f'{i:02d}.jsonl.gz'))
        data=json.load(gzip.open(folder/f'{i:02d}.json.gz'))
        assert end['strategy']=='wide' and end['source']=='reject' and end['bound']is None
        assert end['limit']==240
        if folder==Path('blind'):assert end['seed']==seeds[i]
        times=[t for t,r in enumerate(tr)if eligible(r['observation'],r['decision'])]
        assert times==[v['t']for v in data]
        first=next((v['t']for v in data if len(v['pairs'])>1),None)
        assert [v['t']for v in data if 'policies'in v]==([] if first is None else [first])
        yield i,tr,end,data,first
