"""Check deterministic outputs separately from development timings."""
from game_data import games
from report import times
import sys,json
a=list(map(json.loads,open('results/small.jsonl')))
b=list(map(json.loads,open(sys.argv[1])))
ms=[v.pop('ms')for v in a]
assert a==b
sw=[]
for (i,s,tr,e,rows),v in zip(games(),a,strict=True):
    assert i==v['i']
    guard=next((p for r in rows for p in r['certs']if p['full']),None)
    assert bool(guard)==bool(v['action'])
    if guard:
        assert guard['keys']==v['action']['keys']
        assert guard['deadline']-guard['h']==v['action']['t']
        sw.append(i)
print(json.dumps(dict(switches=sw,nodes=sum(x['nodes']for x in a),
         queries=sum(x['n']for x in a),msPerStart=times(ms)),indent=2))
