"""Only the fixed Neon development split. No simulator seed or prefix in any Nine input."""
from layers import *
import hashlib
dev=here/'dev'
def readfile(file,digest):
    p=work/file
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    return list(map(json.loads,p.read_text().splitlines()))
panel=readfile('dev','df53df3dc1f0a8c2afe4f68fc445bab1e3b960b1458203201288cbc959bad394')
queries=readfile('queries','bd35ec88bd6216a7f9fe275cfd89370fecf40f60323b4c1c2790c34f32a357b1')
certs=readfile('certs','3fd09b377a0cf159ac44aaa0c5cfeeaf0610e85ed74d7bad9414511349ed550b')
assert len(panel)==24 and len(queries)==len(certs)==455
def get(i):
    a=panel[i-1]
    assert a['source_index']==i and a['split']=='dev' and a['prefix_replay_verified']
    e=a['entry']
    g=e['g_vis']; n=e['pieces_locked_n']
    assert a['source_seed']==2026120000+i and e['w_true']==161-n-e['r_true']
    assert e['r_true']==g+e['unspawned_garbage'] and e['deadline_row']=='.'*10
    assert (e['r_true']==g)==bool(i%2)
    o=dict(board_bottom_up=e['board_rows_bottom_up'],hold=e['hold'],current_and_next_five=e['current_and_next_5'],
           bag_mask=e['bag_mask'],revealed=n+7,deadline=' '*10,garbage=g)
    r=bits(o['board_bottom_up'])
    assert r+[0]*(20-len(r))==e['board_rows_u16']
    support=s.support(o)
    assert set(support)==set(e['support_2reveal']) and len(support)==e['support_2reveal_denom']
    paths=[]; status={}
    for q,t in zip(queries,certs):
        if not q['case_id'].startswith(a['case_id']) or q['k_window']!=8:continue
        assert q['case_id']==t['case_id'] and q['board_rows_bottom_up']==o['board_bottom_up']
        assert q['hold']==o['hold'] and q['garbage_rows']==g
        k=q['case_id'][-2:]
        assert q['queue']==list(o['current_and_next_five']+k)
        status[k]=t['status']
        if t['status']=='FOUND':
            assert t['stacker_replay']=='PASS'
            actions=[[{'L':'Left','R':'Right','180':'Rot180','HOLD':'Hold'}.get(v,v) for v in p] for p in t['witness_inputs']]
            rows,h=o['board_bottom_up'],o['hold']
            for p,c in zip(actions,q['queue']):rows,h=s.lock(rows,h,c,p)
            assert all('G' not in row for row in rows)
            paths.append((k,actions))
        elif t['status']=='UNSAT':
            assert t['lb_cert']>8 and not t['ceiling_touched'] and not t['bfs_overflow']
    assert set(status)==set(support)
    return o,paths,dict(id=i,g=g,n=n,r=e['r_true'],w=e['w_true'],status=status)
if __name__=='__main__':
    for i in map(int,sys.argv[3:]):
        o,paths,row=get(i)
        if paths:analyze('dev-'+str(i),o,paths)
