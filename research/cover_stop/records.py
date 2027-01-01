"""Read all on-policy windows. Offline evaluators see only each observation."""
import csv,gzip,json
from pathlib import Path
def emit(path,data):
    with open(path,'w')as f:
        writer=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)

def games():
    folder=Path('blind')
    draw=json.load(open(folder/'draw.json'))
    assert draw['freeze']=='06b11adb1cb989f81f60f26b39ad02c8a8dd14c3'
    assert len(draw['seeds'])==len(set(draw['seeds']))==128
    for i,seed in enumerate(draw['seeds']):
        *tape,end=map(json.loads,gzip.open(folder/f'{i:02}.jsonl.gz'))
        assert end['seed']==seed and end['strategy']=='wide' and end['bound']is None
        assert end['limit']==240 and end['source']=='reject'
        obs=[(v['observation'],v['decision']['inputs'])for v in tape if v['decision']['action']=='play']
        eligible=[o['locked']for o,_ in obs if o['hold']and o['remaining']>=10
                  and 3<=o['garbage_rows']<=5 and o['locked']+o['garbage_rows']+3<=240]
        results=json.load(gzip.open(folder/f'{i:02}.json.gz'))
        assert eligible==[v['joint']['t']for v in results]==[v['choice']['t']for v in results]
        yield i,end,obs,results
