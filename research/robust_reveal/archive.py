"""Development scan, deliberately restricted to boards with multiple openings."""
from cuts import analyze
import sys,json,gc
for z in map(json.loads,sys.stdin):
    r=z['result']
    assert len(r['head'])>1
    row=dict(source=z['source'],i=z['i'],t=r['t'],g=r['g'])
    for mode in ('loose','both'):
        try:
            if mode=='both' and not r['best'][0]:
                row[mode]=row['loose']
                continue
            a=analyze(r['g'],z['items'],600000,mode=='both')
            if mode=='loose':assert [a['low'],a['full']]==r['best'][5:7]
            else:assert a['full']==r['best'][8]
            row[mode]={k:a[k]for k in ('a','k','joint','plan','subset','witness')}
        except OverflowError:
            row[mode]=None
            gc.collect()
    print(json.dumps(row),flush=True)
