"""No compilation needed. Read the physical P323 example and its response sets."""
import collections
import json
import lzma
import sys
sys.path.insert(0,'../exit_choice')
from score import extract, precompute, union

def archived(name):
    with lzma.open('evidence/'+name+'.xz') as f:
        yield from map(json.loads, f)

def example():
    x,t = next((x,t) for x,t in zip(archived('picks'),archived('pexact'))
               if x['probe_id']==323)
    B,d,_ = extract(x,t)
    F,O = precompute(d)
    print('P323',x['id'],x['b'],x['holes'],x['tape'],x['hold'])
    for a,bs in F.items():
        counts = collections.Counter(union(es.values()) for es in bs.values())
        for m,n in counts.items():
            cmd = next(p[:2] for ((u,v,e),w),p in t[2]
                       if u==a and union(bs[v].values())==m)
            row = [''.join(w[1] for i,w in enumerate(x['words']) if (m&v)>>i&1)
                   for v in B.values()]
            print('first',a,'example',*cmd,'copies',n,'by q',*row,'total',m.bit_count())
    for name,vals in archived('profiles'):
        if name in ('H116','P323','V235'):
            print(name,'width by dig',[(v[0],v[1]) for v in vals])
    for goal,items in archived('example'):
        print('goal',goal,len(items),'second move',
              sorted({(z['tag'][0], z['keys'][177]) for z in items}))

if __name__=='__main__':
    example()
