"""Read-only verification of exported bounds. Uses only the frozen Sol checker and files."""
import sys,json,hashlib
from pathlib import Path
assert __debug__
work=Path(sys.argv[1])
sys.path.insert(0,str(work/'s/research/sol_p1'))
from check import lock,replay,support
here=Path(__file__).resolve().parent
def lines(p):return [json.loads(line) for line in p.read_text().splitlines()]
def indexed(name):
    raw=lines(here/(name+'.jsonl'))
    t={r['key']:r for r in raw}
    assert len(t)==len(raw)
    return t
panel=lines(work/'val')
assert hashlib.sha256((work/'val').read_bytes()).hexdigest()=='9b64aef9907d0e3da4404697617612de8e6648ab938a31bda5e7db2a93765152'
records=json.loads((here/'policies.json').read_text())
assert len(records)==len(panel)==24
seven,six,first,second=map(indexed,['seven','six','first','second'])
def excluded(archive,key,r,h,q):
    v=archive[key]
    a,t=v['input'],v['result']
    assert a['case_id']==key and a['board_rows_bottom_up']==r and a['hold']==h
    assert a['garbage_rows']==sum('G' in x for x in r)
    assert a['queue']==list(q) and a['k_window']==len(q)
    if t['status']!='UNSAT':return False
    assert t['case_id']==key and t['k_window']==len(q) and t['lb_cert']>len(q)
    assert not t['bfs_overflow'] and not t['ceiling_touched']
    assert t['substatus'] in ('PROVED_UNSAT_LB_SRC','PROVED_UNSAT_PHYS_1ROW')
    return True
total=[0,0,0]
for n,(r,p) in enumerate(zip(records,panel),1):
    e=p['entry'];o=r['observation']
    assert n==r['id']==p['source_index'] and p['case_id']==r['case_id']
    assert o['board_bottom_up']==e['board_rows_bottom_up'] and o['hold']==e['hold']
    assert o['bag_mask']==e['bag_mask'] and o['revealed']==e['pieces_locked_n']+7
    q=e['current_and_next_5']
    assert o['current_and_next_five']==q and first[str(n)]['input']==o
    ws=support(o)
    assert sorted(ws)==sorted(e['support_2reveal']) and len(ws)==r['N']
    action=first[str(n)]['result']['action']
    rows,h=lock(o['board_bottom_up'],o['hold'],q[0],action)
    impossible={'A':set(),'B':set()}
    for w in ws:
        key=f'{n}-{w}'
        if excluded(seven,key,rows,h,q[1:]+w):
            impossible['A'].add(w);impossible['B'].add(w)
            continue
        a=second[key[:-1]]
        assert a['input']['current_and_next_five']==q[1:]+w[0]
        assert a['input']['hold']==h and a['input']['board_bottom_up']==rows
        b=a['result']['action']
        assert r['B']['nodes'][w[0]]==b
        rows2,h2=lock(rows,h,q[1],b)
        if excluded(six,key,rows2,h2,q[2:]+w):impossible['B'].add(w)
    total[0]+=len(ws)
    for j,mode in enumerate(('A','B'),1):
        policy=r[mode];nodes=policy['nodes']
        assert nodes['']==action and set(nodes)<={w[:k] for w in ws for k in range(3)}
        wins=set(policy['success'])
        assert not wins & impossible[mode]
        assert len(wins)==policy['L']==r['L'+mode]
        assert len(ws)-len(impossible[mode])==policy['U']==r['U'+mode]
        for w in wins:
            assert w in ws and w in nodes and w[0] in nodes
            assert replay(o,nodes,w)['success']
        total[j]+=len(wins)
print('Sol checker replay and certificate linkage passed:',total)
