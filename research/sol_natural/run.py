"""Sol natural P1. Execute one panel entry at a time in its own working directory."""
import json,hashlib,sys,os,subprocess,resource,time,tempfile
from collections import defaultdict,Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'sol_exchange'))
from join import validate,best
from check import BAG,lock,support,replay,compile_tree
from exchange import bits,request,keys,write
N='082eacb777798609345c65c225ea1030fdbd1e2e'
A='19a868bfb4225fe4b7a04bf3498a43441ad91cbb'
assert __debug__ and not any(k.startswith(('NINE_','P1_')) for k in os.environ)


def panel(split):
    def read(path):
        return subprocess.check_output(['git','show',N+':research/p1_shared/'+path],cwd=HERE)
    name=f'panel_v1_{split}24.jsonl'
    b=read(name)
    assert hashlib.sha256(b).hexdigest()+'  research/p1_shared/'+name in read('SHA256SUMS.txt').decode()
    rows=list(map(json.loads,b.splitlines()))
    assert len(rows)==24
    for i,a in enumerate(rows,1):
        assert a['split']==split and a['source_index']==i
        assert a['source_seed']==(2026120000 if split=='dev' else 2026121000)+i
        assert a['generator_policy']=='bc4_beam24_det_v1'
    return rows


def entry(a):
    e=a['entry']
    n,g,r=e['pieces_locked_n'],e['g_vis'],e['r_true']
    assert a['prefix_replay_verified'] and n==len(a['prefix_inputs'])
    assert e['w_true']==161-n-r and r-g==e['unspawned_garbage']
    assert (r==g)==bool(a['source_index']%2) and 4<=g<=6
    assert e['deadline_row']=='.'*10 and e['cap_h']<=3
    o=dict(board_bottom_up=e['board_rows_bottom_up'],hold=e['hold'],garbage=g,
           current_and_next_five=e['current_and_next_5'],bag_mask=e['bag_mask'],
           revealed=n+7,deadline=' '*10)
    assert bits(o['board_bottom_up'])==e['board_rows_u16']
    assert o['current_and_next_five']==e['current']+''.join(e['next_5'])
    assert support(o)==e['support_2reveal'] and len(support(o))==e['support_2reveal_denom']
    return o


def advance(o,action,c):
    q=o['current_and_next_five']
    rows,h=lock(o['board_bottom_up'],o['hold'],q[0],action)
    bit=1<<BAG.index(c)
    assert bit&o['bag_mask']
    return dict(o,board_bottom_up=rows,hold=h,current_and_next_five=q[1:]+c,
                bag_mask=(o['bag_mask']^bit) or 127,revealed=o['revealed']+1,
                garbage=sum('G' in row for row in rows))


def nine(o,work,budget):
    obs={k:o[k] for k in ['board_bottom_up','hold','garbage','current_and_next_five','bag_mask']}
    result=subprocess.run(['prlimit','--as=805306368','--cpu=19:20','--',
         work/'trace/release/examples/cross_trace'],cwd=work/'a',text=True,
         env=dict(os.environ,NINE_LAYER='M',P1_TARGETS='[]'),input=json.dumps(obs),capture_output=True,check=True)
    tags=defaultdict(list)
    for line in result.stderr.splitlines():
        k,v=line.split(' ',1)
        tags[k].append(json.loads(v))
    layer,=tags['LAYER']
    d=json.loads(result.stdout)
    action=keys(d['path'])[:-1]
    assert action[-1]=='HD'
    scores={}
    for root in layer.get('roots',[]):
        sc=root['scores']
        m=len(sc)
        k=(m+2)//3
        mean=sum(sc)//m
        tail=sum(sorted(sc)[-k:])//k
        weighted=(7*mean+3*tail)//10
        assert [root['id'],weighted] in layer['rank']
        hits=[j for j,v in enumerate(sc) if root['finished']>>j&1 and v//1000<=budget]
        scores[root['id']]=dict(mean=mean,tail=tail,weighted=weighted,hits=hits)
    if scores:
        assert min(scores,key=lambda k:(scores[k]['weighted'],k))==layer['pick']
    return dict(obs=obs,action=action,decision=d,layer=layer,roots=tags['ROOT'],scores=scores)


def query(reqs,work):
    if not reqs:
        return []
    with tempfile.TemporaryDirectory() as tmp:
        inp,out=Path(tmp)/'in',Path(tmp)/'out'
        write(inp,reqs)
        subprocess.run(['prlimit','--as=1073741824','--',work/'n/target/release/examples/wp_p1_contract_audit',
                        '--eval-jsonl',inp,out,'1500'],capture_output=True,check=True)
        return list(map(json.loads,out.read_text().splitlines()))


def solve(o,prior,actions,work):
    # Only inherit UNSAT from a less restricted problem. Reuse a witness
    # when post-lock state and Hold match, irrespective of input spelling.
    qs=[]
    table={}
    for s in support(o):
        old=prior.get(s)
        if old and old['status']=='UNSAT':
            table[s]=dict(status='UNSAT',reason='parent')
            continue
        prefix=actions(s)
        state=o
        for j,a in enumerate(prefix):
            state=advance(state,a,s[j])
        if old and old['status']=='FOUND':
            ref=o
            for j,a in enumerate(old['path'][:len(prefix)]):
                ref=advance(ref,a,s[j])
            if state==ref:
                table[s]=dict(status='FOUND',reason='same state',path=prefix+old['path'][len(prefix):])
                continue
        qs.append(request(s,state['board_bottom_up'],state['hold'],state['current_and_next_five']+s[len(prefix):]))
    for q,c in zip(qs,query(qs,work),strict=True):
        s=q['case_id']
        path=validate(q,c)
        t=table[s]=dict(status=c['status'],query=q,cert=c)
        if path:
            t['path']=actions(s)+path
        elif c['status']=='UNSAT':
            assert c['lb_cert']>q['k_window'] and not c['ceiling_touched'] and not c['bfs_overflow']
    return table


def live(o,path,s,supply):
    # Any new holes are below the remaining original garbage. Substitute
    # alternating columns; verify translation after each lock through the last dig.
    rows=o['board_bottom_up']
    h=o['hold']
    flat=rows
    q=o['current_and_next_five']+s
    shift=0
    trace=[]
    for i,action in enumerate(path):
        g=sum('G' in r for r in flat)
        assert g>0
        after,h2=lock(rows,h,q[i],action)
        flat,h=lock(flat,h,q[i],action)
        assert h==h2 and after[shift:]==flat and after[:shift]==rows[:shift]
        count=sum('G' in r for r in after)
        dug=g+shift-count
        lines=(4+sum(r.count('.') for r in after)-sum(r.count('.') for r in rows)+10*(len(rows)-len(after)))//10
        assert 0<=dug<=1 and dug<=lines
        add=min(supply,9-count if lines==0 else int(dug and count<3))
        rows=after
        for _ in range(add):
            x=(rows[0].index('.')+1)%10 if rows and 'G' in rows[0] else 0
            rows=['G'*x+'.'+'G'*(9-x)]+rows
        shift+=add
        supply-=add
        if len(rows)>=19:
            return None
        trace.append([dug,lines,add,len(rows)])
    assert not any('G' in r for r in flat)
    return trace


def policy(o,table,prefix,supply):
    paths={s:v['path'] for s,v in table.items() if v['status']=='FOUND'}
    selected=best(paths,0)
    nodes=compile_tree(support(o),selected)
    for k,v in prefix.items():
        assert nodes.setdefault(k,v)==v
    played={}
    for s in support(o):
        if s not in selected:
            continue  # HD fallback receives no credit, even if it happens to win.
        run=replay(o,nodes,s)
        if s in selected:
            assert run['commands']==selected[s] and run['success']
        if run['success']:
            assert table[s]['status']!='UNSAT'
            played[s]=live(o,run['commands'],s,supply) if supply else []
    return dict(nodes=nodes,fallback='HD to deadline or clear',events=played,L=len(played),
                U=sum(v['status']!='UNSAT' for v in table.values()),
                live_L=sum(x is not None for x in played.values()) if supply else None)


def compute(a,work):
    o=entry(a)
    supply=a['entry']['unspawned_garbage']
    free=solve(o,{},lambda s:[],work)
    initial=policy(o,free,{},supply)
    result=dict(id=a['case_id'],e=a['entry'],free=initial,free_table=free)
    if initial['U']==0:
        return result
    root=nine(o,work,8)
    act=root['action']
    one=solve(o,free,lambda s:[act],work)
    first=policy(o,one,{'':act},supply)
    second={c:nine(advance(o,act,c),work,7) for c in sorted({s[0] for s,v in one.items() if v['status']!='UNSAT'})}
    picks={c:t['action'] for c,t in second.items()}
    two=solve(o,one,lambda s:[act,picks[s[0]]],work)
    fixed=policy(o,two,{'':act,**picks},supply)
    return dict(result,root=root,one_table=one,two_table=two,first=first,two=fixed,second=second)


if __name__=='__main__':
    work,split,i=sys.argv[1:]
    row=panel(split)[int(i)-1]
    start=time.monotonic()
    r=compute(row,Path(work).resolve())
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    r.update(cpu=time.process_time()+u.ru_utime+u.ru_stime,wall=time.monotonic()-start,
             rss=max(u.ru_maxrss,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    print(r['id'],[(k,r[k]['L'],r[k]['U']) for k in ['free','first','two'] if k in r],r['cpu'],flush=True)
    import gzip
    with gzip.open(HERE/'data'/f'{split}{int(i):02}.json.gz','wt') as f:
        json.dump(r,f,separators=(',',':'))
