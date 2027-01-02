"""Post hoc discovery. Keep every historical query with a strict need for earlier S."""
import sys,json
from collections import Counter
from symbols import ALL,describe,analyze,expand,emit

mask=ALL
rows=[]
for z in map(json.loads,sys.stdin):
    o,t=z['o'],z['result']
    worlds=list(expand(o,z['items'],t,Counter()))
    good=analyze(worlds,t)
    mask &= good
    rows.append(dict(source=z['source'],i=z['i'],t=t['t'],**describe(good)))
emit(sys.argv[1],rows)
print(json.dumps(dict(affected=len(rows),minimum=Counter(r['k']for r in rows),
    extra=sum(bool(r['extra'])for r in rows),common=describe(mask)),indent=2))
