from layers import *
name='13762741001'
t=load(here/f'layers-{name}.json')['raw']
o,paths=fixture(name)
os.environ['P1_EXTRA']='42'
alt=trial(o,t['targets'])
a,b=t['LAYER'][0],alt['LAYER'][0]
assert a['queues']==b['queues'] and a['roots']==b['roots'][:-1] and b['roots'][-1]['id']==42
assert alt['ROOT']==t['ROOT']
print(alt['ORDER'],b['rank'],b['roots'][-1])
(here/'extra.json').write_text(json.dumps(alt,separators=(',',':'))+'\n')
