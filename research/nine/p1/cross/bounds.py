from audit import *
out=[]
for path in sorted(here.glob("layers-1*.json")):
    t=load(path)
    name=t['summary']['name']
    z=load(sol/f'data/{name}.json')
    o=z['entry']
    action=t['raw']['decision']['path'][1:-1].split(', ')
    chosen,_,_=s.upper(o,first=action,compatible=True)
    pol=load(sol/'data/recovered.json') if name=='13762741001' else z.get('free',z)
    witness,_,_=s.upper(o,first=pol['nodes'][''],compatible=True)
    r,h=s.lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],action)
    assert any(root['id']==t['summary']['pick'] and root['rows']==bits(r) for root in t['raw']['ROOT'])
    assert pol['L']<=witness
    row=dict(name=name,N=len(z['support']),chosen_U=chosen,witness_U=witness,witness_L=pol['L'],chosen=action,witness=pol['nodes'][''])
    print(row)
    out.append(row)
(here/'bounds.json').write_text(json.dumps(out,indent=1)+'\n')
