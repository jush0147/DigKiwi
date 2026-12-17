"""Cross-check finite fixtures only. No new sources and no concealed game streams."""
from pathlib import Path
import sys, json, subprocess, collections
assert __debug__
here=Path(__file__).resolve().parent
work=Path(sys.argv[1]).resolve()
sol=work/'s/research/sol_p1'
sys.path.insert(0,str(sol))
import check as s
load=lambda path:json.loads(path.read_text())
case=load(here.parent/'case.json')
bin=work/'n/target/release/examples/wp_p1_contract_audit'
assert all((work/x/'support/guideline.json').read_bytes()==Path('support/guideline.json').read_bytes() for x in ('n','s'))
def render(rows,g):
    rows=rows[:]
    while rows and not rows[-1]:rows.pop()
    return [''.join(('G' if i<g else 'T') if m>>x&1 else '.' for x in range(10)) for i,m in enumerate(rows)]
def bits(rows):
    return [sum((v!='.')<<i for i,v in enumerate(r)) for r in rows]
def keys(a):
    return (a[1:-1].split(', ') if a!='[]' else [])+['HD']
def ask(name,rows,h,q):
    g=sum('G' in row for row in rows)
    return dict(case_id=name,board_rows_bottom_up=rows,garbage_rows=g,hold=h,queue=list(q),k_window=len(q),r_true=g,w_true=len(q)-g)
def run():
    entries={}; inputs=[]; seen={}; leaves=[]
    a=case['entry']
    rows=render(a['rows'],6)
    prefix=case['history'][-6:]
    for p in case['policies']:
        pick,o,c=p['pick'],p['order'],p['head']
        q=prefix+o+c
        r,h=rows,a['hold']
        for i,path in enumerate(p['actions']):
            assert seen.setdefault((pick,i,q[:6+i]),path)==path
            r,h=s.lock(r,h,q[i],keys(path))
            if i==0:
                name=f'A-{pick}-{o}{c}'
                inputs.append(ask(name,r,h,q[1:]))
                entries[name]=(bits(r),h,q[1:])
        assert (not any('G' in row for row in r))==(p['status']=='FOUND')
        leaves.append(dict(id=name,locks=i+1,hold=h,rows=r,status=p['status'],residual=p['residual']))
    for file in ('negative','positive_controls'):
        for x in load(here.parent/(file+'.json')):
            name=f"A-{x['pick']}-{x['order']}{x['head']}"
            req=x['req']
            r,h,q=entries.pop(name)
            assert r+[0]*(20-len(r))==req['rows'] and h==req['hold'] and list(q)==req['stream']
    assert not entries
    z=load(sol/'data/13718432007.json')
    a=z['entry']
    for suffix in s.support(a):
        q=a['current_and_next_five']+suffix
        r,h=s.lock(a['board_bottom_up'],a['hold'],q[0],z['original'])
        inputs.extend([ask('S-free-'+suffix,a['board_bottom_up'],a['hold'],q),ask('S-fixed-'+suffix,r,h,q[1:])])
    (here/'policy-replay.json').write_text(json.dumps(leaves,indent=1)+'\n')
    with (here/'in.jsonl').open('w') as f:
        for row in inputs: print(json.dumps(row),file=f)
    subprocess.run([bin,'--eval-jsonl',here/'in.jsonl',here/'out.jsonl','10000'],check=True)
    output=list(map(json.loads,(here/'out.jsonl').read_text().splitlines()))
    assert len(output)==len(inputs)==42
    ct=collections.Counter()
    for x,t in zip(inputs,output):
        name=t['case_id']
        assert name==x['case_id']
        ct[name.rsplit('-',1)[0],t['status']]+=1
        if t['status']=='FOUND':
            assert t['stacker_replay']=='PASS'
            rows,h=x['board_rows_bottom_up'],x['hold']
            for cur,path in zip(x['queue'],t['witness_inputs']):
                rows,h=s.lock(rows,h,cur,[{'L':'Left','R':'Right','180':'Rot180','HOLD':'Hold'}.get(k,k) for k in path])
            assert not any('G' in row for row in rows)
        if name.startswith('A-'):
            expected=next(e['status'] for e in leaves if e['id']==name)
        else:
            pol=z['forced' if 'fixed' in name else 'free']
            expected='FOUND' if pol['replay'][name[-2:]]['success'] else 'UNSAT'
        assert t['status'] in [expected,'UNKNOWN'],(name,t,expected)
    print(ct)
if __name__=='__main__':run()
