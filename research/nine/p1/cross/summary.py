from second import *
def read(file):
    return {t['case_id']:t for t in map(json.loads,(dev/(file+'.jsonl')).read_text().splitlines())}
def solve(cert):
    if cert['status']=='UNSAT':
        assert cert['lb_cert']>cert['k_window'] and not cert['ceiling_touched'] and not cert['bfs_overflow']
        return None
    assert cert['status']=='FOUND' and cert['stacker_replay']=='PASS'
    return [[{'L':'Left','R':'Right','180':'Rot180','HOLD':'Hold'}.get(k,k) for k in step] for step in cert['witness_inputs']]
def policy(o,actions):
    assert actions
    nodes=s.compile_tree(s.support(o),actions)
    for w,path in actions.items():
        t=s.replay(o,nodes,w)
        assert t['success'] and t['commands']==path
    return dict(nodes=nodes,events=list(actions),L=len(actions),fallback='HD each turn from missing observation until finish or lock 8, zero credit')
second=load(dev/'second.json')
after=read('second-out')
four=read('four-out')
summary=[]
for i in range(1,25):
    o,paths,row=get(i)
    row['denom']=len(row['status'])
    row['finite_U']=sum(v!='UNSAT' for v in row['status'].values())
    summary.append(row)
    if not paths:
        assert row['finite_U']==0
        continue
    log=load(here/f'layers-dev-{i}.json')
    root=move(log['raw'])
    compatible={}; continuation={}; other={}
    for w,p in paths:
        a=advance(o,root,w[0])
        if a!=advance(o,p[0],w[0]):
            assert i==4 and solve(four['fixed4-'+w]) is None
            other[w]=p
            continue
        compatible[w]=[root]+p[1:]
        turn=next(t for t in second if t['id']==i and t['reveal']==w[0])
        assert turn['public']==a and w in turn['events']
        suffix=p[2:] if turn['same'] else solve(after[f'{i}-{w}'])
        if suffix:continuation[w]=[root,turn['pick']]+suffix
        else: assert i==4 and w in ['LI','SI','TI']
    row.update(first=policy(o,compatible),two=policy(o,continuation),search=log['summary'])
    for turn in second:
        if turn['id']==i:
            assert row['two']['nodes'].setdefault(turn['reveal'],turn['pick'])==turn['pick']
    for policy_name in ('first','two'):
        pol=row[policy_name]
        assert {w for w in row['status'] if s.replay(o,pol['nodes'],w)['success']}==set(pol['events'])
    if other:
        row.update(alternative=policy(o,other),first_U=4,two_U=1)
        assert row['first']['L']==4 and row['two']['L']==1 and row['finite_U']==7
    print(i,row['first']['L'],row['two']['L'],row['finite_U'],row['denom'])
assert sum(len(t['status']) for t in summary)==431
assert len(second)==18 and len(after)==13
(dev/'summary.json').write_text(json.dumps(summary,indent=1)+'\n')
