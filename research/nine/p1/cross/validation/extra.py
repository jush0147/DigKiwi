"""Post-lock diagnostic only. No replacement of frozen results."""
from report import *
t=second['11-S']
os.environ['P1_EXTRA']='11'
start=cpu()
extra=trial(t['input'],[])
orig=t['result']
a,b=orig['LAYER'][0],extra['LAYER'][0]
assert a['queues']==b['queues'] and a['roots']==b['roots'][:-1] and b['roots'][-1]['id']==11
assert orig['ROOT']==extra['ROOT'] and orig['ORDER']==extra['ORDER']
print(b['rank'],b['roots'][-1])
(out/'extra.json').write_text(json.dumps(dict(result=extra,cpu=cpu()-start))+'\n')
