"""Offline fixed revision bridge. No seed or future in the policy lookup."""
import gzip, hashlib, json, subprocess, sys, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
D=HERE/'data'
sys.path.insert(0,str(HERE.parent/'sol_p1'))
from check import BAG, ROOT, lock, coords, RULES

A='08571af688972fe628c7586aa980dc2104e97715'
N='127774994b92e74cb13a6cf46e7187d7dbddc7d3'
S='5d54654e3bb0908e1baf78297bfe09ddadd5831d'
files={}


def blob(ref,path):
    raw=subprocess.check_output(['git','show',ref+':'+path],cwd=ROOT)
    files[ref+':'+path]=hashlib.sha256(raw).hexdigest()
    return raw


def dump(name,obj):
    (D/name).write_text(json.dumps(obj,indent=2)+'\n')


def board(masks,g):
    rows=[''.join(('G' if i<g else '#') if m>>j&1 else '.' for j in range(10))
          for i,m in enumerate(masks)]
    while rows and rows[-1]=='.'*10:
        rows.pop()
    return rows


def bits(rows):
    assert len(rows)<=20
    return [sum((v!='.')<<j for j,v in enumerate(s)) for s in rows]+[0]*(20-len(rows))


def keys(s):
    return (s[1:-1].split(', ') if s!='[]' else [])+['HD']


def step(rows,h,q,action):
    if not h and action[0]=='Hold':
        return lock(rows,q[0],q[1],action[1:])
    if not h:
        assert 'Hold' not in action
        return lock(rows,'I',q[0],action)[0],None
    return lock(rows,h,q[0],action)


def request(name,rows,h,q):
    g=sum('G' in row for row in rows)
    assert h in BAG and set(q)<=set(BAG) and 0<g<=len(q)
    assert len(rows)<19 and all(len(row)==10 for row in rows)
    return dict(case_id=name,board_rows_bottom_up=rows,garbage_rows=g,hold=h,queue=list(q),
                k_window=len(q),r_true=g,w_true=len(q)-g,suite='finite_fixed_sequence',
                category='archive')


def prefix(case,ts):
    history=case['history']
    assert len(history)==12 and set(history[:7])==set(BAG) and len(set(history[7:]))==5
    rows=board(ts[0]['rows'],9)
    h=None
    j=0
    for i,t in enumerate(ts[:6]):
        assert t['turn']==i and t['draws']==j+6 and t['hold']==h
        assert t['rows']==bits(rows) and t['g']==sum('G' in r for r in rows)
        assert t['cur']+''.join(t['q'])==history[j:j+6]
        last=history[(j+6)//7*7:j+6]
        assert t['mask']==127-sum(1<<BAG.index(p) for p in last)
        if i==5:
            assert all(t[k]==v for k,v in case['entry'].items())
            return rows,h,history[j:]
        assert t['path']==case['replay_only']['prefix'][i]
        a=keys(t['path'])
        empty=h is None and a[0]=='Hold'
        rows,h=step(rows,h,history[j:j+6],a)
        j+=1+empty


def compile_policy(leaves):
    nodes={}
    for p in leaves:
        s=p['order']+p['head']
        assert p['mass']=='1/14'
        for i,k in enumerate(p['actions']):
            key=(i,s[:i])
            assert nodes.setdefault(key,keys(k))==keys(k),'action before reveal'
        if p['residual']=='fallback':
            assert len(p['actions'])==3
            nodes[3,s]=None
    return nodes


def astra():
    def get(name):
        return json.loads(blob(A,'research/nine/p1/'+name+'.json'))
    case=get('case')
    for path,digest in case['hashes'].items():
        assert hashlib.sha256(blob(A,path)).hexdigest()==digest
    for path in ['support/guideline.json','block-stacker/src/ruleset.rs']:
        assert blob(A,path)==blob(S,path)==blob(N,path)
    ts=list(map(json.loads,gzip.decompress(blob(A,'research/nine/layers/rescue/19-M.gz')).splitlines()))
    assert ts[0]['args'][0]==case['replay_only']['seed']
    rows,h,q=prefix(case,ts[1:])
    events={order+p for order in ('IS','SI') for p in BAG}
    assert case['entry']['mask']==9 and q=='JZTOJL'
    checks=get('negative')+get('positive_controls')
    refs={(v['pick'],v['order']+v['head']):v for v in checks}
    assert len(refs)==len(checks)==28
    requests=[]
    results={}
    for pick in (28,40):
        leaves=[p for p in case['policies'] if p['pick']==pick]
        assert len(leaves)==14 and {p['order']+p['head'] for p in leaves}==events
        nodes=compile_policy(leaves)
        for p in leaves:
            s=p['order']+p['head']
            name=f'A-{pick}-{s}'
            b,r=rows,h
            visible=''
            for i in range(9):
                action=nodes[i,visible]
                if action is None:
                    assert i==3 and p['status']=='UNSAT'
                    break
                assert action==keys(p['actions'][i])
                b,r=lock(b,r,(q+visible)[i],action)
                if i<3:
                    visible+=s[i]
                if not i:
                    req=request(name,b,r,q[1:]+s)
                    ref=refs[pick,s]
                    assert ref['req']==dict(rows=bits(b),g=req['garbage_rows'],hold=r,
                                            stream=req['queue'],deadline=0,finite=True)
                    assert (ref['status']=='UNSAT')==(p['status']=='UNSAT')
                    requests.append(req)
                if not any('G' in row for row in b):
                    assert i+1==len(p['actions'])
                    break
            success=not any('G' in row for row in b)
            assert success==(p['status']=='FOUND')
            if success:
                assert i==8 and len(b)<19 and p['Z']==3 and p['D']==6
                for piece in BAG.replace(s[-1],''):
                    assert min(y+RULES[piece]['spawn'][0] for y,x in coords(piece,0))>=len(b)
            results[name]=dict(status=p['status'],residual=p['residual'],board=b,hold=r)
    dump('astra.json',dict(public_entry=rows,events=results,fallback=case['fallback']))
    return requests


def sol():
    def read(name):
        return json.loads(blob(S,'research/sol_p1/data/'+name+'.json'))
    cases=[]
    for name in ['13718432007','13762741001']:
        c=read(name)
        o=c['entry']
        for arm,first in [('fixed',c['original']),('challenge',None if name=='13718432007'
                                                          else read('recovered')['nodes'][''])]:
            rows,h,q=o['board_bottom_up'],o['hold'],o['current_and_next_five']
            if first:
                rows,h=lock(rows,h,q[0],first)
                q=q[1:]
            for s in c['support']:
                cases.append(request(f'{name}-{arm}-{s}',rows,h,q+s))
    return cases


def write(path,rows):
    path.write_text(''.join(json.dumps(r)+'\n' for r in rows))


if __name__=='__main__':
    a=astra()
    cases=a+sol()
    assert len(cases)==82
    write(D/'requests.jsonl',cases)
    write(D/'pilot.jsonl',[next(r for r in a if r['case_id']==k) for k in ['A-40-SII','A-28-ISO']])
    dump('inputs.json',files)
