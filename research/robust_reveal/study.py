"""All registered windows. Scores use only admissible route supports, never actual outcomes."""
from records import games,emit
from cuts import analyze
import sys,time,gc,json
from pathlib import Path

def run(z,t):
    assert z['t']==t['t']
    items=z['items']
    data=dict(i=z['i'],t=t['t'],g=t['g'],unit=t['unit'],paths=z['paths'],entries=len(items))
    costs=dict(i=z['i'],t=t['t'],pathsMs=z['elapsed'])
    for key in ['loose','both']:
        start=time.perf_counter()
        if key=='both' and t['best'][0]==0:
            data[key]=data['loose']
        else:
            try:
                v=analyze(t['g'],items,limit=1500000,dual=key=='both')
                data[key]=v
                if not v:assert not t['head']
                else:
                    assert set(v['keys'])=={m for m,s in t['head']}
                    if key=='loose':assert [v['low'],v['full']]==t['best'][5:7]
                    else:assert v['full']==t['best'][8]
            except OverflowError as e:
                if str(e)!='diagram limit':raise
                data[key]=None
                gc.collect()
        costs[key+'Ms']=(time.perf_counter()-start)*1000
    return data,costs

if __name__=='__main__':
    out=Path(sys.argv[1])
    times=[]
    for i,end,obs,trials in games():
        for t in trials:
            z=json.loads(next(sys.stdin))
            assert z['i']==i
            data,cost=run(z,t)
            print(json.dumps(data,separators=(',',':')))
            times.append(cost)
    assert not sys.stdin.read().strip()
    emit(out/'bench.csv',times)
