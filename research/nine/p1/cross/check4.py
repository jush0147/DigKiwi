from second import *
o,paths,row=get(4)
o["board_bottom_up"]=[v.replace("H","T") for v in o["board_bottom_up"]]
act=move(load(here/'layers-dev-4.json')['raw'])
allowed,states=s.upper(o,act)
upper,n,_=s.upper(o,act,compatible=True)
print(allowed,upper,states,n)
(dev/'four.json').write_text(json.dumps(dict(id=4,chosen=act,geometry=allowed,compatible_U=upper,states=[states,n]))+'\n')
checks=[]
r,h=s.lock(o['board_bottom_up'],o['hold'],o['current_and_next_five'][0],act)
for w,p in paths:
    checks.append(ask('fixed4-'+w,r,h,o['current_and_next_five'][1:]+w))
with (dev/'four-in.jsonl').open('w') as f:
    for x in checks:print(json.dumps(x),file=f)
subprocess.run([bin,'--eval-jsonl',dev/'four-in.jsonl',dev/'four-out.jsonl','10000'],check=True)
for t in map(json.loads,(dev/'four-out.jsonl').read_text().splitlines()):
    print(t['case_id'],t['status'],(t.get('witness_inputs') or [[]])[0])
