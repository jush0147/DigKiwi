"""Cross-check every action with #329's separate rounded backup."""
import sys,gzip,json
from pathlib import Path

here,prior=map(Path,sys.argv[1:])
def rows(d):
    return list(map(json.loads,gzip.open(d/'values.gz')))
def index(z):
    return z['i'],z['t']

a,b=rows(here),rows(prior)
assert len(a)==len(b)==len(set(map(index,a)))
q=json.loads((prior/'rounded.json').read_bytes())['rows']
assert list(map(index,q))==[index(z) for z in b if z['scores'][3]]
ref={index(z):z for z in q}
total=0
for z,y in zip(a,b,strict=True):
    for k in ['i','t','wide','o']:assert z[k]==y[k]
    moves=ref.get(index(z),{}).get('moves',{})
    expected={k:v[-1]for k,v in moves.items()if v[-1]}
    assert set(expected)=={k for k,v in y['arms'].items()if v[-1]}
    assert z['full'].get('costs',{})==expected
    assert bool(expected)==(z['lazy']['move'] is not None)
    if expected:assert expected[z['lazy']['move']]==max(expected.values())
    total+=len(expected)
bad=[z for z in q if any(p[4]==z['values'][4] and p[-1]<z['values'][-1]for p in z['moves'].values())]
out=dict(queries=len(a),positive=len(q),positive_actions=total,delayed_tie_risk=bad)
print('checked',len(a),len(q),total,len(bad))
(here/'checked.json').write_text(json.dumps(out,indent=2)+'\n')
