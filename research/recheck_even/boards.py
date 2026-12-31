"""boards.py TRACES.. > loss boards; all boards to the file ALL    Boards of 80 whole games of V2 Wide 48 Net (half usual, half even), sorted into kinds, drawn evenly over the games."""
import json,random,sys,os
R=random.Random(7); K={}; end=[]
def kind(o):
    h=sum(r!=0 for r in o['rows'][o['garbage_rows']:])
    return 'finish' if o['remaining']<=12 else 'near' if o['remaining']<=18 else 'tall' if h>=5 else 'opening' if o['locked']<=14 else 'middle'
with open(os.environ['ALL'],'w') as A:
    for f in sys.argv[1:]:
        for l in open(f):
            j=json.loads(l)
            if 'observation' not in j: end.append((j['status'],j['pieces'])); continue
            o=j['observation']; k=kind(o); s=json.dumps(o,separators=(',',':')); A.write(f'{k}\t{s}\n')
            if o['hold']: K.setdefault(k,{}).setdefault(f,[]).append(s)
print(len(end),'games',{x[0] for x in end},'mean',sum(x[1] for x in end)/len(end),{k:sum(map(len,v.values())) for k,v in K.items()},file=sys.stderr)
rows=[]
for k,n in (('opening',100),('middle',100),('tall',120),('finish',120)):
    g=K[k]; got=[]; i=0
    for v in g.values(): R.shuffle(v)
    while len(got)<n:
        new=[v[i] for v in g.values() if len(v)>i]; R.shuffle(new); got+=new; i+=1
        if not new: break
    rows+=[f'{k}\t{s}' for s in got[:n]]
R.shuffle(rows); print('\n'.join(rows))
