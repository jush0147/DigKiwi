from layers import *
name='13762741001'
t=load(here/f'layers-{name}.json')['raw']
o,paths=fixture(name)
order=load(here/'extra.json')['ORDER'][0]['order']
for rank in [11,13]:
    idx=order[rank-1][0]
    os.environ['P1_EXTRA']=str(idx)
    alt=trial(o,[])
    a,b=t['LAYER'][0],alt['LAYER'][0]
    assert a['queues']==b['queues'] and a['roots']==b['roots'][:-1] and b['roots'][-1]['id']==idx
    assert alt['ROOT']==t['ROOT']
    print(rank,idx,b['rank'])
    (here/f'control-{rank}.json').write_text(json.dumps(alt,separators=(',',':'))+'\n')
