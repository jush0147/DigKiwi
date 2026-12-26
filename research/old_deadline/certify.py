"""Construct and replay both endpoint policies on every continuation of each witness."""
import json,sys,subprocess
from collections import Counter
from itertools import permutations
from relaxed import search
sys.path.insert(0,'../window_code')
import prefix

P='IJLOSTZ'
prefix.roots=list(map(json.loads,open('target/roots')))
prefix.data=[list(prefix.games('visible_bridges'))]
index=993
cases=[('59574',3,4,True,['JLI']),('59574',3,5,False,['ILJ']),
       ('54573',1,3,True,['ZIJ','ZIL']),('54573',1,2,False,['LIJ','ZIJ'])]

def generate(holes,x,y,early,words):
    a=dict(prefix.roots[index],holes=holes)
    assert a['age']==5 and a['dug']==4 and a['q']=='S'
    label=holes+'-'+str(x)+str(y)
    # Independent geometric upper bound, including arbitrary heights and all suffixes.
    relaxed=search(a,x,y)
    assert len(relaxed)==1+int(early)
    assert sorted(p for r in relaxed.values() for p in r)==[*( (w,2) for w in words),('old',1)]
    if early:assert all(len(r)==1 or ('old',1) not in r for r in relaxed.values())
    b=prefix.make(label,index,a)
    garbage=b['garbage']+str(x)+str(y)+'01'
    assert all(p!=q for p,q in zip(garbage,garbage[1:]))
    print('history',label,'length',len(b['keys']),'last five',b['keys'][-5:])
    with open('target/starts','a') as f:
        print(json.dumps(dict(b,garbage=garbage),separators=(',',':')),file=f)
    z=subprocess.run(['target/release/old-deadline','lazy','2','trace',str(x),str(y),'S'],
                     input=json.dumps(a),capture_output=True,text=True,check=True)
    plans={}
    for (col,*tag),bits,path in map(json.loads,z.stderr.splitlines()):
        if col==10:
            assert bits==2
            fallback=path
        else:
            assert col==x and bits==(1<<(20+y)) and tag[0]==P.index('S')
            plans[''.join(P[k] for k in tag[1:])]=path
    assert sorted(plans)==words
    first=plans[words[0]][:3]
    assert all(r[:3]==first for r in plans.values())
    if early:assert first[0]!=fallback[0]
    else:assert first==fallback[:3]
    for mode in ['old','far']:
        for draw in permutations(P,3):
            t=''.join(draw)
            extras=''.join(sorted(set(P)-set(t)))
            queue=b['pieces']+'S'+t+extras+P
            assert not len(queue)%7 and all(sorted(queue[j:j+7])==list(P) for j in range(0,len(queue),7))
            if mode=='old' or (not early and t not in plans):
                path,status=fallback,'C'
            elif t in plans:
                path,status=plans[t],'Y'
            else:
                path,status=first,'stop'
            yield dict(b,tag=label+'-'+mode,pieces=queue,garbage=garbage,tail=t,path=path,status=status)

def run():
    open('target/starts','w').close()
    items=[r for c in cases for r in generate(*c)]
    p=subprocess.run(['target/release/verify'],input=''.join(json.dumps(a)+'\n' for a in items),text=True,capture_output=True)
    assert p.returncode==0,p.stderr
    counts=Counter()
    seen={}
    printed=set()
    steps=0
    with open('target/replay','w') as out:
        for a,line in zip(items,p.stdout.splitlines(),strict=True):
            tag,t,status,h=json.loads(line)
            assert (tag,t,status)==(a['tag'],a['tail'],a['status'])
            for j,r in enumerate(h):
                # q is fixed, before action j only the first j of r,s,t can be known.
                key=(tag,t[:j],j)
                assert seen.setdefault(key,r)==r
            steps+=len(h)
            counts[tag,status]+=1
            if status=='Y' or (status=='C' and tag not in printed):
                print(tag,t,status,' '.join(r[0]+' '+r[1] for r in h))
                printed.add(tag)
            print(line,file=out)
    print('paths',len(items),'prefix locks',sum(len(a['keys']) for a in items),'response locks',steps)
    print('outcomes',sorted(counts.items()))
if __name__=='__main__':run()
