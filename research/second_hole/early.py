"""Check trigger choice at g=3 independently with bounds and complete policies."""
import json,csv,subprocess
from collections import defaultdict
from itertools import permutations
from score import P,X,solve,readlines,weight
from witness import replay
data=list(readlines('checks'))
all_a=[(tuple(a['actual']),a['carry']) for a in data if a['idx']==480]
assert len(all_a)==25
native=subprocess.check_output(['target/release/trigger'],text=True)
assert sorted(all_a)==sorted((tuple(v),h) for v,h in map(json.loads,native.splitlines()))
print('trigger count',len(all_a))

def run(a,mode,trace=False):
    p=subprocess.run(['target/release/second-hole',mode,'2','trace' if trace else 'quiet'],
                     text=True,capture_output=True,check=True,input=json.dumps(a))
    return solve(a,json.loads(p.stdout)),p.stderr.splitlines()

bounds=defaultdict(list)
with open('target/bounds.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow('idx act den drop_X free_X drop_Y free_Y'.split())
    for a in data:
        l,_=run(a,'drop')
        u,_=run(a,'free')
        pair=(a['act'],l['X'],u['X'],l['Y'],u['Y'])
        bounds[a['idx']].append(pair)
        w.writerow([a['idx'],a['act'],l['den'],*pair[1:]])
for i,vals in bounds.items():
    lx=max(r[1] for r in vals)
    ly=max(r[3] for r in vals)
    possibles=[v for v in vals if v[2]>=lx]
    print('index',i,'best lower bounds',lx,ly,'#potential X winners',len(possibles),
          'their best Y upper',max(v[4] for v in possibles))
    if i==480:
        assert len(possibles)==1 and possibles[0][0]=='Hlll<!'
        assert max(v[4] for v in possibles)<ly

def tree(a):
    r,lines=run(a,'lazy',True)
    assert a['q']=='LSTZ' and a['holes']=='507'
    # With q fixed choose b before r, then use r to finish.
    paths=defaultdict(lambda:defaultdict(dict))
    for line in lines:
        (x,*ds),mask,p=json.loads(line)
        draw=''.join(P[i] for i in ds if i!=7)
        b=tuple(p[0])
        for q,h in permutations(a['q'],2):
            t=q+h
            if not t.startswith(draw):continue
            for y in range(10):
                if x==y:continue
                v=1 if mask==X else 2 if mask>>y&1 else 0
                options=paths[x,y,q][b]
                if v and (h not in options or options[h]['goal']<v):
                    options[h]=dict(a,idx=480,x=x,y=y,goal=v,tail=t,path=p,policy=a['act'])
    def grade(opts):
        return len(opts),sum(z['goal']==2 for z in opts.values())
    policy=[]
    sx=sy=0
    for (x,y,q),bs in paths.items():
        selected=max(bs.values(),key=grade)
        hits,extensions=grade(selected)
        assert hits==3 and extensions==max(grade(v)[1] for v in bs.values())
        mult=weight(x)*weight(y)*(272//(18-weight(x)))
        sx+=mult*hits
        sy+=mult*extensions
        policy.extend(selected.values())
    assert (sx,sy)==(r['X'],r['Y'])
    print(a['act'],'X Y den',sx,sy,r['den'])
    return policy

with open('target/early','w') as f:
    for a in data:
        if a['idx']==480 and a['act'] in ['Hlll<!','rrrr!']:
            replay(tree(a))
            f.write(open('target/replay').read())
