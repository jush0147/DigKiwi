"""One decision prefix certifying all 125 budget optima at root 1241."""
import json,sys,subprocess
from itertools import permutations
from data import records
sys.path.insert(0,'../window_code')
import prefix

P='IJLOSTZ'
key=(1241,4,6,'L')
def run():
    [(B,T,F)]=[(B,T,f) for k,B,T,f in records() if k==key]
    assert B==(210,30,5,1) and T==(124,124,124,124,0)
    assert F==tuple((i,i) for i in range(125))
    prefix.roots=list(map(json.loads,open('target/roots')))
    prefix.data=[None,list(prefix.games('prep_timing'))]
    index=key[0]
    a=prefix.roots[index]
    assert a['q']=='L' and a['holes']=='24727'
    b=prefix.make('gate',index,a)
    garbage=b['garbage']+'4601'
    assert all(p!=q for p,q in zip(garbage,garbage[1:]))
    print(json.dumps(dict(b,garbage=garbage),separators=(',',':')),file=open('target/start','w'))
    z=subprocess.run(['target/release/old-deadline','lazy','2','trace','4','6','L'],
                     input=json.dumps(a),capture_output=True,text=True,check=True)
    choices={}
    for (col,q,*tail),bits,path in map(json.loads,z.stderr.splitlines()):
        assert q==P.index('L')
        opts=choices.setdefault(str(path[:3]),{})
        if col==10:
            assert bits==2
            opts['C']=path
        else:
            assert col==4 and bits==1<<26 and 7 not in tail
            opts[''.join(P[k] for k in tail)]=path
    [mode]=[t for t in choices.values() if 'C' in t]
    win=sorted(set(mode)-{'C'})
    assert len(win)==124
    fallback=mode['C']
    rows=[]
    for draw in permutations(P,3):
        t=''.join(draw)
        queue=b['pieces']+'L'+t+''.join(sorted(set(P)-set(t)))+P
        assert not len(queue)%7 and all(sorted(queue[j:j+7])==list(P) for j in range(0,len(queue),7))
        for st,path in [('C',fallback)]+([('Y',mode[t])] if t in mode else []):
            rows.append(dict(b,pieces=queue,garbage=garbage,tail=t,path=path,status=st))
    p=subprocess.run(['target/release/verify'],input=''.join(json.dumps(a)+'\n' for a in rows),
                     text=True,capture_output=True)
    assert p.returncode==0,p.stderr
    outcomes={}
    steps=0
    with open('target/replay','w') as out:
        for a,line in zip(rows,p.stdout.splitlines(),strict=True):
            tag,t,s,h=json.loads(line)
            assert (tag,t,s)==(a['tag'],a['tail'],a['status'])
            assert fallback[:3]==a['path'][:3]
            steps+=len(h)
            outcomes.setdefault(t,{})[s]=h
            print(line,file=out)
    assert len(outcomes)==210 and len(rows)==334
    assert len({str(h[:3]) for paths in outcomes.values() for h in paths.values()})==1
    print('history',len(b['keys']),'prefix',[(a,b) for a,b,*_ in outcomes['IJL']['C'][:3]])
    print('C path',[(a,b) for a,b,*_ in outcomes['IJL']['C']])
    print('winning words',len(win),' '.join(win))
    print('first Y path',win[0],[(a,b) for a,b,*_ in outcomes[win[0]]['Y']])
    print('paths',len(rows),'prefix locks',sum(len(a['keys']) for a in rows),'response locks',steps)
    for c in range(211):
        chosen=set(win[:c])
        seen={}
        points=[0,0]
        for t,opt in outcomes.items():
            take=t in chosen
            for i,r in enumerate(opt['Y' if take else 'C'][:3]):
                assert seen.setdefault(t[:i],r)==r
            points[0]+=take
            points[1]+=take
        assert tuple(points)==F[min(c,124)]
    print('verified all 211 budgets')
if __name__=='__main__':run()
