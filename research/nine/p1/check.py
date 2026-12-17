"""Check policy information sets, replay archived openings, and reconcile traces."""
from export_case import here, bin, read, json, sha, subprocess, same
from itertools import product
from collections import Counter
import csv
assert __debug__

def load(name):
    return json.loads((here/(name+'.json')).read_text())

def key(x):
    return x['pick'],x['order'],x['head']

case=load('case')
assert all(sha(k)==v for k,v in case['hashes'].items())
pieces="IOTSZJL"
policies=case['policies']
assert Counter(map(key,policies))==Counter(product([28,40],['IS','SI'],pieces))
assert Counter(x['reason'] for x in load('negative'))=={'geometry':2,'air-superset':7}
for file,status,n in [('negative','UNSAT',9),('positive_controls','FOUND',19)]:
    rows=load(file)
    assert len(rows)==n and Counter(map(key,rows))==Counter(key(x) for x in policies if x['status']==status)
    for row in rows:
        assert row['status']==('UNSAT' if n==9 else 'UNKNOWN')
        assert row['req']['stream']==list(case['history'][7:]+row['order']+row['head'])
choices={}
for x in policies:
    p,o,c=key(x)
    assert x['mass']=='1/14'
    assert (x['status']=='FOUND')==(o=='SI' or (p==40 and c not in 'OS'))
    assert (x['residual'],len(x['actions']))==(('finish',9) if x['status']=='FOUND' else ('fallback',3))
    for k,a in enumerate(x['actions']):
        assert choices.setdefault((p,k,(o+c)[:k]),a)==a
traces={k:load('trace-'+str(k)) for k in (0,5,87,88,89)}
for p,o in product([28,40],['IS','SI']):
    data=read(f"extra-{p}-{int(o=='IS')}.gz")
    assert same(data[6],case['entry'])
    assert [x['draws'] for x in data[6:10]]==[12,13,14,15]
    assert [x['path'] for x in data[6:9]]==[choices[p,k,o[:k]] for k in range(3)]
    for path in {data[6]['path'],traces[5 if p==40 else 0]['decision']['path']}:
        data[6]['path']=path
        raw=''.join(json.dumps(t)+'\n' for t in data)
        subprocess.run([bin/'astra_9l','--replay'],input=raw.encode(),check=True)
def scores(t):
    return next(x['scores'] for x in t['layer']['roots'] if x['id']==40)
base=traces[0]
worlds=[1,3,7,9,11,13,15,17]
for k,t in traces.items():
    assert t['layer']['queues']==base['layer']['queues']
    restore=k in (5,88)
    assert t['layer']['rank'][:2]==([[40,9103],[28,9669]] if restore else [[28,9669],[40,9669]])
    assert scores(t)==[9014 if i%2==0 or (restore and i in worlds) else 10022 for i in range(18)]
    if k>=87:
        controls=[e for e in t['events'] if e['stage']=='rank-control']
        assert sorted(e['w'] for e in controls)==list(range(18))
        assert sorted(e['w'] for e in controls if e['match'])==(worlds if restore else [])
assert sorted(set(e['w'] for e in base['events']))==worlds
targets=load('targets')
assert all(t[:5]==targets['I'][:5] for t in targets.values())
with (here/'loss.csv').open('w') as f:
    csvout=csv.writer(f,lineterminator='\n')
    csvout.writerow(['world','order','head','depth','digs','setups_total','rank','width','score','cut','before','restored'])
    for w in worlds:
        q=''.join(pieces[i] for i in base['layer']['queues'][w])
        assert q[6:8]=='IS' and q[8] in targets
        events=[e for e in base['events'] if e['w']==w]
        assert [e['depth'] for e in events if e['stage']=='expand']==[1,2,3,4]
        assert [e['rank'] for e in events if 'rank' in e]==[1,36,36,40,88]
        a=events[-1]
        assert (a['stage'],a['depth'],a['d'],a['score'],a['cut'],a['width'])==('bucket',5,2,1273,1243,72)
        assert [e['depth'] for e in traces[5]['events'] if e['w']==w and e['stage']=='expand']==list(range(1,9))
        csvout.writerow([w,q[6:8],q[8],5,2,3,88,72,1273,1243,scores(base)[w],scores(traces[5])[w]])
print('OK: 2 x 14 leaves, 4 openings, 8 lost worlds, 3 rank controls')
